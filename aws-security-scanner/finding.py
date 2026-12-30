from dataclasses import dataclass

# lower number = more serious, used for sorting the report
SEVERITY_ORDER = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}


# one problem found in the account
@dataclass
class Finding:
    severity: str
    resource: str
    problem: str
    fix: str


# most serious first, then by resource name
def sort_findings(findings):
    return sorted(findings, key=lambda f: (SEVERITY_ORDER[f.severity], f.resource))
