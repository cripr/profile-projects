# AWS security scanner
# 1. read options
# 2. run every check
# 3. print the findings, most serious first

import argparse
import sys

import boto3

from checks.s3 import check_s3
from finding import sort_findings


def get_options():
    parser = argparse.ArgumentParser(description="Find risky settings in an AWS account")
    parser.add_argument("--profile", help="AWS profile to use")
    return parser.parse_args()


def run_checks(session):
    findings = []
    findings += check_s3(session.client("s3"))
    return sort_findings(findings)


def print_report(findings):
    if not findings:
        print("No problems found.")
        return

    for finding in findings:
        print(f"[{finding.severity}] {finding.resource}")
        print(f"  problem: {finding.problem}")
        print(f"  fix:     {finding.fix}")
    print(f"\n{len(findings)} problem(s) found.")


def main():
    options = get_options()
    session = boto3.Session(profile_name=options.profile)
    findings = run_checks(session)
    print_report(findings)

    # fail the CI job if something serious was found
    for finding in findings:
        if finding.severity == "HIGH":
            sys.exit(1)


if __name__ == "__main__":
    main()
