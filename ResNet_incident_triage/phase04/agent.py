"""
PHASE 04 · AGENT IMPLEMENTATION + TRACE LOG
Agentic Context Layer Construction Plan

This module contains:
  1. MockDataLayer   — simulates ServiceNow / CMDB / PagerDuty / Salesforce responses
  2. ContextAssembler — fetches and validates the IncidentContextPacket (Phase 03)
  3. TriageAgent      — applies Phase 03 rules to produce a TriageDecision
  4. TraceLog         — every fetch, evaluation step, and decision is recorded
  5. run_scenario()   — executes a named test scenario end-to-end and prints the full trace

Run directly:
  python phase04/agent.py
  python phase04/agent.py --scenario stale_cmdb
  python phase04/agent.py --scenario timeout
  python phase04/agent.py --scenario storm
  python phase04/agent.py --scenario regulatory_stale
"""

from __future__ import annotations
import sys
import json
import time
import argparse
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

# Import Phase 03 schemas
sys.path.insert(0, "..")
from phase03.schema_design import (
    ContextField, MeaningContext, RelationshipContext,
    RulesContext, HistoryContext, IncidentContextPacket,
    Confidence, CITier, RegScope, ContractTier, TriageDecision,
    FRESHNESS_POLICIES,
)


# ─────────────────────────────────────────────
# TRACE LOG
# ─────────────────────────────────────────────

@dataclass
class TraceEntry:
    step: int
    timestamp: datetime
    component: str   # FETCH | EVALUATE | DECIDE | WARN | ERROR | TIMEOUT
    message: str
    data: Optional[Dict] = None

class TraceLog:
    def __init__(self, incident_id: str):
        self.incident_id = incident_id
        self.entries: List[TraceEntry] = []
        self._step = 0
        self.start_time = datetime.utcnow()

    def _add(self, component: str, message: str, data: Optional[Dict] = None):
        self._step += 1
        self.entries.append(TraceEntry(
            step=self._step,
            timestamp=datetime.utcnow(),
            component=component,
            message=message,
            data=data,
        ))

    def fetch(self, message: str, data: Optional[Dict] = None):
        self._add("FETCH", message, data)

    def evaluate(self, message: str, data: Optional[Dict] = None):
        self._add("EVALUATE", message, data)

    def decide(self, message: str, data: Optional[Dict] = None):
        self._add("DECIDE", message, data)

    def warn(self, message: str, data: Optional[Dict] = None):
        self._add("WARN", message, data)

    def error(self, message: str, data: Optional[Dict] = None):
        self._add("ERROR", message, data)

    def elapsed_seconds(self) -> float:
        return (datetime.utcnow() - self.start_time).total_seconds()

    def print_trace(self):
        print("\n── TRACE LOG ─────────────────────────────────────────────────────")
        print(f"  Incident : {self.incident_id}")
        print(f"  Start    : {self.start_time.strftime('%H:%M:%S.%f')[:-3]}")
        for e in self.entries:
            ts = e.timestamp.strftime("%H:%M:%S.%f")[:-3]
            prefix = {
                "FETCH":    "  📥",
                "EVALUATE": "  🔍",
                "DECIDE":   "  ✅",
                "WARN":     "  ⚠️ ",
                "ERROR":    "  ❌",
                "TIMEOUT":  "  ⏱️ ",
            }.get(e.component, "  · ")
            print(f"\n  [{e.step:02d}] {ts}  {prefix} [{e.component}]")
            print(f"       {e.message}")
            if e.data:
                for k, v in e.data.items():
                    print(f"         {k}: {v}")
        print(f"\n  Total elapsed: {self.elapsed_seconds():.3f}s")

    def to_dict(self) -> Dict:
        return {
            "incident_id": self.incident_id,
            "start_time": self.start_time.isoformat(),
            "elapsed_seconds": self.elapsed_seconds(),
            "entries": [
                {
                    "step": e.step,
                    "timestamp": e.timestamp.isoformat(),
                    "component": e.component,
                    "message": e.message,
                    "data": e.data,
                }
                for e in self.entries
            ],
        }


# ─────────────────────────────────────────────
# MOCK DATA LAYER
# Simulates responses from ServiceNow, CMDB, PagerDuty, Salesforce.
# Each scenario controls what the mocks return.
# ─────────────────────────────────────────────

