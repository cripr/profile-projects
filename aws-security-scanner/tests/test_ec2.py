import boto3
import pytest
from botocore.exceptions import ClientError
from moto import mock_aws

from checks import ec2 as ec2_checks
from checks.ec2 import check_ec2, check_region, get_enabled_regions

REGION = "us-east-1"


# fake AWS, fake keys so a real account is never used
@pytest.fixture
def session(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    with mock_aws():
        yield boto3.Session()


@pytest.fixture
def ec2(session):
    return session.client("ec2", region_name=REGION)


def make_rule(first_port, last_port, ipv4="0.0.0.0/0", protocol="tcp"):
    return {
        "IpProtocol": protocol,
        "FromPort": first_port,
        "ToPort": last_port,
        "IpRanges": [{"CidrIp": ipv4}],
    }


def add_group(ec2, name, rules):
    group_id = ec2.create_security_group(GroupName=name, Description="test")["GroupId"]
    ec2.authorize_security_group_ingress(GroupId=group_id, IpPermissions=rules)
    return group_id


def test_new_account_is_clean(session):
    result = check_ec2(session, REGION)
    assert result.findings == []
    assert result.errors == []


@pytest.mark.parametrize("port, name", ec2_checks.SENSITIVE_PORTS.items())
def test_open_sensitive_port_is_high(ec2, port, name):
    group_id = add_group(ec2, "web", [make_rule(port, port)])
    findings = check_region(ec2, REGION)
    assert len(findings) == 1
    assert findings[0].severity == "HIGH"
    assert findings[0].resource == f"us-east-1/{group_id} (web)"
    assert findings[0].problem.endswith(f": {name} ({port})")


@pytest.mark.parametrize("rule", [
    make_rule(443, 443),
    make_rule(22, 22, ipv4="203.0.113.7/32"),
    make_rule(22, 22, ipv4="10.0.0.0/8"),
    # the ports next to SSH
    make_rule(20, 21),
    make_rule(23, 25),
    make_rule(22, 22, protocol="udp"),
    # ping uses these fields for message types, not ports
    make_rule(-1, -1, protocol="icmp"),
])
def test_harmless_rule_is_clean(ec2, rule):
    add_group(ec2, "web", [rule])
    assert check_region(ec2, REGION) == []


def test_ipv6_is_checked_too(ec2):
    add_group(ec2, "web", [{
        "IpProtocol": "tcp",
        "FromPort": 22,
        "ToPort": 22,
        "Ipv6Ranges": [{"CidrIpv6": "::/0"}],
    }])
    assert check_region(ec2, REGION)[0].problem.endswith(": SSH (22)")


def test_port_range_lists_every_sensitive_port_inside(ec2):
    add_group(ec2, "web", [make_rule(3306, 5432)])
    problem = check_region(ec2, REGION)[0].problem
    assert problem.endswith(": MySQL (3306), RDP (3389), PostgreSQL (5432)")


def test_all_traffic_rule_opens_every_port(ec2):
    add_group(ec2, "web", [{"IpProtocol": "-1", "IpRanges": [{"CidrIp": "0.0.0.0/0"}]}])
    problem = check_region(ec2, REGION)[0].problem
    for port in ec2_checks.SENSITIVE_PORTS:
        assert f"({port})" in problem


def test_two_rules_for_one_port_are_reported_once(ec2):
    add_group(ec2, "web", [make_rule(22, 22), make_rule(20, 30)])
    findings = check_region(ec2, REGION)
    assert len(findings) == 1
    assert findings[0].problem.count("SSH") == 1


def test_open_way_out_is_not_a_problem(ec2):
    group_id = add_group(ec2, "web", [make_rule(443, 443)])
    ec2.authorize_security_group_egress(GroupId=group_id, IpPermissions=[make_rule(22, 22)])
    assert check_region(ec2, REGION) == []


def test_every_enabled_region_is_scanned(session):
    for region in ["us-east-1", "eu-west-1"]:
        add_group(session.client("ec2", region_name=region), "web", [make_rule(22, 22)])

    findings = check_ec2(session, REGION).findings
    regions = [finding.resource.split("/")[0] for finding in findings]
    assert sorted(regions) == ["eu-west-1", "us-east-1"]


def refuse(code, operation):
    raise ClientError({"Error": {"Code": code, "Message": ""}}, operation)


# makes reading the groups fail in one region, the way AWS would
def refuse_region(monkeypatch, locked_region, code):
    real_call = ec2_checks.get_security_groups

    def get_security_groups(ec2):
        if ec2.meta.region_name == locked_region:
            refuse(code, "DescribeSecurityGroups")
        return real_call(ec2)

    monkeypatch.setattr(ec2_checks, "get_security_groups", get_security_groups)


def test_locked_region_is_reported_and_others_are_scanned(session, ec2, monkeypatch):
    add_group(ec2, "web", [make_rule(22, 22)])
    refuse_region(monkeypatch, "eu-west-1", "UnauthorizedOperation")

    result = check_ec2(session, REGION)
    assert result.errors == [
        "ec2 eu-west-1: skipped, no permission for DescribeSecurityGroups"
    ]
    assert len(result.findings) == 1


def test_unreadable_region_list_falls_back_to_one_region(session, ec2, monkeypatch):
    add_group(ec2, "web", [make_rule(22, 22)])
    monkeypatch.setattr(
        ec2_checks,
        "get_enabled_regions",
        lambda ec2: refuse("UnauthorizedOperation", "DescribeRegions"),
    )

    result = check_ec2(session, REGION)
    assert result.errors == [
        "ec2: no permission for DescribeRegions, only us-east-1 was scanned"
    ]
    assert len(result.findings) == 1


def test_other_region_errors_are_not_hidden(session, monkeypatch):
    refuse_region(monkeypatch, "eu-west-1", "InternalError")
    with pytest.raises(ClientError):
        check_ec2(session, REGION)


def test_other_region_list_errors_are_not_hidden(session, monkeypatch):
    monkeypatch.setattr(
        ec2_checks,
        "get_enabled_regions",
        lambda ec2: refuse("InternalError", "DescribeRegions"),
    )
    with pytest.raises(ClientError):
        check_ec2(session, REGION)


def test_region_list_is_sorted(ec2):
    regions = get_enabled_regions(ec2)
    assert REGION in regions
    assert regions == sorted(regions)
