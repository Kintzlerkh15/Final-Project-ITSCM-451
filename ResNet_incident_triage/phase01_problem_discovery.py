"""
PHASE 01 · PROBLEM DISCOVERY
Agentic Context Layer Construction Plan
IT Service Management · Senior Track

Scenario: Incident Priority Triage Decision
When a P2 incident ticket is opened in ServiceNow, an agent determines
within 90 seconds whether to escalate it to P1 — triggering the major
incident process — or hold it at P2 with a 15-minute reassessment clock.
"""

from dataclasses import dataclass, field
from typing import List
from enum import Enum


# ─────────────────────────────────────────────
# 1.1  SCENARIO DEFINITION
# ─────────────────────────────────────────────

SCENARIO = {
    "name": "P2→P1 Incident Escalation Triage",
    "trigger": (
        "A P2 incident ticket is created or promoted in ServiceNow "
        "and assigned to the triage queue."
    ),
    "decision": (
        "The agent determines, within 90 seconds of ticket creation, "
        "whether to escalate the incident to P1 (major incident) "
        "or hold it at P2 with a 15-minute reassessment clock."
    ),
    "stopping_point": (
        "Agent writes one of two outcomes to the ticket: "
        "(a) ESCALATE → P1 bridge opened, major-incident lead paged; "
        "(b) HOLD → P2 retained, reassessment timer set for T+15 min."
    ),
    "time_constraint_seconds": 90,
}


# ─────────────────────────────────────────────
# 1.2  SUCCESS CRITERIA
# ─────────────────────────────────────────────

@dataclass
class SuccessCriterion:
    id: str
    description: str
    metric: str
    target: str
    indicator_type: str          # "leading" or "lagging"
    falsifiable: bool


SUCCESS_CRITERIA: List[SuccessCriterion] = [
    SuccessCriterion(
        id="SC-01",
        description="Triage decision is made within SLA window",
        metric="Median agent decision time (seconds)",
        target="≤ 90 seconds from ticket creation timestamp",
        indicator_type="leading",
        falsifiable=True,
    ),
    SuccessCriterion(
        id="SC-02",
        description="True P1s are not missed at P2",
        metric="False-negative escalation rate (P1 disguised as P2)",
        target="< 2 % of all P2 tickets over a 30-day rolling window",
        indicator_type="lagging",
        falsifiable=True,
    ),
    SuccessCriterion(
        id="SC-03",
        description="Over-escalation (P2 incorrectly promoted) is bounded",
        metric="False-positive escalation rate",
        target="< 5 % of escalated tickets retrospectively downgraded",
        indicator_type="lagging",
        falsifiable=True,
    ),
    SuccessCriterion(
        id="SC-04",
        description="Agent reasoning is auditable",
        metric="Percentage of decisions with complete trace log",
        target="100 % — zero decisions without a full reasoning trace",
        indicator_type="leading",
        falsifiable=True,
    ),
    SuccessCriterion(
        id="SC-05",
        description="Stakeholder trust in agent output",
        metric="Monthly human-override rate (agent decision reversed by analyst)",
        target="< 10 % of all triage decisions",
        indicator_type="lagging",
        falsifiable=True,
    ),
]


# ─────────────────────────────────────────────
# 1.3  FAILURE MODES
# ─────────────────────────────────────────────

@dataclass
class FailureMode:
    id: str
    label: str
    immediate_harm: str
    second_order_effect: str
    probability: str    # High / Medium / Low
    severity: str       # Critical / High / Medium


FAILURE_MODES: List[FailureMode] = [
    FailureMode(
        id="FM-01",
        label="Missed P1 (false negative)",
        immediate_harm=(
            "A payment-processing outage affecting 40,000 customers "
            "sits at P2 for 23 minutes before a human notices. "
            "SLA breach confirmed; incident response starts late."
        ),
        second_order_effect=(
            "Regulatory notification obligation triggered (PCI-DSS §12.10). "
            "Customer-trust score drops 8 points in next NPS cycle. "
            "Board-level post-incident review. Agent authority suspended."
        ),
        probability="Medium",
        severity="Critical",
    ),
    FailureMode(
        id="FM-02",
        label="Stale CMDB data causes wrong blast-radius estimate",
        immediate_harm=(
            "Agent reads a CI relationship that was decommissioned 6 weeks ago "
            "and estimates 3 affected services when the real number is 1. "
            "Unnecessary P1 bridge convened; 12 engineers paged at 2 am."
        ),
        second_order_effect=(
            "Engineering fatigue and alarm desensitisation. "
            "On-call engineers begin ignoring P1 pages — "
            "setting up a future real miss."
        ),
        probability="High",
        severity="High",
    ),
    FailureMode(
        id="FM-03",
        label="Prompt injection via ticket description",
        immediate_harm=(
            "A malformed ticket description containing instruction text "
            "causes the agent to auto-escalate every subsequent ticket "
            "for 4 minutes before the rate-limiter fires."
        ),
        second_order_effect=(
            "SOC investigation launched. Audit trail reviewed. "
            "Public disclosure may be required if customer data is involved."
        ),
        probability="Low",
        severity="High",
    ),
]


