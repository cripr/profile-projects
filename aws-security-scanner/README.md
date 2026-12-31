# AWS Security Scanner

A command-line tool that looks for risky settings in an AWS account, ranks them by severity and explains how to fix each one.

It only reads settings. It never changes anything in the account.

## Why

Mature scanners like Prowler run hundreds of checks. This one stays small on purpose: a few checks for common, serious mistakes, with a reason and a fix that are easy to follow.

## What works now

| Check | Severity | What it finds |
|---|---|---|
| S3 public ACL | HIGH | Buckets that anyone can access through their ACL |
| S3 public policy | HIGH | Buckets with a policy that AWS counts as public |
| S3 public access block | MEDIUM | Buckets where the public access block is missing or incomplete |

An ACL or policy is only reported as public if the bucket's own public access block does not stop it. The scanner does not read the account-level block yet, so it can report a bucket that the account settings already protect.

For policies, the scanner asks AWS (`GetBucketPolicyStatus`) instead of reading the rules itself. Policies can have conditions that change who gets in, and a homemade check would easily get those wrong.

See [ROADMAP.md](ROADMAP.md) for what comes next.

## How to run

```bash
pip install -r requirements.txt
python main.py                     # uses your default AWS credentials
python main.py --profile my-test   # uses a named profile
python main.py --json              # prints the report as JSON
```

The exit code tells a script or CI job what happened:

| Code | Meaning |
|---|---|
| 0 | The scan finished with no HIGH findings |
| 1 | At least one HIGH finding |
| 2 | No HIGH findings, but the scan could not read everything (or could not start) |

If the scanner is not allowed to read a bucket, it skips that bucket, prints a warning and scans the rest. Warnings and errors go to stderr, so the JSON on stdout can be saved or piped. The JSON report has two lists: `findings` and `errors`.

## Tests

The tests use `moto`, which imitates AWS locally. No AWS account is needed.

```bash
python -m pytest
```

## How it is organized

```
main.py       reads options, runs the checks, prints the report
finding.py    the Finding and ScanResult structs that the checks use
checks/       one file per AWS service
tests/        tests against fake AWS resources
```