@dataclass
class ScenarioConfig:
    name: str
    description: str
    incident_id: str
    ci_id: str
    ci_tier: CITier
    ci_tier_age_days: int                   # simulates stale CMDB
    regulatory_flags: List[RegScope]
    reg_flags_age_days: int                 # simulates stale CMDB flag
    open_related_incident_count: int
    open_related_incidents_age_minutes: int
    maintenance_window_active: bool
    maintenance_age_minutes: int
    incident_count_30d: int
    recent_deployment_within_2h: bool
    account_contract_tiers: Dict[str, str]
    simulate_timeout: bool = False
    simulate_servicenow_unavailable: bool = False


SCENARIOS: Dict[str, ScenarioConfig] = {
    "baseline": ScenarioConfig(
        name="baseline",
        description=(
            "Clean, fresh data. Tier-1 CI. No maintenance. No storm. "
            "Should ESCALATE_P1 due to Tier-1 CI policy (RU-01)."
        ),
        incident_id="INC0012345",
        ci_id="CI-WEB-PROD-01",
        ci_tier=CITier.TIER_1,
        ci_tier_age_days=10,
        regulatory_flags=[RegScope.PCI],
        reg_flags_age_days=30,
        open_related_incident_count=0,
        open_related_incidents_age_minutes=1,
        maintenance_window_active=False,
        maintenance_age_minutes=2,
        incident_count_30d=4,
        recent_deployment_within_2h=False,
        account_contract_tiers={"ACC-001": "Enterprise", "ACC-002": "Premier"},
    ),
    "stale_cmdb": ScenarioConfig(
        name="stale_cmdb",
        description=(
            "CMDB CI tier is 100 days old (stale > 90d TTL). "
            "CI is recorded as Tier-2. Per DD-01, treated as Tier-1. "
            "Should ESCALATE_P1 (conservative promotion)."
        ),
        incident_id="INC0012346",
        ci_id="CI-API-GATEWAY-02",
        ci_tier=CITier.TIER_2,
        ci_tier_age_days=100,   # stale
        regulatory_flags=[RegScope.NONE],
        reg_flags_age_days=20,
        open_related_incident_count=1,
        open_related_incidents_age_minutes=2,
        maintenance_window_active=False,
        maintenance_age_minutes=3,
        incident_count_30d=2,
        recent_deployment_within_2h=True,
        account_contract_tiers={"ACC-003": "Standard"},
    ),
    "storm": ScenarioConfig(
        name="storm",
        description=(
            "Tier-2 CI, fresh data, but 4 open related incidents on same CI. "
            "Storm detection rule (RU-05) triggers: ≥ 3 related P2s in 60 min. "
            "Should ESCALATE_P1 via storm rule."
        ),
        incident_id="INC0012347",
        ci_id="CI-DB-PRIMARY-01",
        ci_tier=CITier.TIER_2,
        ci_tier_age_days=15,
        regulatory_flags=[RegScope.SOX],
        reg_flags_age_days=45,
        open_related_incident_count=4,  # triggers storm rule
        open_related_incidents_age_minutes=1,
        maintenance_window_active=False,
        maintenance_age_minutes=2,
        incident_count_30d=7,
        recent_deployment_within_2h=True,
        account_contract_tiers={"ACC-004": "Enterprise"},
    ),
    "regulatory_stale": ScenarioConfig(
        name="regulatory_stale",
        description=(
            "Tier-2 CI. Regulatory flag is 200 days old (stale > 180d TTL). "
            "Per DD-02, treated as in-scope. Should ESCALATE_P1 conservatively."
        ),
        incident_id="INC0012348",
        ci_id="CI-PAYMENT-SVC-03",
        ci_tier=CITier.TIER_2,
        ci_tier_age_days=30,
        regulatory_flags=[RegScope.NONE],    # recorded as none BUT stale
        reg_flags_age_days=200,              # stale > 180d TTL → treated as in-scope
        open_related_incident_count=0,
        open_related_incidents_age_minutes=1,
        maintenance_window_active=False,
        maintenance_age_minutes=2,
        incident_count_30d=1,
        recent_deployment_within_2h=False,
        account_contract_tiers={"ACC-005": "Standard"},
    ),
    "timeout": ScenarioConfig(
        name="timeout",
        description=(
            "Simulates ServiceNow being unavailable mid-assembly. "
            "Agent cannot fetch open_related_incidents. Hard blocker → agent refuses. "
            "Per DD-05 timeout default: ESCALATE_P1."
        ),
        incident_id="INC0012349",
        ci_id="CI-CACHE-PROD-01",
        ci_tier=CITier.TIER_2,
        ci_tier_age_days=20,
        regulatory_flags=[RegScope.NONE],
        reg_flags_age_days=40,
        open_related_incident_count=0,
        open_related_incidents_age_minutes=1,
        maintenance_window_active=False,
        maintenance_age_minutes=2,
        incident_count_30d=3,
        recent_deployment_within_2h=False,
        account_contract_tiers={"ACC-006": "Premier"},
        simulate_servicenow_unavailable=True,
    ),
    "hold_p2": ScenarioConfig(
        name="hold_p2",
        description=(
            "Tier-3 CI. No regulatory scope. No storm. Fresh CMDB. "
            "No escalation triggers fire. Should HOLD_P2."
        ),
        incident_id="INC0012350",
        ci_id="CI-DEV-TOOLS-01",
        ci_tier=CITier.TIER_3,
        ci_tier_age_days=5,
        regulatory_flags=[RegScope.NONE],
        reg_flags_age_days=20,
        open_related_incident_count=1,
        open_related_incidents_age_minutes=2,
        maintenance_window_active=False,
        maintenance_age_minutes=2,
        incident_count_30d=1,
        recent_deployment_within_2h=False,
        account_contract_tiers={"ACC-007": "Standard"},
    ),
}


