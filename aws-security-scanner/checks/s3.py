# S3 checks
# 1. read the public access block of each bucket
# 2. read the ACL and look for grants to everyone
# 3. ask AWS if the bucket policy is public
# 4. an ACL or policy only counts as public if the block does not stop it
# 5. skip buckets we are not allowed to read, and report them

from botocore.exceptions import ClientError

from finding import Finding, ScanResult

# AWS uses these group names for "anyone" and "anyone with an AWS account"
PUBLIC_GROUPS = [
    "http://acs.amazonaws.com/groups/global/AllUsers",
    "http://acs.amazonaws.com/groups/global/AuthenticatedUsers",
]

BLOCK_SETTINGS = [
    "BlockPublicAcls",
    "IgnorePublicAcls",
    "BlockPublicPolicy",
    "RestrictPublicBuckets",
]


# returns the four block settings, all False if the bucket has none
def get_public_access_block(s3, bucket):
    try:
        response = s3.get_public_access_block(Bucket=bucket)
        return response["PublicAccessBlockConfiguration"]
    except ClientError as error:
        # AWS raises an error when the block was never set
        if error.response["Error"]["Code"] == "NoSuchPublicAccessBlockConfiguration":
            return {name: False for name in BLOCK_SETTINGS}
        raise


# returns the permissions that everyone has, like READ or WRITE
def get_public_permissions(s3, bucket):
    permissions = []
    acl = s3.get_bucket_acl(Bucket=bucket)
    for grant in acl["Grants"]:
        if grant["Grantee"].get("URI") in PUBLIC_GROUPS:
            permissions.append(grant["Permission"])
    return permissions


# AWS decides what "public" means, so we do not have to read the policy rules ourselves
def has_public_policy(s3, bucket):
    try:
        response = s3.get_bucket_policy_status(Bucket=bucket)
        return response["PolicyStatus"]["IsPublic"]
    except ClientError as error:
        # AWS raises an error when the bucket has no policy
        if error.response["Error"]["Code"] == "NoSuchBucketPolicy":
            return False
        raise


def check_bucket(s3, bucket):
    findings = []
    resource = f"s3://{bucket}"

    # 1. public access block
    block = get_public_access_block(s3, bucket)
    missing = [name for name in BLOCK_SETTINGS if not block.get(name)]
    if missing:
        findings.append(Finding(
            severity="MEDIUM",
            resource=resource,
            problem=f"public access block is off for: {', '.join(missing)}",
            fix="turn on all four public access block settings",
        ))

    # 2. public ACL, which has no effect if the block ignores it
    permissions = get_public_permissions(s3, bucket)
    if permissions and not block.get("IgnorePublicAcls"):
        findings.append(Finding(
            severity="HIGH",
            resource=resource,
            problem=f"ACL gives everyone: {', '.join(permissions)}",
            fix="set the bucket ACL to private",
        ))

    # 3. public policy, BlockPublicPolicy only stops new ones
    # so an older policy still works unless RestrictPublicBuckets is on
    if has_public_policy(s3, bucket) and not block.get("RestrictPublicBuckets"):
        findings.append(Finding(
            severity="HIGH",
            resource=resource,
            problem="bucket policy is public",
            fix="name the accounts or roles that need access instead of allowing everyone",
        ))

    return findings


def check_s3(s3):
    result = ScanResult()

    for bucket_info in s3.list_buckets()["Buckets"]:
        bucket = bucket_info["Name"]
        try:
            result.findings += check_bucket(s3, bucket)
        except ClientError as error:
            # one locked bucket should not stop the scan of the others
            if error.response["Error"]["Code"] != "AccessDenied":
                raise
            result.errors.append(
                f"s3://{bucket}: skipped, no permission for {error.operation_name}"
            )

    return result