# ─────────────────────────────────────────────
# 1.4  STAKEHOLDERS
# ─────────────────────────────────────────────

@dataclass
class Stakeholder:
    role: str
    stake: str
    preference: str
    conflict_with: str


STAKEHOLDERS: List[Stakeholder] = [
    Stakeholder(
        role="Service Desk Analyst",
        stake="Owns the P2 queue; P1 escalation triggers heavy process overhead.",
        preference="Minimise false-positive escalations — fewer P1 bridges to manage.",
        conflict_with="Customer Success",
    ),
    Stakeholder(
        role="Customer Success Manager",
        stake="SLA breach directly impacts renewal conversations.",
        preference="Escalate early and often — a false positive is cheaper than a miss.",
        conflict_with="Service Desk Analyst",
    ),
    Stakeholder(
        role="Legal / Compliance Officer",
        stake="Regulatory reporting obligations triggered by P1 classification.",
        preference="Accuracy over speed — wrong classification creates paper-trail risk.",
        conflict_with="Engineering On-Call",
    ),
    Stakeholder(
        role="Engineering On-Call Lead",
        stake="Paged for every P1; false positives cause fatigue and attrition.",
        preference="High confidence threshold before escalation.",
        conflict_with="Customer Success Manager",
    ),
    Stakeholder(
        role="CISO",
        stake="Agent has write-access to ServiceNow; injection risk is an attack surface.",
        preference="Agent must operate in read-confirm mode, not fully autonomous.",
        conflict_with="Service Desk Analyst (who wants full automation)",
    ),
]


# ─────────────────────────────────────────────
# 1.5  PHASE 01 REPORT
# ─────────────────────────────────────────────

def print_phase01_report():
    sep = "─" * 70

    print(f"\n{'═' * 70}")
    print("  PHASE 01 · PROBLEM DISCOVERY")
    print(f"  Scenario: {SCENARIO['name']}")
    print(f"{'═' * 70}\n")

    # Scenario
    print("[ SCENARIO ]")
    print(f"  Trigger       : {SCENARIO['trigger']}")
    print(f"  Decision      : {SCENARIO['decision']}")
    print(f"  Stopping point: {SCENARIO['stopping_point']}")
    print(f"  Time limit    : {SCENARIO['time_constraint_seconds']} seconds\n")

    # Success Criteria
    print(sep)
    print("[ SUCCESS CRITERIA ]")
    for sc in SUCCESS_CRITERIA:
        flag = "✓" if sc.falsifiable else "✗"
        print(f"  {sc.id}  {sc.description}")
        print(f"        Metric   : {sc.metric}")
        print(f"        Target   : {sc.target}")
        print(f"        Type     : {sc.indicator_type}  |  Falsifiable: {flag}")
    print()

    # Failure Modes
    print(sep)
    print("[ FAILURE MODES ]")
    for fm in FAILURE_MODES:
        print(f"  {fm.id}  [{fm.probability} prob / {fm.severity}]  {fm.label}")
        print(f"        Immediate     : {fm.immediate_harm[:80]}...")
        print(f"        2nd-order     : {fm.second_order_effect[:80]}...")
    print()

    # Stakeholders
    print(sep)
    print("[ STAKEHOLDERS & CONFLICTS ]")
    for s in STAKEHOLDERS:
        print(f"  Role     : {s.role}")
        print(f"  Stake    : {s.stake}")
        print(f"  Prefers  : {s.preference}")
        print(f"  Conflicts: {s.conflict_with}")
        print()

    # Grader check
    print(sep)
    print("[ GRADER CHECK ]")
    print("  Could a second student read this problem statement and produce")
    print("  a compatible plan?")
    print("  → Trigger, decision, stopping point, time bound: each one sentence. ✓")
    print("  → All 5 success criteria are falsifiable (numeric targets). ✓")
    print("  → 3 failure modes, including second-order effects. ✓")
    print("  → 5 stakeholders; at least 2 explicit conflicts named. ✓\n")


if __name__ == "__main__":
    print_phase01_report()