class MockDataLayer:
    """Simulates external API responses based on a ScenarioConfig."""

    def __init__(self, scenario: ScenarioConfig, trace: TraceLog):
        self.s = scenario
        self.trace = trace
        self._now = datetime.utcnow()

    def _ago(self, **kwargs) -> datetime:
        return self._now - timedelta(**kwargs)

    def fetch_ci_tier(self) -> ContextField:
        time.sleep(0.01)  # simulate network call
        self.trace.fetch(
            f"GET CMDB ci_tier for {self.s.ci_id}",
            {"ci_tier": self.s.ci_tier.value, "age_days": self.s.ci_tier_age_days},
        )
        return ContextField(
            value=self.s.ci_tier,
            confidence=Confidence.MEDIUM if self.s.ci_tier_age_days > 30 else Confidence.HIGH,
            source="ServiceNow CMDB",
            fetched_at=self._ago(days=self.s.ci_tier_age_days),
            ttl=timedelta(days=90),
        )

    def fetch_regulatory_flags(self) -> ContextField:
        time.sleep(0.01)
        self.trace.fetch(
            f"GET CMDB regulatory_flags for {self.s.ci_id}",
            {"flags": [f.value for f in self.s.regulatory_flags],
             "age_days": self.s.reg_flags_age_days},
        )
        return ContextField(
            value=self.s.regulatory_flags,
            confidence=Confidence.HIGH if self.s.reg_flags_age_days < 90 else Confidence.LOW,
            source="ServiceNow CMDB u_regulatory_flag",
            fetched_at=self._ago(days=self.s.reg_flags_age_days),
            ttl=timedelta(days=180),
        )

    def fetch_open_related_incidents(self) -> Optional[ContextField]:
        time.sleep(0.01)
        if self.s.simulate_servicenow_unavailable:
            self.trace.error(
                "ServiceNow unavailable — cannot fetch open_related_incidents",
                {"status": "HTTP 503"},
            )
            return None  # signals hard failure
        self.trace.fetch(
            f"GET ServiceNow related incidents for {self.s.ci_id}",
            {"count": self.s.open_related_incident_count,
             "age_minutes": self.s.open_related_incidents_age_minutes},
        )
        return ContextField(
            value=self.s.open_related_incident_count,
            confidence=Confidence.HIGH,
            source="ServiceNow Incident table",
            fetched_at=self._ago(minutes=self.s.open_related_incidents_age_minutes),
            ttl=timedelta(minutes=5),
        )

    def fetch_maintenance_window(self) -> ContextField:
        time.sleep(0.01)
        self.trace.fetch(
            f"GET ServiceNow maintenance_window for {self.s.ci_id}",
            {"active": self.s.maintenance_window_active,
             "age_minutes": self.s.maintenance_age_minutes},
        )
        return ContextField(
            value=self.s.maintenance_window_active,
            confidence=Confidence.HIGH,
            source="ServiceNow Change module",
            fetched_at=self._ago(minutes=self.s.maintenance_age_minutes),
            ttl=timedelta(minutes=10),
        )

    def fetch_incident_count_30d(self) -> ContextField:
        time.sleep(0.01)
        self.trace.fetch(
            f"GET ServiceNow incident_count_30d for {self.s.ci_id}",
            {"count": self.s.incident_count_30d},
        )
        return ContextField(
            value=self.s.incident_count_30d,
            confidence=Confidence.HIGH,
            source="ServiceNow Incident table",
            fetched_at=self._now,
            ttl=timedelta(hours=1),
        )

    def fetch_recent_deployment(self) -> ContextField:
        time.sleep(0.01)
        self.trace.fetch(
            f"GET ServiceNow recent_deployment for {self.s.ci_id}",
            {"within_2h": self.s.recent_deployment_within_2h},
        )
        return ContextField(
            value=self.s.recent_deployment_within_2h,
            confidence=Confidence.HIGH,
            source="ServiceNow Change table",
            fetched_at=self._now,
            ttl=timedelta(minutes=5),
        )

    def fetch_sla_definition(self) -> ContextField:
        time.sleep(0.005)
        self.trace.fetch("GET ServiceNow SLA definition")
        return ContextField(
            value={"p1_response_minutes": 15, "p1_resolution_hours": 4},
            confidence=Confidence.HIGH,
            source="ServiceNow SLA module",
            fetched_at=self._now,
            ttl=timedelta(days=365),
        )

    def fetch_on_call_resolver(self) -> ContextField:
        time.sleep(0.01)
        self.trace.fetch(f"GET PagerDuty on_call_resolver for {self.s.ci_id}")
        return ContextField(
            value="sre-oncall@company.com",
            confidence=Confidence.HIGH,
            source="PagerDuty API",
            fetched_at=self._now,
            ttl=timedelta(minutes=15),
        )

    def fetch_account_contract_tiers(self) -> ContextField:
        time.sleep(0.01)
        self.trace.fetch(
            f"GET Salesforce contract_tiers for affected accounts",
            {"accounts": self.s.account_contract_tiers},
        )
        return ContextField(
            value=self.s.account_contract_tiers,
            confidence=Confidence.HIGH,
            source="Salesforce CRM",
            fetched_at=self._now,
            ttl=timedelta(hours=24),
        )


