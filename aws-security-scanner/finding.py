from dataclasses import dataclass, field

# lower number = more serious, used for sorting the report
SEVERITY_ORDER = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}


# one problem found in the account
@dataclass
class Finding:
    severity: str
    resource: str
    problem: str
    fix: str


# what a check returns: the problems it found and the parts it could not read
@dataclass
class ScanResult:
    findings: list = field(default_factory=list)
    errors: list = field(default_factory=list)


# most serious first, then by resource name
def sort_findings(findings):
    return sorted(findings, key=lambda f: (SEVERITY_ORDER[f.severity], f.resource))
