"""RxCheck: an evaluated drug-drug interaction checker."""

SEVERITIES = ["Major", "Moderate", "Minor", "None"]
SEVERITY_RANK = {s: i for i, s in enumerate(reversed(SEVERITIES))}  # None=0 ... Major=3

__version__ = "0.1.0"
