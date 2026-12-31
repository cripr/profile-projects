# Roadmap

Target finish: January 12, 2027

## 1. Outline (days 1-2)
- [x] Finding struct, S3 ACL and public access block checks, tests
- [x] JSON output option, clear errors for missing credentials or permissions

## 2. Checks
- [ ] S3: buckets made public by a bucket policy
- [ ] S3: account-level public access block (it overrides bucket settings)
- [ ] EC2: security groups open to the internet on SSH, RDP and database ports
- [ ] EC2: scan every enabled region
- [ ] IAM: policies that allow every action on every resource
- [ ] IAM: users without MFA, old access keys
- [ ] CloudTrail: logging turned off

## 3. Ranking and report
- [ ] Risk score that combines severity and exposure
- [ ] HTML report
- [ ] Ignore file for accepted risks, with a required reason

## 4. Demo and finish
- [ ] Terraform for a deliberately insecure test setup
- [ ] Read-only IAM policy for the scanner itself
- [ ] Run on a real test account (needs my AWS account), compare with Prowler
- [ ] Final write-up with design choices and limits