# ─────────────────────────────────────────────
# CONTEXT ASSEMBLER
# ─────────────────────────────────────────────

class ContextAssembler:
    """
    Fetches all context items in parallel-order (sequential here for clarity),
    applies freshness policies, and returns a validated IncidentContextPacket.
    """

    def __init__(self, scenario: ScenarioConfig, trace: TraceLog):
        self.data = MockDataLayer(scenario, trace)
        self.trace = trace
        self.scenario = scenario

    def assemble(self) -> IncidentContextPacket:
        warnings: List[str] = []
        errors: List[str] = []
        now = datetime.utcnow()

        # ── MEANING ──────────────────────────────
        ci_tier_field = self.data.fetch_ci_tier()
        if ci_tier_field.is_stale:
            self.trace.warn(
                "ci_tier is stale — applying DD-01: promoting CI tier by one level",
                {"original_tier": ci_tier_field.value.value,
                 "age_days": round(ci_tier_field.age_seconds / 86400, 1)},
            )
            warnings.append("ci_tier stale → promoted one tier per DD-01")
            tier_map = {CITier.TIER_3: CITier.TIER_2, CITier.TIER_2: CITier.TIER_1, CITier.TIER_1: CITier.TIER_1}
            ci_tier_field.value = tier_map[ci_tier_field.value]

        reg_flags_field = self.data.fetch_regulatory_flags()
        if reg_flags_field.is_stale:
            self.trace.warn(
                "regulatory_flags stale — applying DD-02: treating CI as in-scope",
                {"age_days": round(reg_flags_field.age_seconds / 86400, 1)},
            )
            warnings.append("regulatory_flags stale → treated as PCI in-scope per DD-02")
            reg_flags_field.value = [RegScope.PCI]

        meaning = MeaningContext(
            incident_priority=ContextField(
                value="P2", confidence=Confidence.HIGH,
                source="ServiceNow", fetched_at=now, ttl=timedelta(hours=1),
            ),
            ci_tier=ci_tier_field,
            affected_user_count=ContextField(
                value=None, confidence=Confidence.LOW,
                source="ServiceNow u_affected_users (ungoverned)",
                fetched_at=now, ttl=timedelta(hours=1),
                notes="Excluded from primary decision per DD-06",
            ),
            regulatory_flags=reg_flags_field,
            sla_definition=self.data.fetch_sla_definition(),
            service_owner_email=ContextField(
                value="platform-team@company.com", confidence=Confidence.MEDIUM,
                source="ServiceNow CMDB managed_by", fetched_at=now, ttl=timedelta(days=30),
            ),
        )

        # ── RELATIONSHIPS ─────────────────────────
        open_incidents_field = self.data.fetch_open_related_incidents()
        if open_incidents_field is None:
            errors.append("ServiceNow unavailable — open_related_incidents MISSING")
            open_incidents_field = ContextField(
                value=None, confidence=Confidence.MISSING,
                source="ServiceNow (unavailable)",
                fetched_at=datetime(2000, 1, 1),  # epoch → always stale
                ttl=timedelta(minutes=5),
                notes="Hard blocker — per DD-05 timeout default applies",
            )

        relationships = RelationshipContext(
            upstream_dependencies=ContextField(
                value=[f"CI-PARENT-{self.scenario.ci_id}"], confidence=Confidence.MEDIUM,
                source="ServiceNow CMDB Relationship table", fetched_at=now, ttl=timedelta(days=7),
            ),
            customer_accounts=ContextField(
                value=None, confidence=Confidence.MISSING,
                source="No system — Phase 02 gap R-02",
                fetched_at=now, ttl=timedelta(days=1),
                notes="CI-to-customer mapping does not exist in any system",
            ),
            open_related_incidents=open_incidents_field,
            on_call_resolver=self.data.fetch_on_call_resolver(),
            downstream_services=ContextField(
                value=[], confidence=Confidence.LOW,
                source="ServiceNow CMDB (sparse)", fetched_at=now, ttl=timedelta(days=7),
                notes="Downstream mapping known to be incomplete",
            ),
            account_contract_tiers=self.data.fetch_account_contract_tiers(),
        )

        # ── RULES ─────────────────────────────────
        maintenance_field = self.data.fetch_maintenance_window()

        rules = RulesContext(
            tier1_ci_escalation_policy=ContextField(
                value="IF ci_tier == Tier-1 THEN escalate to P1",
                confidence=Confidence.HIGH,
                source="Incident Management Policy v3.2",
                fetched_at=now, ttl=timedelta(days=365),
            ),
            regulatory_reporting_rule=ContextField(
                value="IF regulatory_scope AND duration > 30min THEN notify CISO",
                confidence=Confidence.MEDIUM,
                source="IT Risk Policy Section 4.3",
                fetched_at=now, ttl=timedelta(days=365),
                notes="Duration threshold ambiguous (open_at vs confirmed_impact) — human review required",
            ),
            change_freeze_active=ContextField(
                value=False, confidence=Confidence.HIGH,
                source="ServiceNow Change module", fetched_at=now, ttl=timedelta(hours=1),
            ),
            storm_detection_rule=ContextField(
                value="IF related_open_incidents >= 3 within 60min THEN escalate to P1",
                confidence=Confidence.MEDIUM,
                source="Incident Management Policy Appendix B",
                fetched_at=now, ttl=timedelta(days=365),
                notes="Policy exists; not implemented in ServiceNow — this agent is the first implementation",
            ),
            maintenance_window_active=maintenance_field,
        )

        # ── HISTORY ───────────────────────────────
        history = HistoryContext(
            incident_count_30d=self.data.fetch_incident_count_30d(),
            last_p1_date=ContextField(
                value=(now - timedelta(days=45)).isoformat(),
                confidence=Confidence.HIGH,
                source="ServiceNow Incident table", fetched_at=now, ttl=timedelta(hours=1),
            ),
            mean_ttresolve_p2_minutes=ContextField(
                value=47, confidence=Confidence.MEDIUM,
                source="ServiceNow (resolved_at may be early-closed)",
                fetched_at=now, ttl=timedelta(hours=1),
                notes="Known data quality issue — resolvers close tickets before fix confirmed",
            ),
            prior_false_escalations=ContextField(
                value=None, confidence=Confidence.LOW,
                source="No existing report — Phase 02 gap H-04",
                fetched_at=now, ttl=timedelta(hours=24),
                notes="False escalation rate has never been measured",
            ),
            resolution_notes_recent=ContextField(
                value=None, confidence=Confidence.LOW,
                source="ServiceNow close_notes (ungoverned free text)",
                fetched_at=now, ttl=timedelta(hours=1),
                notes="Excluded from primary decision — unreliable signal",
            ),
            recent_deployment=self.data.fetch_recent_deployment(),
        )

        packet = IncidentContextPacket(
            incident_id=self.scenario.incident_id,
            ci_id=self.scenario.ci_id,
            assembled_at=now,
            meaning=meaning,
            relationships=relationships,
            rules=rules,
            history=history,
            assembly_warnings=warnings,
            assembly_errors=errors,
        )

        self.trace.fetch(
            "Context packet assembled",
            {
                "overall_confidence": packet.overall_confidence().value,
                "is_safe_to_decide": packet.is_safe_to_decide()[0],
                "warnings": len(warnings),
                "errors": len(errors),
            },
        )

        return packet


