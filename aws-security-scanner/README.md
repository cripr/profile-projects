# AWS Security Scanner

A command-line tool that looks for risky settings in an AWS account, ranks them by severity and explains how to fix each one.

It only reads settings. It never changes anything in the account.

## Why

Mature scanners like Prowler run hundreds of checks. This one stays small on purpose: a few checks for common, serious mistakes, with a reason and a fix that are easy to follow.

## What works now

| Check | Severity | What it finds |
|---|---|---|
| S3 public ACL | HIGH | Buckets that anyone can access through their ACL |
| S3 public access block | MEDIUM | Buckets where the public access block is missing or incomplete |

See [ROADMAP.md](ROADMAP.md) for what comes next.

## How to run

```bash
pip install -r requirements.txt
python main.py                     # uses your default AWS credentials
python main.py --profile my-test   # uses a named profile
```

The exit code is 1 if there is a HIGH finding, so it can fail a CI job.

## Tests

The tests use `moto`, which imitates AWS locally. No AWS account is needed.

```bash
python -m pytest
```

## How it is organized

```
main.py       reads options, runs the checks, prints the report
finding.py    the Finding struct that every check returns
checks/       one file per AWS service
tests/        tests against fake AWS resources
```
