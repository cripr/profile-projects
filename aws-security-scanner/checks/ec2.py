# EC2 checks
# 1. ask AWS which regions are enabled for the account
# 2. read the security groups of each region
# 3. look for rules that let the whole internet in
# 4. report the sensitive ports those rules open
# 5. skip the regions we are not allowed to read, and report them

from botocore.exceptions import ClientError

from finding import Finding, ScanResult

# these two ranges mean "every address", one for IPv4 and one for IPv6
ANY_IPV4 = "0.0.0.0/0"
ANY_IPV6 = "::/0"

# remote login and databases, which should never face the whole internet
SENSITIVE_PORTS = {
    22: "SSH",
    1433: "SQL Server",
    1521: "Oracle",
    3306: "MySQL",
    3389: "RDP",
    5432: "PostgreSQL",
    6379: "Redis",
    27017: "MongoDB",
}


# without AllRegions, AWS leaves out the regions that are turned off
def get_enabled_regions(ec2):
    regions = []
    for region in ec2.describe_regions()["Regions"]:
        regions.append(region["RegionName"])
    return sorted(regions)


# AWS returns long lists in pages, so read all of them
def get_security_groups(ec2):
    groups = []
    for page in ec2.get_paginator("describe_security_groups").paginate():
        groups += page["SecurityGroups"]
    return groups


def is_open_to_internet(rule):
    for ip_range in rule.get("IpRanges", []):
        if ip_range["CidrIp"] == ANY_IPV4:
            return True
    for ip_range in rule.get("Ipv6Ranges", []):
        if ip_range["CidrIpv6"] == ANY_IPV6:
            return True
    return False


def rule_covers_port(rule, port):
    # -1 means every protocol and every port, and has no port numbers
    if rule["IpProtocol"] == "-1":
        return True
    if rule["IpProtocol"] != "tcp":
        return False
    return rule["FromPort"] <= port <= rule["ToPort"]


# returns the sensitive ports that any rule of the group opens to everyone
def get_open_ports(group):
    open_ports = []
    for port in SENSITIVE_PORTS:
        for rule in group["IpPermissions"]:
            if is_open_to_internet(rule) and rule_covers_port(rule, port):
                open_ports.append(port)
                # one rule is enough, do not list the port twice
                break
    return open_ports


def check_region(ec2, region):
    findings = []
    for group in get_security_groups(ec2):
        open_ports = get_open_ports(group)
        if open_ports:
            names = [f"{SENSITIVE_PORTS[port]} ({port})" for port in open_ports]
            findings.append(Finding(
                severity="HIGH",
                resource=f"{region}/{group['GroupId']} ({group['GroupName']})",
                problem=f"security group lets the whole internet reach: {', '.join(names)}",
                fix="allow only the addresses that need access, or remove the rule",
            ))
    return findings


def check_ec2(session, home_region):
    result = ScanResult()

    try:
        regions = get_enabled_regions(session.client("ec2", region_name=home_region))
    except ClientError as error:
        if error.response["Error"]["Code"] != "UnauthorizedOperation":
            raise
        # one region is better than none, as long as the report says so
        regions = [home_region]
        result.errors.append(
            f"ec2: no permission for {error.operation_name}, only {home_region} was scanned"
        )

    for region in regions:
        try:
            result.findings += check_region(session.client("ec2", region_name=region), region)
        except ClientError as error:
            # companies often lock regions they do not use, so keep scanning the others
            if error.response["Error"]["Code"] != "UnauthorizedOperation":
                raise
            result.errors.append(
                f"ec2 {region}: skipped, no permission for {error.operation_name}"
            )

    return result