# ─────────────────────────────────────────────
# TRIAGE AGENT
# ─────────────────────────────────────────────

@dataclass
class TriageResult:
    incident_id: str
    decision: TriageDecision
    confidence_score: float          # 0.0 – 1.0
    reasons: List[str]
    warnings: List[str]
    elapsed_seconds: float
    decided_at: datetime
    context_overall_confidence: str

    def to_dict(self) -> Dict:
        return {
            "incident_id": self.incident_id,
            "decision": self.decision.value,
            "confidence_score": round(self.confidence_score, 3),
            "reasons": self.reasons,
            "warnings": self.warnings,
            "elapsed_seconds": round(self.elapsed_seconds, 3),
            "decided_at": self.decided_at.isoformat(),
            "context_overall_confidence": self.context_overall_confidence,
        }


class TriageAgent:
    """
    Applies Phase 03 design decisions to the IncidentContextPacket
    and returns a TriageResult with a full trace.
    
    Decision rules (in priority order):
      1. Hard blockers present → TIMEOUT (DD-05: default ESCALATE_P1)
      2. Tier-1 CI (after staleness promotion) → ESCALATE_P1 (RU-01)
      3. Storm condition: ≥ 3 open related incidents → ESCALATE_P1 (RU-05)
      4. Regulatory scope (after staleness promotion) → ESCALATE_P1 (RU-02)
      5. No rules fire → HOLD_P2
    """

    TIMEOUT_SECONDS = 90.0

    def __init__(self, trace: TraceLog):
        self.trace = trace

    def decide(self, packet: IncidentContextPacket, elapsed_so_far: float) -> TriageResult:
        reasons: List[str] = []
        warnings: List[str] = list(packet.assembly_warnings)
        confidence_score = 1.0
        decision = TriageDecision.HOLD_P2

        # ── CHECK ELAPSED TIME ────────────────────
        if elapsed_so_far >= self.TIMEOUT_SECONDS:
            self.trace.decide(
                "TIMEOUT — 90s limit reached before decision",
                {"elapsed": elapsed_so_far, "default": "ESCALATE_P1 per DD-05"},
            )
            return TriageResult(
                incident_id=packet.incident_id,
                decision=TriageDecision.ESCALATE_P1,
                confidence_score=0.0,
                reasons=["TIMEOUT — DD-05 default: escalate when agent cannot decide in time"],
                warnings=warnings,
                elapsed_seconds=elapsed_so_far,
                decided_at=datetime.utcnow(),
                context_overall_confidence=packet.overall_confidence().value,
            )

        # ── RULE 0: HARD BLOCKERS ─────────────────
        safe, blockers = packet.is_safe_to_decide()
        if not safe:
            self.trace.decide(
                "Hard blockers present — cannot safely evaluate all rules",
                {"blockers": blockers, "default": "ESCALATE_P1 per DD-05"},
            )
            return TriageResult(
                incident_id=packet.incident_id,
                decision=TriageDecision.ESCALATE_P1,
                confidence_score=0.1,
                reasons=[f"Hard blocker: {b}" for b in blockers]
                       + ["DD-05: timeout/blocker default is ESCALATE_P1"],
                warnings=warnings,
                elapsed_seconds=elapsed_so_far,
                decided_at=datetime.utcnow(),
                context_overall_confidence=packet.overall_confidence().value,
            )

        # ── MAINTENANCE WINDOW FLAG ───────────────
        if packet.rules.maintenance_window_active.value:
            msg = "Maintenance window ACTIVE — flagging per DD-04 (escalation not suppressed)"
            self.trace.warn(msg)
            warnings.append(msg)

        # ── RULE 1: TIER-1 CI (RU-01) ────────────
        ci_tier = packet.meaning.ci_tier.value
        self.trace.evaluate(
            f"RU-01: Checking CI tier",
            {"ci_tier": ci_tier.value if hasattr(ci_tier, 'value') else str(ci_tier)},
        )
        if ci_tier == CITier.TIER_1:
            reason = f"CI {packet.ci_id} is Tier-1 → RU-01 mandates P1 escalation"
            if packet.meaning.ci_tier.is_stale:
                reason += " (tier was promoted from stale CMDB data per DD-01)"
                confidence_score -= 0.15
            reasons.append(reason)
            decision = TriageDecision.ESCALATE_P1
            self.trace.evaluate("RU-01 FIRED — Tier-1 CI", {"reason": reason})

        # ── RULE 2: STORM DETECTION (RU-05) ──────
        related_count = packet.relationships.open_related_incidents.value
        self.trace.evaluate(
            "RU-05: Checking storm condition",
            {"open_related_incidents": related_count, "threshold": 3},
        )
        if isinstance(related_count, int) and related_count >= 3:
            reason = (
                f"Storm condition: {related_count} open related incidents on {packet.ci_id} "
                f"→ RU-05 mandates P1 escalation"
            )
            reasons.append(reason)
            decision = TriageDecision.ESCALATE_P1
            self.trace.evaluate("RU-05 FIRED — storm detected", {"reason": reason})

        # ── RULE 3: REGULATORY SCOPE (RU-02) ─────
        reg_flags = packet.meaning.regulatory_flags.value
        self.trace.evaluate(
            "RU-02: Checking regulatory scope",
            {"flags": [f.value for f in reg_flags] if reg_flags else []},
        )
        if reg_flags and any(f != RegScope.NONE for f in reg_flags):
            reason = (
                f"CI {packet.ci_id} has regulatory scope {[f.value for f in reg_flags]} "
                f"→ escalating to protect regulatory reporting SLA"
            )
            if packet.meaning.regulatory_flags.is_stale:
                reason += " (flags were stale → treated as in-scope per DD-02)"
                confidence_score -= 0.10
            reasons.append(reason)
            decision = TriageDecision.ESCALATE_P1
            self.trace.evaluate("RU-02 FIRED — regulatory scope", {"reason": reason})

        # ── HISTORY CONTEXT (informational) ──────
        incident_count = packet.history.incident_count_30d.value
        self.trace.evaluate(
            "History: recent incident frequency",
            {"incident_count_30d": incident_count},
        )
        if incident_count and incident_count > 5:
            warnings.append(
                f"High incident frequency on {packet.ci_id}: {incident_count} incidents in 30 days"
            )

        if packet.history.recent_deployment.value:
            warnings.append(
                f"Recent deployment on {packet.ci_id} within 2h — likely causal candidate"
            )

        # ── APPLY OVERALL CONTEXT CONFIDENCE ─────
        ctx_confidence = packet.overall_confidence()
        if ctx_confidence == Confidence.LOW:
            confidence_score -= 0.10
        elif ctx_confidence == Confidence.MISSING:
            confidence_score -= 0.25
        confidence_score = max(0.0, min(1.0, confidence_score))

        # ── FINAL DECISION ────────────────────────
        if not reasons:
            reasons.append(
                f"No escalation rules fired for {packet.ci_id} (Tier: {ci_tier.value if hasattr(ci_tier, 'value') else ci_tier}, "
                f"no regulatory scope, no storm) → HOLD_P2 with 15-minute reassessment clock"
            )

        self.trace.decide(
            f"FINAL DECISION: {decision.value}",
            {
                "decision": decision.value,
                "confidence_score": round(confidence_score, 3),
                "reason_count": len(reasons),
                "warning_count": len(warnings),
            },
        )

        return TriageResult(
            incident_id=packet.incident_id,
            decision=decision,
            confidence_score=confidence_score,
            reasons=reasons,
            warnings=warnings,
            elapsed_seconds=elapsed_so_far,
            decided_at=datetime.utcnow(),
            context_overall_confidence=ctx_confidence.value,
        )


