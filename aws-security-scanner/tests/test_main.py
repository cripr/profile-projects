import json
import sys

import boto3
import pytest
from botocore.exceptions import (
    ClientError,
    EndpointConnectionError,
    NoCredentialsError,
)
from moto import mock_aws

import main
from finding import Finding, ScanResult

HIGH = Finding("HIGH", "s3://a", "problem", "fix")
MEDIUM = Finding("MEDIUM", "s3://b", "problem", "fix")


# fake account, and no way to read the real AWS settings of this computer
@pytest.fixture
def aws(monkeypatch, tmp_path):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("AWS_CONFIG_FILE", str(tmp_path / "config"))
    monkeypatch.setenv("AWS_SHARED_CREDENTIALS_FILE", str(tmp_path / "credentials"))
    for name in ["AWS_PROFILE", "AWS_DEFAULT_REGION", "AWS_REGION"]:
        monkeypatch.delenv(name, raising=False)
    with mock_aws():
        yield boto3.client("s3", region_name="us-east-1")


# moto uses this account number for its fake account
def block_whole_account():
    boto3.client("s3control", region_name="us-east-1").put_public_access_block(
        AccountId="123456789012",
        PublicAccessBlockConfiguration={
            "BlockPublicAcls": True,
            "IgnorePublicAcls": True,
            "BlockPublicPolicy": True,
            "RestrictPublicBuckets": True,
        },
    )


# runs the scanner like the command line does and returns its exit code
def run_main(monkeypatch, *arguments):
    monkeypatch.setattr(sys, "argv", ["main.py", *arguments])
    with pytest.raises(SystemExit) as stop:
        main.main()
    return stop.value.code


def fail_with(monkeypatch, error):
    def run_checks(session):
        raise error

    monkeypatch.setattr(main, "run_checks", run_checks)


def client_error(code):
    return ClientError({"Error": {"Code": code, "Message": ""}}, "ListBuckets")


def test_empty_account_is_clean(aws, monkeypatch, capsys):
    block_whole_account()
    assert run_main(monkeypatch) == 0
    assert capsys.readouterr().out == "No problems found.\n"


def test_empty_account_is_valid_json(aws, monkeypatch, capsys):
    block_whole_account()
    assert run_main(monkeypatch, "--json") == 0
    assert json.loads(capsys.readouterr().out) == {"findings": [], "errors": []}


def test_missing_account_block_does_not_fail_the_scan(aws, monkeypatch, capsys):
    assert run_main(monkeypatch) == 0
    assert "[LOW] account 123456789012" in capsys.readouterr().out


def test_json_has_the_finding(aws, monkeypatch, capsys):
    aws.create_bucket(Bucket="data")
    aws.delete_public_access_block(Bucket="data")
    aws.put_bucket_acl(Bucket="data", ACL="public-read")

    assert run_main(monkeypatch, "--json") == 1
    report = json.loads(capsys.readouterr().out)
    assert report["findings"][0] == {
        "severity": "HIGH",
        "resource": "s3://data",
        "problem": "ACL gives everyone: READ",
        "fix": "set the bucket ACL to private",
    }


def test_s3_and_ec2_findings_are_in_one_sorted_report(aws, monkeypatch, capsys):
    ec2 = boto3.client("ec2", region_name="eu-west-1")
    group_id = ec2.create_security_group(GroupName="web", Description="test")["GroupId"]
    ec2.authorize_security_group_ingress(
        GroupId=group_id, IpProtocol="tcp", FromPort=22, ToPort=22, CidrIp="0.0.0.0/0"
    )

    assert run_main(monkeypatch, "--json") == 1
    findings = json.loads(capsys.readouterr().out)["findings"]
    # the missing account block of S3 is only LOW, so it comes last
    assert [finding["resource"] for finding in findings] == [
        f"eu-west-1/{group_id} (web)",
        "account 123456789012",
    ]


def test_warnings_do_not_break_the_json(aws, monkeypatch, capsys):
    result = ScanResult(errors=["s3://a: skipped"])
    monkeypatch.setattr(main, "run_checks", lambda session: result)

    assert run_main(monkeypatch, "--json") == 2
    output = capsys.readouterr()
    assert json.loads(output.out)["errors"] == ["s3://a: skipped"]
    assert output.err == "warning: s3://a: skipped\n"


@pytest.mark.parametrize("findings, errors, expected", [
    ([], [], 0),
    ([MEDIUM], [], 0),
    ([MEDIUM, HIGH], [], 1),
    ([MEDIUM], ["skipped"], 2),
    # a serious problem matters more than an unfinished scan
    ([HIGH], ["skipped"], 1),
])
def test_exit_code(findings, errors, expected):
    assert main.get_exit_code(ScanResult(findings, errors)) == expected


def test_unfinished_scan_does_not_claim_to_be_clean(capsys):
    main.print_text(ScanResult(errors=["skipped"]))
    assert capsys.readouterr().out == "No problems found in the parts that could be read.\n"


@pytest.mark.parametrize("error, expected", [
    (NoCredentialsError(), "aws configure"),
    (client_error("ExpiredToken"), "Sign in again"),
    (client_error("InvalidClientTokenId"), "Sign in again"),
    (client_error("AuthFailure"), "Sign in again"),
    (client_error("AccessDenied"), "No permission for ListBuckets"),
    (client_error("UnauthorizedOperation"), "No permission for ListBuckets"),
    (client_error("SlowDown"), "AWS request failed"),
    (EndpointConnectionError(endpoint_url="https://example"), "AWS request failed"),
])
def test_errors_are_short_and_clear(aws, monkeypatch, capsys, error, expected):
    fail_with(monkeypatch, error)
    assert run_main(monkeypatch) == 2
    output = capsys.readouterr()
    assert output.out == ""
    assert output.err.startswith("error: ")
    assert expected in output.err


def test_unknown_profile_is_explained(aws, monkeypatch, capsys):
    assert run_main(monkeypatch, "--profile", "missing") == 2
    assert "missing" in capsys.readouterr().err
