import boto3
import pytest
from botocore.exceptions import ClientError
from moto import mock_aws

from checks.s3 import check_s3
from finding import Finding, sort_findings

ALL_ON = {
    "BlockPublicAcls": True,
    "IgnorePublicAcls": True,
    "BlockPublicPolicy": True,
    "RestrictPublicBuckets": True,
}


# fake S3 with one bucket, fake keys so a real account is never used
@pytest.fixture
def s3(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    with mock_aws():
        client = boto3.client("s3", region_name="us-east-1")
        client.create_bucket(Bucket="data")
        yield client


def set_block(s3, settings):
    s3.put_public_access_block(Bucket="data", PublicAccessBlockConfiguration=settings)


def severities(findings):
    return [finding.severity for finding in findings]


def test_fully_blocked_bucket_is_clean(s3):
    set_block(s3, ALL_ON)
    assert check_s3(s3).findings == []


def test_missing_block_is_medium(s3):
    s3.delete_public_access_block(Bucket="data")
    assert severities(check_s3(s3).findings) == ["MEDIUM"]


def test_partial_block_names_the_missing_setting(s3):
    set_block(s3, {**ALL_ON, "BlockPublicPolicy": False})
    findings = check_s3(s3).findings
    assert severities(findings) == ["MEDIUM"]
    assert findings[0].problem.endswith(": BlockPublicPolicy")


def test_public_acl_is_high(s3):
    s3.delete_public_access_block(Bucket="data")
    s3.put_bucket_acl(Bucket="data", ACL="public-read")
    assert "HIGH" in severities(check_s3(s3).findings)


def test_public_acl_is_fine_when_ignored(s3):
    s3.delete_public_access_block(Bucket="data")
    s3.put_bucket_acl(Bucket="data", ACL="public-read")
    set_block(s3, ALL_ON)
    assert check_s3(s3).findings == []


# makes one S3 call fail for one bucket, the way AWS would
def refuse_acl(s3, monkeypatch, locked_bucket, code):
    real_call = s3.get_bucket_acl

    def get_bucket_acl(Bucket):
        if Bucket == locked_bucket:
            raise ClientError({"Error": {"Code": code, "Message": ""}}, "GetBucketAcl")
        return real_call(Bucket=Bucket)

    monkeypatch.setattr(s3, "get_bucket_acl", get_bucket_acl)


def test_locked_bucket_is_reported_and_others_are_scanned(s3, monkeypatch):
    set_block(s3, ALL_ON)
    s3.create_bucket(Bucket="open")
    s3.delete_public_access_block(Bucket="open")
    s3.put_bucket_acl(Bucket="open", ACL="public-read")
    refuse_acl(s3, monkeypatch, "data", "AccessDenied")

    result = check_s3(s3)
    assert result.errors == ["s3://data: skipped, no permission for GetBucketAcl"]
    assert severities(result.findings) == ["MEDIUM", "HIGH"]
    assert result.findings[0].resource == "s3://open"


def test_other_errors_are_not_hidden(s3, monkeypatch):
    refuse_acl(s3, monkeypatch, "data", "InternalError")
    with pytest.raises(ClientError):
        check_s3(s3)


def test_report_puts_high_first():
    low = Finding("LOW", "a", "", "")
    high = Finding("HIGH", "b", "", "")
    assert sort_findings([low, high]) == [high, low]
