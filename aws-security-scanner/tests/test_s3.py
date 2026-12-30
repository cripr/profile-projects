import boto3
import pytest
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
    assert check_s3(s3) == []


def test_missing_block_is_medium(s3):
    s3.delete_public_access_block(Bucket="data")
    assert severities(check_s3(s3)) == ["MEDIUM"]


def test_partial_block_names_the_missing_setting(s3):
    set_block(s3, {**ALL_ON, "BlockPublicPolicy": False})
    findings = check_s3(s3)
    assert severities(findings) == ["MEDIUM"]
    assert findings[0].problem.endswith(": BlockPublicPolicy")


def test_public_acl_is_high(s3):
    s3.delete_public_access_block(Bucket="data")
    s3.put_bucket_acl(Bucket="data", ACL="public-read")
    assert "HIGH" in severities(check_s3(s3))


def test_public_acl_is_fine_when_ignored(s3):
    s3.delete_public_access_block(Bucket="data")
    s3.put_bucket_acl(Bucket="data", ACL="public-read")
    set_block(s3, ALL_ON)
    assert check_s3(s3) == []


def test_report_puts_high_first():
    low = Finding("LOW", "a", "", "")
    high = Finding("HIGH", "b", "", "")
    assert sort_findings([low, high]) == [high, low]
