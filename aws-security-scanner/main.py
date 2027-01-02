# AWS security scanner
# 1. read options
# 2. run every check
# 3. print the findings, most serious first, as text or JSON
# 4. set the exit code, so scripts and CI jobs know what happened

import argparse
import json
import sys
from dataclasses import asdict

import boto3
from botocore.exceptions import (
    BotoCoreError,
    ClientError,
    NoCredentialsError,
    PartialCredentialsError,
    ProfileNotFound,
)

from checks.ec2 import check_ec2
from checks.s3 import check_s3
from finding import ScanResult, sort_findings

# only for calls that need some region when the profile does not set one
DEFAULT_REGION = "us-east-1"

EXIT_CLEAN = 0
EXIT_HIGH_FINDING = 1
EXIT_INCOMPLETE = 2

# AWS uses these codes when the keys themselves are wrong or too old
BAD_KEY_CODES = [
    "AuthFailure",
    "ExpiredToken",
    "InvalidAccessKeyId",
    "InvalidClientTokenId",
    "InvalidToken",
    "SignatureDoesNotMatch",
]


def get_options():
    parser = argparse.ArgumentParser(description="Find risky settings in an AWS account")
    parser.add_argument("--profile", help="AWS profile to use")
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    return parser.parse_args()


def run_checks(session):
    region = session.region_name or DEFAULT_REGION
    account_id = session.client("sts", region_name=region).get_caller_identity()["Account"]

    s3_result = check_s3(
        session.client("s3"),
        session.client("s3control", region_name=region),
        account_id,
    )
    ec2_result = check_ec2(session, region)

    return ScanResult(
        findings=sort_findings(s3_result.findings + ec2_result.findings),
        errors=s3_result.errors + ec2_result.errors,
    )


# turns an AWS error into a message that says what to do next
def explain_error(error):
    if isinstance(error, ProfileNotFound):
        return f"{error}. Run 'aws configure list-profiles' to see your profiles."
    if isinstance(error, (NoCredentialsError, PartialCredentialsError)):
        return "AWS credentials are missing or incomplete. Run 'aws configure' or use --profile."
    if isinstance(error, ClientError):
        code = error.response["Error"]["Code"]
        if code in BAD_KEY_CODES:
            return f"AWS did not accept the credentials ({code}). Sign in again or check the keys."
        # EC2 has its own name for a missing permission
        if code in ["AccessDenied", "UnauthorizedOperation"]:
            return f"No permission for {error.operation_name}. Ask for read access to it."
    return f"AWS request failed: {error}"


def print_text(result):
    for finding in result.findings:
        print(f"[{finding.severity}] {finding.resource}")
        print(f"  problem: {finding.problem}")
        print(f"  fix:     {finding.fix}")

    if result.findings:
        print(f"\n{len(result.findings)} problem(s) found.")
    elif result.errors:
        print("No problems found in the parts that could be read.")
    else:
        print("No problems found.")


def print_json(result):
    print(json.dumps(asdict(result), indent=2))


def get_exit_code(result):
    for finding in result.findings:
        if finding.severity == "HIGH":
            return EXIT_HIGH_FINDING
    # a partly finished scan must not look like a clean one
    if result.errors:
        return EXIT_INCOMPLETE
    return EXIT_CLEAN


def main():
    options = get_options()

    try:
        session = boto3.Session(profile_name=options.profile)
        result = run_checks(session)
    except (BotoCoreError, ClientError) as error:
        print(f"error: {explain_error(error)}", file=sys.stderr)
        sys.exit(EXIT_INCOMPLETE)

    if options.json:
        print_json(result)
    else:
        print_text(result)

    # errors go to stderr, so the JSON on stdout stays valid
    for message in result.errors:
        print(f"warning: {message}", file=sys.stderr)

    sys.exit(get_exit_code(result))


if __name__ == "__main__":
    main()
