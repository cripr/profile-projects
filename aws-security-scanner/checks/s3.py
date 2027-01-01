# S3 checks
# 1. read the public access block of the whole account
# 2. read the public access block of each bucket and combine the two
# 3. read the ACL and look for grants to everyone
# 4. ask AWS if the bucket policy is public
# 5. an ACL or policy only counts as public if neither block stops it
# 6. skip the parts we are not allowed to read, and report them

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

NO_BLOCK = {name: False for name in BLOCK_SETTINGS}


# same four settings as for a bucket, but they cover every bucket in the account
def get_account_block(s3control, account_id):
    try:
        response = s3control.get_public_access_block(AccountId=account_id)
        return response["PublicAccessBlockConfiguration"]
    except ClientError as error:
        # AWS raises an error when the block was never set
        if error.response["Error"]["Code"] == "NoSuchPublicAccessBlockConfiguration":
            return NO_BLOCK
        raise


# returns the four block settings, all False if the bucket has none
def get_public_access_block(s3, bucket):
    try:
        response = s3.get_public_access_block(Bucket=bucket)
        return response["PublicAccessBlockConfiguration"]
    except ClientError as error:
        # AWS raises an error when the block was never set
        if error.response["Error"]["Code"] == "NoSuchPublicAccessBlockConfiguration":
            return NO_BLOCK
        raise


# a setting works if it is on for the account or for the bucket
# so a bucket can not turn off what the account turned on
def combine_blocks(account_block, bucket_block):
    combined = {}
    for name in BLOCK_SETTINGS:
        combined[name] = bool(account_block.get(name) or bucket_block.get(name))
    return combined


def get_missing_settings(block):
    return [name for name in BLOCK_SETTINGS if not block.get(name)]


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


def check_bucket(s3, bucket, account_block):
    findings = []
    resource = f"s3://{bucket}"

    # 1. public access block
    block = combine_blocks(account_block, get_public_access_block(s3, bucket))
    missing = get_missing_settings(block)
    if missing:
        findings.append(Finding(
            severity="MEDIUM",
            resource=resource,
            problem=f"public access block is off for: {', '.join(missing)}",
            fix="turn on all four public access block settings",
        ))

    # 2. public ACL, which has no effect if the block ignores it
    permissions = get_public_permissions(s3, bucket)
    if permissions and not block["IgnorePublicAcls"]:
        findings.append(Finding(
            severity="HIGH",
            resource=resource,
            problem=f"ACL gives everyone: {', '.join(permissions)}",
            fix="set the bucket ACL to private",
        ))

    # 3. public policy, BlockPublicPolicy only stops new ones
    # so an older policy still works unless RestrictPublicBuckets is on
    if has_public_policy(s3, bucket) and not block["RestrictPublicBuckets"]:
        findings.append(Finding(
            severity="HIGH",
            resource=resource,
            problem="bucket policy is public",
            fix="name the accounts or roles that need access instead of allowing everyone",
        ))

    return findings


def check_buckets(s3, account_block):
    result = ScanResult()

    for bucket_info in s3.list_buckets()["Buckets"]:
        bucket = bucket_info["Name"]
        try:
            result.findings += check_bucket(s3, bucket, account_block)
        except ClientError as error:
            # one locked bucket should not stop the scan of the others
            if error.response["Error"]["Code"] != "AccessDenied":
                raise
            result.errors.append(
                f"s3://{bucket}: skipped, no permission for {error.operation_name}"
            )

    return result


def check_s3(s3, s3control, account_id):
    account_result = ScanResult()

    try:
        account_block = get_account_block(s3control, account_id)
        missing = get_missing_settings(account_block)
        # low, because this is a safety net and a missing one exposes nothing by itself
        if missing:
            account_result.findings.append(Finding(
                severity="LOW",
                resource=f"account {account_id}",
                problem=f"account public access block is off for: {', '.join(missing)}",
                fix="turn on all four settings for the account if no bucket has to be public",
            ))
    except ClientError as error:
        if error.response["Error"]["Code"] != "AccessDenied":
            raise
        # a false alarm is safer than a missed public bucket, so assume there is no block
        account_block = NO_BLOCK
        account_result.errors.append(
            f"account {account_id}: no permission to read the account public access block, "
            "it may already stop some of the bucket problems in this report"
        )

    bucket_result = check_buckets(s3, account_block)
    return ScanResult(
        findings=account_result.findings + bucket_result.findings,
        errors=account_result.errors + bucket_result.errors,
    )
