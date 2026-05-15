"""
PHASE 01 · PROBLEM DISCOVERY
Agentic Context Layer Construction Plan
IT Service Management · Senior Track

Problem Statement:
  When a P2 incident ticket is opened in ServiceNow, an agent determines within
  90 seconds whether to escalate it to P1 — triggering the major incident process —
  or hold it at P2 with a 15-minute reassessment clock.
"""

from dataclasses import dataclass, field
from typing import List
from datetime import datetime


# ─────────────────────────────────────────────
# SCENARIO DEFINITION
# ─────────────────────────────────────────────

@dataclass
class Scenario:
    name: str
    trigger: str
    decision: str
    stopping_point: str
    time_constraint_seconds: int

SCENARIO = Scenario(
    name="P2-to-P1 Escalation Triage",
    trigger="A P2 incident ticket is created or promoted in ServiceNow.",
    decision="Escalate to P1 (invoke major incident process) OR hold at P2 (set 15-minute reassessment clock).",
    stopping_point="Agent writes its decision + confidence score to the ticket and halts.",
    time_constraint_seconds=90,
)


# ─────────────────────────────────────────────
# SUCCESS CRITERIA  (must be falsifiable)
# ─────────────────────────────────────────────

@dataclass
class SuccessCriterion:
    id: str
    description: str
    metric: str
    target: str
    indicator_type: str   # "leading" | "lagging"

SUCCESS_CRITERIA: List[SuccessCriterion] = [
    SuccessCriterion(
        id="SC-01",
        description="Decision latency within SLA",
        metric="Time from ticket creation to agent decision write-back",
        target="≤ 90 seconds at P95",
        indicator_type="leading",
    ),
    SuccessCriterion(
        id="SC-02",
        description="Escalation accuracy",
        metric="% of true P1s correctly escalated within the 90-second window",
        target="≥ 95% recall on P1 events over a 30-day trailing window",
        indicator_type="lagging",
    ),
    SuccessCriterion(
        id="SC-03",
        description="False-positive escalation rate",
        metric="% of P2-holds that were later manually escalated to P1 within 30 minutes",
        target="≤ 5% of hold decisions",
        indicator_type="lagging",
    ),
    SuccessCriterion(
        id="SC-04",
        description="Confidence score calibration",
        metric="Brier score of agent confidence predictions vs. final human disposition",
        target="Brier score ≤ 0.15 over 30-day window",
        indicator_type="leading",
    ),
]


# ─────────────────────────────────────────────
# FAILURE MODES  (immediate + second-order)
# ─────────────────────────────────────────────

@dataclass
class FailureMode:
    id: str
    description: str
    immediate_consequence: str
    second_order_effects: List[str]

FAILURE_MODES: List[FailureMode] = [
    FailureMode(
        id="FM-01",
        description="Agent holds a true P1 at P2 (false negative / missed escalation)",
        immediate_consequence=(
            "Major incident process not invoked; resolver team not assembled; "
            "SLA clock for P1 response (15 min) never starts."
        ),
        second_order_effects=[
            "Customer-facing outage extends beyond contractual SLA → financial penalty under MSA.",
            "Regulatory reporting obligation missed if incident touches PCI/SOX-scoped CIs.",
            "Post-incident review reveals gap in agent coverage → organizational trust in automation erodes.",
            "Service Desk agents blamed for missed escalation despite following agent output.",
        ],
    ),
    FailureMode(
        id="FM-02",
        description="Agent escalates a genuine P2 to P1 (false positive / over-escalation)",
        immediate_consequence=(
            "Major incident bridge convened unnecessarily; "
            "senior engineers pulled from other work."
        ),
        second_order_effects=[
            "Resolver fatigue: repeated false P1s cause team to treat future P1 alerts with skepticism.",
            "Management pressure to disable automation → loss of triage efficiency.",
        ],
    ),
    FailureMode(
        id="FM-03",
        description="Agent times out without a decision (context layer unavailable)",
        immediate_consequence="No write-back to ServiceNow; ticket sits unrouted.",
        second_order_effects=[
            "Human triage falls back to manual — but no alert is raised, creating a silent gap.",
            "SLA clock continues; breach occurs with no paper trail attributing fault to automation.",
        ],
    ),
]


