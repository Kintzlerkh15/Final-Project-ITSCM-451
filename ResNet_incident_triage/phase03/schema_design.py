"""
PHASE 03 · CONTEXT LAYER SCHEMA DESIGN
Agentic Context Layer Construction Plan

Translates Phase 02 inventory into concrete, queryable data structures.
Documents every design decision with explicit rationale — including what
was deliberately excluded and why.

Key design questions resolved here:
  - How is each context item represented in memory?
  - What freshness / TTL rule governs each item?
  - What is the refusal / fallback behavior when data is stale or missing?
  - Which Phase 02 ambiguities are resolved here, and how?
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
from enum import Enum
from datetime import datetime, timedelta
import json


# ─────────────────────────────────────────────
# ENUMERATIONS
# ─────────────────────────────────────────────

class Priority(str, Enum):
    P1 = "P1"
    P2 = "P2"
    P3 = "P3"
    P4 = "P4"

class CITier(str, Enum):
    TIER_1 = "Tier-1"   # Critical — customer-facing, revenue-bearing
    TIER_2 = "Tier-2"   # Important — internal, supporting Tier-1
    TIER_3 = "Tier-3"   # Non-critical — dev/test, tooling

class RegScope(str, Enum):
    PCI  = "PCI"
    SOX  = "SOX"
    GDPR = "GDPR"
    NONE = "none"

class ContractTier(str, Enum):
    ENTERPRISE = "Enterprise"
    PREMIER    = "Premier"
    STANDARD   = "Standard"

class Confidence(str, Enum):
    HIGH    = "HIGH"
    MEDIUM  = "MEDIUM"
    LOW     = "LOW"
    MISSING = "MISSING"

class TriageDecision(str, Enum):
    ESCALATE_P1 = "ESCALATE_P1"
    HOLD_P2     = "HOLD_P2"
    TIMEOUT     = "TIMEOUT"        # agent could not decide in 90s
    INSUFFICIENT = "INSUFFICIENT"  # agent refused due to data quality


# ─────────────────────────────────────────────
# FRESHNESS POLICY
# Every context field carries a TTL and a staleness action.
# Design decision: strict TTL on live data; lenient TTL on policy data.
# ─────────────────────────────────────────────

@dataclass
class FreshnessPolicy:
    field_id: str
    ttl: timedelta
    staleness_action: str   # "use_with_flag" | "use_conservatively" | "refuse"
    rationale: str

FRESHNESS_POLICIES: List[FreshnessPolicy] = [
    FreshnessPolicy(
        field_id="ci_tier",
        ttl=timedelta(days=90),
        staleness_action="use_conservatively",
        rationale=(
            "CMDB CI tier changes slowly but is often stale (Phase 02: 23% stale). "
            "If stale, treat the CI as one tier higher (Tier-2 → Tier-1) to avoid "
            "missed escalations. Resolves A-01 in favor of conservative posture."
        ),
    ),
    FreshnessPolicy(
        field_id="regulatory_flags",
        ttl=timedelta(days=180),
        staleness_action="use_conservatively",
        rationale=(
            "Regulatory scope rarely changes but consequences of missing it are severe. "
            "If flag is stale (>6 months), treat CI as in-scope. Resolves A-02 "
            "in favor of Legal's preference for conservative escalation."
        ),
    ),
    FreshnessPolicy(
        field_id="open_related_incidents",
        ttl=timedelta(minutes=5),
        staleness_action="refuse",
        rationale=(
            "Storm detection (RU-05) depends on real-time incident count. "
            "A 5-minute-old count is operationally useless for a 90-second decision window. "
            "If ServiceNow is unavailable, agent cannot safely evaluate storm condition → refuse."
        ),
    ),
    FreshnessPolicy(
        field_id="on_call_resolver",
        ttl=timedelta(minutes=15),
        staleness_action="use_with_flag",
        rationale=(
            "PagerDuty schedule changes hourly at most. 15-minute TTL is safe. "
            "If stale, include resolver from cache but flag as 'schedule may have rotated'."
        ),
    ),
    FreshnessPolicy(
        field_id="maintenance_window_active",
        ttl=timedelta(minutes=10),
        staleness_action="refuse",
        rationale=(
            "Maintenance windows affect escalation logic directly (A-04 resolution: "
            "agent does NOT suppress escalation during maintenance — Customer Success wins — "
            "but flags the window in the decision log). Data must be fresh to flag correctly."
        ),
    ),
    FreshnessPolicy(
        field_id="sla_definition",
        ttl=timedelta(days=365),
        staleness_action="use_with_flag",
        rationale=(
            "SLA policy changes only on contract renewal. Annual TTL is conservative. "
            "ServiceNow enforces SLAs in real-time; this is a policy lookup, not a live check."
        ),
    ),
    FreshnessPolicy(
        field_id="incident_history_30d",
        ttl=timedelta(hours=1),
        staleness_action="use_with_flag",
        rationale=(
            "Trailing incident count changes slowly. 1-hour-old data is acceptable "
            "for trend analysis. Flag if stale so agent weights it less heavily."
        ),
    ),
    FreshnessPolicy(
        field_id="recent_deployment",
        ttl=timedelta(minutes=5),
        staleness_action="use_with_flag",
        rationale=(
            "Recent deployment is a causal candidate for the incident. "
            "5-minute TTL keeps this signal fresh enough to be meaningful."
        ),
    ),
]


# ─────────────────────────────────────────────
# CONTEXT SCHEMAS  (the actual data structures)
# ─────────────────────────────────────────────

@dataclass
class ContextField:
    """Wraps any context value with metadata for the agent to reason about."""
    value: Any
    confidence: Confidence
    source: str
    fetched_at: datetime
    ttl: timedelta
    notes: str = ""

    @property
    def is_stale(self) -> bool:
        return datetime.utcnow() > self.fetched_at + self.ttl

    @property
    def age_seconds(self) -> float:
        return (datetime.utcnow() - self.fetched_at).total_seconds()

    def to_dict(self) -> Dict:
        return {
            "value": self.value,
            "confidence": self.confidence.value,
            "source": self.source,
            "fetched_at": self.fetched_at.isoformat(),
            "is_stale": self.is_stale,
            "age_seconds": round(self.age_seconds, 1),
            "notes": self.notes,
        }


@dataclass
class MeaningContext:
    """M-01 through M-06 — what things ARE."""
    incident_priority: ContextField             # M-01
    ci_tier: ContextField                       # M-02
    affected_user_count: ContextField           # M-03 (low confidence)
    regulatory_flags: ContextField              # M-04 (List[RegScope])
    sla_definition: ContextField                # M-05
    service_owner_email: ContextField           # M-06

    def to_dict(self) -> Dict:
        return {k: v.to_dict() for k, v in self.__dict__.items()}


@dataclass
class RelationshipContext:
    """R-01 through R-06 — how things connect."""
    upstream_dependencies: ContextField         # R-01 (List[str] of CI ids)
    customer_accounts: ContextField             # R-02 (MISSING — explicit gap)
    open_related_incidents: ContextField        # R-03 (List[str] of incident ids)
    on_call_resolver: ContextField              # R-04
    downstream_services: ContextField           # R-05 (LOW confidence)
    account_contract_tiers: ContextField        # R-06 (Dict[account_id, ContractTier])

    def to_dict(self) -> Dict:
        return {k: v.to_dict() for k, v in self.__dict__.items()}


@dataclass
class RulesContext:
    """RU-01 through RU-06 — what is required / allowed.
    
    Design decision on RU-04 (MSA penalty data):
      EXPLICITLY EXCLUDED from context layer per Legal's directive (A-03 resolution).
      Agent does not have access to financial penalty amounts.
      This is logged here as a deliberate architectural choice, not an oversight.
    """
    tier1_ci_escalation_policy: ContextField    # RU-01
    regulatory_reporting_rule: ContextField     # RU-02
    change_freeze_active: ContextField          # RU-03
    # RU-04 (sla_breach_penalty) → EXCLUDED — see class docstring
    storm_detection_rule: ContextField          # RU-05
    maintenance_window_active: ContextField     # RU-06

    EXCLUDED_FIELDS: List[str] = field(default_factory=lambda: [
        "sla_breach_penalty_usd (RU-04) — excluded per Legal directive. "
        "Agent operates without financial penalty context. "
        "This is an explicit organizational choice, not a data gap."
    ])

    def to_dict(self) -> Dict:
        result = {k: v.to_dict() for k, v in self.__dict__.items()
                  if isinstance(v, ContextField)}
        result["EXCLUDED_FIELDS"] = self.EXCLUDED_FIELDS
        return result


@dataclass
class HistoryContext:
    """H-01 through H-06 — what has happened."""
    incident_count_30d: ContextField            # H-01
    last_p1_date: ContextField                  # H-02
    mean_ttresolve_p2_minutes: ContextField     # H-03
    prior_false_escalations: ContextField       # H-04 (LOW — no existing report)
    resolution_notes_recent: ContextField       # H-05 (LOW — free text)
    recent_deployment: ContextField             # H-06

    def to_dict(self) -> Dict:
        return {k: v.to_dict() for k, v in self.__dict__.items()}


@dataclass
class IncidentContextPacket:
    """
    The complete context packet assembled by the context layer for one triage run.
    This is the object handed to the agent before it makes its decision.
    """
    incident_id: str
    ci_id: str
    assembled_at: datetime
    meaning: MeaningContext
    relationships: RelationshipContext
    rules: RulesContext
    history: HistoryContext
    assembly_warnings: List[str] = field(default_factory=list)
    assembly_errors: List[str] = field(default_factory=list)

    def is_safe_to_decide(self) -> Tuple[bool, List[str]]:
        """
        Gate: can the agent make a decision with this packet?
        Returns (safe: bool, blockers: List[str])
        
        Hard blockers (agent must refuse):
          - open_related_incidents stale (storm detection breaks)
          - maintenance_window_active stale (A-04 resolution requires accurate flag)
          - ci_tier MISSING (cannot apply RU-01)
        
        Soft warnings (agent proceeds with caveats):
          - regulatory_flags stale → treated conservatively
          - ci_tier stale → treated conservatively
          - affected_user_count LOW → excluded from primary decision
        """
        blockers = []

        if self.relationships.open_related_incidents.is_stale:
            blockers.append(
                "open_related_incidents is stale — storm detection (RU-05) cannot be evaluated."
            )
        if self.rules.maintenance_window_active.is_stale:
            blockers.append(
                "maintenance_window_active is stale — cannot accurately flag maintenance context."
            )
        if self.meaning.ci_tier.confidence == Confidence.MISSING:
            blockers.append(
                "ci_tier is MISSING — cannot apply Tier-1 escalation policy (RU-01)."
            )

        return (len(blockers) == 0), blockers

    def overall_confidence(self) -> Confidence:
        """
        Composite confidence rating for the full packet.
        Rules: if any MISSING → MISSING; if >2 LOW → LOW; else min of all.
        """
        all_fields = []
        for ctx in [self.meaning, self.relationships, self.rules, self.history]:
            for val in ctx.__dict__.values():
                if isinstance(val, ContextField):
                    all_fields.append(val.confidence)

        if Confidence.MISSING in all_fields:
            return Confidence.MISSING
        if all_fields.count(Confidence.LOW) > 2:
            return Confidence.LOW
        if Confidence.LOW in all_fields:
            return Confidence.LOW
        if Confidence.MEDIUM in all_fields:
            return Confidence.MEDIUM
        return Confidence.HIGH

    def to_dict(self) -> Dict:
        return {
            "incident_id": self.incident_id,
            "ci_id": self.ci_id,
            "assembled_at": self.assembled_at.isoformat(),
            "overall_confidence": self.overall_confidence().value,
            "is_safe_to_decide": self.is_safe_to_decide()[0],
            "blockers": self.is_safe_to_decide()[1],
            "assembly_warnings": self.assembly_warnings,
            "assembly_errors": self.assembly_errors,
            "meaning": self.meaning.to_dict(),
            "relationships": self.relationships.to_dict(),
            "rules": self.rules.to_dict(),
            "history": self.history.to_dict(),
        }


# ─────────────────────────────────────────────
# DESIGN DECISION LOG
# Every material design choice is recorded here.
# ─────────────────────────────────────────────

DESIGN_DECISIONS: List[Dict] = [
    {
        "id": "DD-01",
        "resolves_ambiguity": "A-01",
        "decision": (
            "When CMDB CI tier is stale (>90 days), treat the CI as one tier higher. "
            "Real-time monitoring signals do not override CMDB — they are additive. "
            "Rationale: CMDB is the system of record; monitoring signals are not versioned "
            "or auditable. Conservative promotion reduces missed P1s."
        ),
        "trade_off": (
            "Increases false-positive escalation rate. "
            "Accepted: Legal/Compliance preference wins over Engineering precision preference."
        ),
    },
    {
        "id": "DD-02",
        "resolves_ambiguity": "A-02",
        "decision": (
            "Stale regulatory flags (>180 days) are treated as in-scope. "
            "Agent escalates and flags the staleness in the decision log for human review."
        ),
        "trade_off": (
            "Regulatory over-escalation until CMDB is refreshed. "
            "Accepted: missing a reportable incident is a worse outcome than a false alarm."
        ),
    },
    {
        "id": "DD-03",
        "resolves_ambiguity": "A-03",
        "decision": (
            "MSA financial penalty data (RU-04) is EXPLICITLY EXCLUDED from the context layer. "
            "Legal's directive is respected. The agent does not reason about financial exposure."
        ),
        "trade_off": (
            "Agent cannot weight escalation decisions by revenue risk. "
            "Accepted: organizational policy takes precedence over operational optimality."
        ),
    },
    {
        "id": "DD-04",
        "resolves_ambiguity": "A-04",
        "decision": (
            "Active maintenance windows do NOT suppress escalation. "
            "Agent escalates and appends 'MAINTENANCE WINDOW ACTIVE' to the decision log. "
            "Human bridge lead decides whether to stand down."
        ),
        "trade_off": (
            "May trigger unnecessary major incident bridges during planned maintenance. "
            "Accepted: Customer Success and SLA obligations override Change Management convenience."
        ),
    },
    {
        "id": "DD-05",
        "resolves_ambiguity": "A-05",
        "decision": (
            "If agent cannot complete its decision within 90 seconds, "
            "default action is ESCALATE (fail-safe = escalate, not hold). "
            "A TIMEOUT decision record is written to ServiceNow with the reason."
        ),
        "trade_off": (
            "Timeout events increase false-positive escalation rate. "
            "Accepted: a missed P1 is a worse failure mode than an unnecessary bridge call."
        ),
    },
    {
        "id": "DD-06",
        "resolves_ambiguity": "none — new decision",
        "decision": (
            "M-03 (affected_user_count) is retained in the context packet "
            "but flagged as LOW confidence and excluded from the primary decision rule. "
            "It is logged for human review but does not influence the binary escalate/hold output."
        ),
        "trade_off": (
            "Agent ignores a potentially useful signal. "
            "Accepted: an unreliable signal is worse than no signal — it adds noise to the trace log."
        ),
    },
]


# ─────────────────────────────────────────────
# REPORT PRINTER
# ─────────────────────────────────────────────

def print_phase03_report():
    print("=" * 70)
    print("PHASE 03 · CONTEXT LAYER SCHEMA DESIGN")
    print(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)

    print("\n── CONTEXT SCHEMAS ───────────────────────────────────────────────")
    schemas = [
        ("MeaningContext",       MeaningContext),
        ("RelationshipContext",  RelationshipContext),
        ("RulesContext",         RulesContext),
        ("HistoryContext",       HistoryContext),
        ("IncidentContextPacket",IncidentContextPacket),
    ]
    for name, cls in schemas:
        print(f"\n  {name}")
        hints = cls.__dataclass_fields__
        for fname, f in hints.items():
            print(f"    · {fname}")

    print("\n── FRESHNESS POLICIES ────────────────────────────────────────────")
    for fp in FRESHNESS_POLICIES:
        print(f"\n  [{fp.field_id}]  TTL={fp.ttl}  →  on stale: {fp.staleness_action}")
        print(f"    {fp.rationale}")

    print("\n── DESIGN DECISION LOG ───────────────────────────────────────────")
    for dd in DESIGN_DECISIONS:
        print(f"\n  [{dd['id']}]  Resolves: {dd['resolves_ambiguity']}")
        print(f"    Decision    : {dd['decision']}")
        print(f"    Trade-off   : {dd['trade_off']}")

    print("\n" + "=" * 70)
    print("END OF PHASE 03")
    print("=" * 70)


def export_schema_json(path: str = "artifacts/schema_design.json"):
    import os
    os.makedirs(os.path.dirname(path), exist_ok=True)
    data = {
        "generated": datetime.now().isoformat(),
        "freshness_policies": [
            {
                "field_id": fp.field_id,
                "ttl_seconds": fp.ttl.total_seconds(),
                "staleness_action": fp.staleness_action,
                "rationale": fp.rationale,
            }
            for fp in FRESHNESS_POLICIES
        ],
        "design_decisions": DESIGN_DECISIONS,
        "enumerations": {
            "Priority": [e.value for e in Priority],
            "CITier": [e.value for e in CITier],
            "RegScope": [e.value for e in RegScope],
            "ContractTier": [e.value for e in ContractTier],
            "TriageDecision": [e.value for e in TriageDecision],
        },
    }
    with open(path, "w") as f:
        json.dump(data, f, indent=2)
    print(f"\nSchema design exported → {path}")


if __name__ == "__main__":
    print_phase03_report()
    export_schema_json()