# ─────────────────────────────────────────────
# RUNNER
# ─────────────────────────────────────────────

def run_scenario(scenario_name: str, export: bool = True) -> TriageResult:
    scenario = SCENARIOS[scenario_name]

    print("=" * 70)
    print(f"PHASE 04 · AGENT RUN — Scenario: {scenario_name.upper()}")
    print(f"Generated : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)
    print(f"\nScenario  : {scenario.description}")
    print(f"Incident  : {scenario.incident_id}")
    print(f"CI        : {scenario.ci_id}")

    trace = TraceLog(scenario.incident_id)
    start = time.perf_counter()

    # Assemble context
    assembler = ContextAssembler(scenario, trace)
    packet = assembler.assemble()

    elapsed = time.perf_counter() - start

    # Agent decides
    agent = TriageAgent(trace)
    result = agent.decide(packet, elapsed)

    # Print trace
    trace.print_trace()

    # Print result
    print("\n── TRIAGE RESULT ─────────────────────────────────────────────────")
    print(f"  Decision           : {result.decision.value}")
    print(f"  Confidence Score   : {result.confidence_score:.2f}")
    print(f"  Context Confidence : {result.context_overall_confidence}")
    print(f"  Elapsed            : {result.elapsed_seconds:.3f}s")
    print(f"\n  Reasons:")
    for r in result.reasons:
        print(f"    • {r}")
    if result.warnings:
        print(f"\n  Warnings:")
        for w in result.warnings:
            print(f"    ⚠ {w}")

    if export:
        import os
        os.makedirs("artifacts", exist_ok=True)
        output = {
            "scenario": scenario_name,
            "result": result.to_dict(),
            "trace": trace.to_dict(),
            "context_packet": packet.to_dict(),
        }
        path = f"artifacts/run_{scenario_name}.json"
        with open(path, "w") as f:
            json.dump(output, f, indent=2)
        print(f"\n  Full trace exported → {path}")

    print("\n" + "=" * 70)
    print("END OF PHASE 04 RUN")
    print("=" * 70)

    return result


def run_all_scenarios():
    """Run every scenario and produce a summary table."""
    results = {}
    for name in SCENARIOS:
        r = run_scenario(name, export=True)
        results[name] = r
        print()

    print("=" * 70)
    print("SCENARIO SUMMARY")
    print("=" * 70)
    print(f"  {'Scenario':<22} {'Decision':<16} {'Confidence':>10}  Reason count")
    print("  " + "─" * 60)
    for name, r in results.items():
        print(f"  {name:<22} {r.decision.value:<16} {r.confidence_score:>10.2f}  {len(r.reasons)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--scenario", default="all",
                        help="Run a specific scenario or 'all' (default)")
    args = parser.parse_args()

    if args.scenario == "all":
        run_all_scenarios()
    elif args.scenario in SCENARIOS:
        run_scenario(args.scenario)
    else:
        print(f"Unknown scenario '{args.scenario}'. Available: {list(SCENARIOS.keys())}")
        sys.exit(1)
