import json

import boto3
import pytest
from botocore.exceptions import ClientError
from moto import mock_aws

from checks.s3 import NO_BLOCK, check_buckets, check_s3
from finding import Finding, sort_findings

ACCOUNT_ID = "123456789012"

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
    assert check_buckets(s3, NO_BLOCK).findings == []


def test_missing_block_is_medium(s3):
    s3.delete_public_access_block(Bucket="data")
    assert severities(check_buckets(s3, NO_BLOCK).findings) == ["MEDIUM"]


def test_partial_block_names_the_missing_setting(s3):
    set_block(s3, {**ALL_ON, "BlockPublicPolicy": False})
    findings = check_buckets(s3, NO_BLOCK).findings
    assert severities(findings) == ["MEDIUM"]
    assert findings[0].problem.endswith(": BlockPublicPolicy")


def test_public_acl_is_high(s3):
    s3.delete_public_access_block(Bucket="data")
    s3.put_bucket_acl(Bucket="data", ACL="public-read")
    assert "HIGH" in severities(check_buckets(s3, NO_BLOCK).findings)


def test_public_acl_is_fine_when_ignored(s3):
    s3.delete_public_access_block(Bucket="data")
    s3.put_bucket_acl(Bucket="data", ACL="public-read")
    set_block(s3, ALL_ON)
    assert check_buckets(s3, NO_BLOCK).findings == []


# lets the given principal read every object in the bucket
def set_policy(s3, principal):
    policy = {
        "Version": "2012-10-17",
        "Statement": [{
            "Effect": "Allow",
            "Principal": principal,
            "Action": "s3:GetObject",
            "Resource": "arn:aws:s3:::data/*",
        }],
    }
    s3.put_bucket_policy(Bucket="data", Policy=json.dumps(policy))


def test_public_policy_is_high(s3):
    s3.delete_public_access_block(Bucket="data")
    set_policy(s3, "*")
    findings = check_buckets(s3, NO_BLOCK).findings
    assert severities(findings) == ["MEDIUM", "HIGH"]
    assert findings[1].problem == "bucket policy is public"


def test_policy_for_one_account_is_not_public(s3):
    s3.delete_public_access_block(Bucket="data")
    set_policy(s3, {"AWS": "arn:aws:iam::123456789012:root"})
    assert severities(check_buckets(s3, NO_BLOCK).findings) == ["MEDIUM"]


# the policy was there first, so only RestrictPublicBuckets can stop it
@pytest.mark.parametrize("restrict, expected", [
    (True, []),
    (False, ["MEDIUM", "HIGH"]),
])
def test_block_turned_on_after_the_policy(s3, restrict, expected):
    s3.delete_public_access_block(Bucket="data")
    set_policy(s3, "*")
    set_block(s3, {**ALL_ON, "RestrictPublicBuckets": restrict})
    assert severities(check_buckets(s3, NO_BLOCK).findings) == expected


def test_public_acl_and_public_policy_are_both_reported(s3):
    s3.delete_public_access_block(Bucket="data")
    s3.put_bucket_acl(Bucket="data", ACL="public-read")
    set_policy(s3, "*")
    assert severities(check_buckets(s3, NO_BLOCK).findings) == ["MEDIUM", "HIGH", "HIGH"]


def test_unreadable_policy_status_is_reported(s3, monkeypatch):
    def get_bucket_policy_status(Bucket):
        error = {"Error": {"Code": "AccessDenied", "Message": ""}}
        raise ClientError(error, "GetBucketPolicyStatus")

    monkeypatch.setattr(s3, "get_bucket_policy_status", get_bucket_policy_status)
    result = check_buckets(s3, NO_BLOCK)
    assert result.errors == ["s3://data: skipped, no permission for GetBucketPolicyStatus"]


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

    result = check_buckets(s3, NO_BLOCK)
    assert result.errors == ["s3://data: skipped, no permission for GetBucketAcl"]
    assert severities(result.findings) == ["MEDIUM", "HIGH"]
    assert result.findings[0].resource == "s3://open"


def test_other_errors_are_not_hidden(s3, monkeypatch):
    refuse_acl(s3, monkeypatch, "data", "InternalError")
    with pytest.raises(ClientError):
        check_buckets(s3, NO_BLOCK)


# the account settings, in the same fake AWS as the bucket
@pytest.fixture
def s3control(s3):
    return boto3.client("s3control", region_name="us-east-1")


def set_account_block(s3control, settings):
    s3control.put_public_access_block(
        AccountId=ACCOUNT_ID,
        PublicAccessBlockConfiguration=settings,
    )


def make_bucket_public(s3):
    s3.delete_public_access_block(Bucket="data")
    s3.put_bucket_acl(Bucket="data", ACL="public-read")
    set_policy(s3, "*")


def test_account_block_protects_every_bucket(s3, s3control):
    make_bucket_public(s3)
    set_account_block(s3control, ALL_ON)
    assert check_s3(s3, s3control, ACCOUNT_ID).findings == []


def test_missing_account_block_is_low(s3, s3control):
    set_block(s3, ALL_ON)
    findings = check_s3(s3, s3control, ACCOUNT_ID).findings
    assert severities(findings) == ["LOW"]
    assert findings[0].resource == "account 123456789012"


def test_partial_account_block_only_stops_the_acl(s3, s3control):
    make_bucket_public(s3)
    set_account_block(s3control, {**ALL_ON, "RestrictPublicBuckets": False})
    findings = check_s3(s3, s3control, ACCOUNT_ID).findings
    assert severities(findings) == ["LOW", "MEDIUM", "HIGH"]
    assert findings[0].problem.endswith(": RestrictPublicBuckets")
    assert findings[1].problem.endswith(": RestrictPublicBuckets")
    assert findings[2].problem == "bucket policy is public"


def test_account_and_bucket_blocks_add_up(s3, s3control):
    make_bucket_public(s3)
    set_block(s3, {**NO_BLOCK, "RestrictPublicBuckets": True})
    set_account_block(s3control, {**ALL_ON, "RestrictPublicBuckets": False})
    findings = check_s3(s3, s3control, ACCOUNT_ID).findings
    # only the account itself is incomplete, the bucket is fully covered
    assert severities(findings) == ["LOW"]


def refuse_account_block(s3control, monkeypatch, code):
    def get_public_access_block(AccountId):
        raise ClientError({"Error": {"Code": code, "Message": ""}}, "GetPublicAccessBlock")

    monkeypatch.setattr(s3control, "get_public_access_block", get_public_access_block)


def test_unreadable_account_block_does_not_hide_a_public_bucket(s3, s3control, monkeypatch):
    make_bucket_public(s3)
    refuse_account_block(s3control, monkeypatch, "AccessDenied")
    result = check_s3(s3, s3control, ACCOUNT_ID)
    assert severities(result.findings) == ["MEDIUM", "HIGH", "HIGH"]
    assert len(result.errors) == 1
    assert "no permission to read the account public access block" in result.errors[0]


def test_other_account_errors_are_not_hidden(s3, s3control, monkeypatch):
    refuse_account_block(s3control, monkeypatch, "InternalError")
    with pytest.raises(ClientError):
        check_s3(s3, s3control, ACCOUNT_ID)


def test_report_puts_high_first():
    low = Finding("LOW", "a", "", "")
    high = Finding("HIGH", "b", "", "")
    assert sort_findings([low, high]) == [high, low]