# ─────────────────────────────────────────────
# STAKEHOLDERS  (with explicit conflict map)
# ─────────────────────────────────────────────

@dataclass
class Stakeholder:
    role: str
    stake: str
    preferred_outcome: str

@dataclass
class StakeholderConflict:
    party_a: str
    party_b: str
    tension: str

STAKEHOLDERS: List[Stakeholder] = [
    Stakeholder(
        role="Service Desk Manager",
        stake="Team workload and morale.",
        preferred_outcome="Fewer P1 escalations → smaller bridge call burden on L1/L2.",
    ),
    Stakeholder(
        role="Customer Success / Account Management",
        stake="Customer contractual commitments and renewal risk.",
        preferred_outcome="More P1 escalations → faster response → fewer SLA breaches.",
    ),
    Stakeholder(
        role="Legal / Compliance",
        stake="Regulatory reporting accuracy (PCI-DSS, SOX, GDPR incident obligations).",
        preferred_outcome=(
            "Accurate classification every time — over-escalation is preferable "
            "to missed reporting."
        ),
    ),
    Stakeholder(
        role="Engineering / SRE",
        stake="System reliability and on-call load.",
        preferred_outcome="High-precision escalation — false P1s burn on-call hours.",
    ),
    Stakeholder(
        role="ITSM Process Owner",
        stake="Process integrity and audit trail quality.",
        preferred_outcome="Every decision is logged, reproducible, and defensible.",
    ),
]

CONFLICTS: List[StakeholderConflict] = [
    StakeholderConflict(
        party_a="Service Desk Manager",
        party_b="Customer Success",
        tension=(
            "Service Desk wants a high escalation threshold (less work); "
            "Customer Success wants a low threshold (faster SLA protection). "
            "The agent's calibration directly sets this threshold — both will lobby for their number."
        ),
    ),
    StakeholderConflict(
        party_a="Engineering / SRE",
        party_b="Legal / Compliance",
        tension=(
            "Engineering wants precision (low false-positive rate); "
            "Legal prefers recall (never miss a reportable incident). "
            "These objectives pull the confidence threshold in opposite directions."
        ),
    ),
]


# ─────────────────────────────────────────────
# REPORT PRINTER
# ─────────────────────────────────────────────

def print_phase01_report():
    print("=" * 70)
    print("PHASE 01 · PROBLEM DISCOVERY")
    print(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)

    print("\n── SCENARIO ──────────────────────────────────────────────────────")
    print(f"  Name             : {SCENARIO.name}")
    print(f"  Trigger          : {SCENARIO.trigger}")
    print(f"  Decision         : {SCENARIO.decision}")
    print(f"  Stopping point   : {SCENARIO.stopping_point}")
    print(f"  Time constraint  : {SCENARIO.time_constraint_seconds}s")

    print("\n── SUCCESS CRITERIA ──────────────────────────────────────────────")
    for sc in SUCCESS_CRITERIA:
        print(f"\n  [{sc.id}] {sc.description}  ({sc.indicator_type.upper()} indicator)")
        print(f"    Metric : {sc.metric}")
        print(f"    Target : {sc.target}")

    print("\n── FAILURE MODES ─────────────────────────────────────────────────")
    for fm in FAILURE_MODES:
        print(f"\n  [{fm.id}] {fm.description}")
        print(f"    Immediate : {fm.immediate_consequence}")
        print(f"    Second-order effects:")
        for effect in fm.second_order_effects:
            print(f"      • {effect}")

    print("\n── STAKEHOLDERS ──────────────────────────────────────────────────")
    for s in STAKEHOLDERS:
        print(f"\n  Role  : {s.role}")
        print(f"  Stake : {s.stake}")
        print(f"  Wants : {s.preferred_outcome}")

    print("\n── STAKEHOLDER CONFLICTS ─────────────────────────────────────────")
    for c in CONFLICTS:
        print(f"\n  {c.party_a}  vs.  {c.party_b}")
        print(f"    Tension: {c.tension}")

    print("\n" + "=" * 70)
    print("END OF PHASE 01")
    print("=" * 70)


if __name__ == "__main__":
    print_phase01_report()
