# AWS Security Scanner

A command-line tool that looks for risky settings in an AWS account and explains how to fix them. It only reads settings and never changes anything.

## Checks

| Check | Severity | What it finds |
|---|---|---|
| S3 public ACL | HIGH | Buckets that anyone can access through their ACL |
| S3 public policy | HIGH | Buckets with a public bucket policy |
| S3 public access block | MEDIUM | Buckets not fully covered by a public access block |
| S3 account public access block | LOW | Accounts where the account-wide block is missing or incomplete |
| EC2 open ports | HIGH | Security groups that let the whole internet reach SSH, RDP or a database port |

The EC2 check covers every region that is enabled in the account.

## How to run

```bash
pip install -r requirements.txt
python main.py                     # uses your default AWS credentials
python main.py --profile my-test   # uses a named profile
python main.py --json              # prints the report as JSON
```

Exit codes: 0 means no HIGH findings, 1 means at least one, and 2 means the scan could not read everything.

## Tests

The tests use `moto` to imitate AWS, so no account is needed.

```bash
python -m pytest
```
