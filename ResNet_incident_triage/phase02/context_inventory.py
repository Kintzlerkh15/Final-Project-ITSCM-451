"""
PHASE 02 · CONTEXT INVENTORY
Agentic Context Layer Construction Plan

Four components:  Meaning · Relationships · Rules · History  (MRRH)
Each item is expressed as a queryable shape, not a prose description.
Confidence: HIGH / MEDIUM / LOW / MISSING
"""

import json
from dataclasses import dataclass, field, asdict
from typing import List, Optional
from datetime import datetime


# ─────────────────────────────────────────────
# DATA STRUCTURES
# ─────────────────────────────────────────────

@dataclass
class ContextItem:
    id: str
    component: str          # Meaning | Relationships | Rules | History
    query_shape: str        # What an agent would ask for
    source: str             # System/document/person it lives in today
    owner: str              # Named human owner or "orphaned"
    confidence: str         # HIGH | MEDIUM | LOW | MISSING
    confidence_reason: str  # Why this rating, honestly
    notes: str = ""

@dataclass
class Ambiguity:
    id: str
    question: str
    why_unresolved: str     # Including cases the org has actively avoided
    feeds_phase3: str       # Which Phase 3 design decision this unlocks


# ─────────────────────────────────────────────
# MEANING  — what things are
# ─────────────────────────────────────────────

MEANING_ITEMS: List[ContextItem] = [
    ContextItem(
        id="M-01",
        component="Meaning",
        query_shape="incident_id → priority_definition(P1, P2)",
        source="ServiceNow Incident Classification Policy v3.2 (Confluence)",
        owner="ITSM Process Owner",
        confidence="HIGH",
        confidence_reason="Documented, versioned, reviewed annually. Single source of truth.",
    ),
    ContextItem(
        id="M-02",
        component="Meaning",
        query_shape="ci_id → business_criticality_tier (Tier-1 / Tier-2 / Tier-3)",
        source="CMDB — ServiceNow CMDB module",
        owner="Configuration Manager (Jane R.)",
        confidence="MEDIUM",
        confidence_reason=(
            "Tier assignments exist but 23% of CIs were last reviewed >18 months ago. "
            "Engineering-owned CIs are consistently MEDIUM due to low update cadence."
        ),
    ),
    ContextItem(
        id="M-03",
        component="Meaning",
        query_shape="incident_id → affected_user_count_estimate",
        source="ServiceNow ticket field 'u_affected_users' — self-reported by reporter",
        owner="No owner — free-text field, ungoverned",
        confidence="LOW",
        confidence_reason=(
            "Field is optional and frequently blank or wildly inaccurate. "
            "Reporters guess; no validation exists."
        ),
    ),
    ContextItem(
        id="M-04",
        component="Meaning",
        query_shape="ci_id → regulatory_scope_flags (PCI / SOX / GDPR / none)",
        source="IT Risk Register (SharePoint) + CMDB custom attribute 'u_regulatory_flag'",
        owner="IT Risk Manager (Tom B.) — CMDB attribute orphaned (original owner left)",
        confidence="LOW",
        confidence_reason=(
            "SharePoint register is authoritative but not machine-readable. "
            "CMDB attribute exists but has not been updated since Q2 last year. "
            "Discrepancies between the two are known but unresolved."
        ),
    ),
    ContextItem(
        id="M-05",
        component="Meaning",
        query_shape="sla_id → p1_response_minutes, p1_resolution_hours",
        source="ServiceNow SLA module — OLA/SLA records",
        owner="Service Delivery Manager",
        confidence="HIGH",
        confidence_reason="Machine-readable, enforced by ServiceNow. Accurate.",
    ),
    ContextItem(
        id="M-06",
        component="Meaning",
        query_shape="ci_id → service_owner_email",
        source="CMDB — 'managed_by' field",
        owner="Configuration Manager (Jane R.)",
        confidence="MEDIUM",
        confidence_reason=(
            "Populated for Tier-1 CIs. Missing for ~40% of Tier-2/3. "
            "Org changes cause stale entries; no reconciliation process."
        ),
    ),
]


# ─────────────────────────────────────────────
# RELATIONSHIPS  — how things connect
# ─────────────────────────────────────────────

RELATIONSHIP_ITEMS: List[ContextItem] = [
    ContextItem(
        id="R-01",
        component="Relationships",
        query_shape="ci_id → upstream_dependencies[] (list of CI ids)",
        source="CMDB Relationship table (ServiceNow)",
        owner="Configuration Manager (Jane R.)",
        confidence="MEDIUM",
        confidence_reason=(
            "Tier-1 CI relationships are mapped. Tier-2/3 relationships "
            "are sparse — engineering teams update them only after outages."
        ),
    ),
    ContextItem(
        id="R-02",
        component="Relationships",
        query_shape="ci_id → customer_accounts[] (list of account_ids affected if CI fails)",
        source="No system — inferred manually from CRM + CMDB mapping document (Excel, shared drive)",
        owner="Orphaned — original author left the company",
        confidence="MISSING",
        confidence_reason=(
            "This mapping does not exist in any system. An Excel file approximates it "
            "but was last updated 14 months ago and is not trusted by Customer Success."
        ),
    ),
    ContextItem(
        id="R-03",
        component="Relationships",
        query_shape="incident_id → related_open_incidents[] (same CI or upstream CI)",
        source="ServiceNow — queryable via related incidents module",
        owner="ITSM Process Owner",
        confidence="HIGH",
        confidence_reason="ServiceNow relationship records are maintained automatically.",
    ),
    ContextItem(
        id="R-04",
        component="Relationships",
        query_shape="ci_id → on_call_resolver_group",
        source="PagerDuty API (service → escalation policy → on-call schedule)",
        owner="SRE Lead",
        confidence="HIGH",
        confidence_reason="PagerDuty is authoritative and real-time. API is available.",
    ),
    ContextItem(
        id="R-05",
        component="Relationships",
        query_shape="ci_id → downstream_services[] (what breaks if this CI fails)",
        source="CMDB Relationship table — 'depends_on' inverse",
        owner="Configuration Manager (Jane R.)",
        confidence="LOW",
        confidence_reason=(
            "Downstream impact mapping is the weakest area of the CMDB. "
            "It is populated reactively (post-incident) and is known to be incomplete. "
            "Engineering has deprioritized upstream work for two consecutive quarters."
        ),
    ),
    ContextItem(
        id="R-06",
        component="Relationships",
        query_shape="account_id → contract_tier (Standard / Premier / Enterprise)",
        source="CRM (Salesforce) — Account object, field 'Support_Tier__c'",
        owner="Revenue Operations",
        confidence="HIGH",
        confidence_reason="Salesforce is source of truth; updated by RevOps on contract change.",
    ),
]


# ─────────────────────────────────────────────
# RULES  — what is allowed / required
# ─────────────────────────────────────────────

RULE_ITEMS: List[ContextItem] = [
    ContextItem(
        id="RU-01",
        component="Rules",
        query_shape="incident_id → escalation_policy: IF Tier-1 CI affected THEN escalate to P1",
        source="Incident Management Policy v3.2 (Confluence)",
        owner="ITSM Process Owner",
        confidence="HIGH",
        confidence_reason="Policy is documented, approved, and versioned.",
    ),
    ContextItem(
        id="RU-02",
        component="Rules",
        query_shape="incident_id → regulatory_reporting_rule: IF PCI-scoped CI AND duration > 30 min THEN notify CISO",
        source="IT Risk Policy (SharePoint) — Section 4.3",
        owner="IT Risk Manager (Tom B.)",
        confidence="MEDIUM",
        confidence_reason=(
            "Policy exists but is written in legal prose, not machine-readable. "
            "Duration threshold has been debated — some read it as '30 min from ticket open', "
            "others as '30 min of confirmed impact'. This ambiguity is unresolved."
        ),
    ),
    ContextItem(
        id="RU-03",
        component="Rules",
        query_shape="time_of_day → change_freeze_window: bool",
        source="Change Management Policy + ServiceNow Change module",
        owner="Change Manager",
        confidence="HIGH",
        confidence_reason="ServiceNow enforces freeze windows automatically. Machine-readable.",
    ),
    ContextItem(
        id="RU-04",
        component="Rules",
        query_shape="account_id → sla_breach_penalty_usd",
        source="MSA contracts (Salesforce CPQ attachments — PDF)",
        owner="Legal (contracts team)",
        confidence="MISSING",
        confidence_reason=(
            "Penalty clauses exist in individual MSAs but are not extracted or structured anywhere. "
            "Legal has blocked a prior attempt to centralize this, citing liability concerns. "
            "The organization has actively chosen NOT to make penalty data machine-readable."
        ),
        notes="This is the one item the org has deliberately avoided resolving. Feeds A-03.",
    ),
    ContextItem(
        id="RU-05",
        component="Rules",
        query_shape="incident_id → auto_bridge_rule: IF 3+ related P2s on same CI within 60 min THEN auto-escalate",
        source="Incident Management Policy — Appendix B (storm detection clause)",
        owner="ITSM Process Owner",
        confidence="MEDIUM",
        confidence_reason=(
            "Rule exists in policy but is not implemented in ServiceNow. "
            "Manual process only. No automation has been built."
        ),
    ),
    ContextItem(
        id="RU-06",
        component="Rules",
        query_shape="ci_id → maintenance_window_active: bool",
        source="ServiceNow Change module — planned maintenance records",
        owner="Change Manager",
        confidence="HIGH",
        confidence_reason="Machine-readable. Maintenance windows are entered before execution.",
    ),
]


# ─────────────────────────────────────────────
# HISTORY  — what has happened
# ─────────────────────────────────────────────

HISTORY_ITEMS: List[ContextItem] = [
    ContextItem(
        id="H-01",
        component="History",
        query_shape="ci_id → incident_count_30d (count of incidents in last 30 days)",
        source="ServiceNow Incident table — queryable",
        owner="ITSM Process Owner",
        confidence="HIGH",
        confidence_reason="ServiceNow is the system of record. Data is reliable.",
    ),
    ContextItem(
        id="H-02",
        component="History",
        query_shape="ci_id → last_p1_incident_date",
        source="ServiceNow Incident table",
        owner="ITSM Process Owner",
        confidence="HIGH",
        confidence_reason="Complete historical record in ServiceNow.",
    ),
    ContextItem(
        id="H-03",
        component="History",
        query_shape="ci_id → mean_time_to_resolve_p2_minutes (trailing 90 days)",
        source="ServiceNow Incident table — computed from opened_at / resolved_at",
        owner="ITSM Process Owner",
        confidence="MEDIUM",
        confidence_reason=(
            "Fields exist but 'resolved_at' is set manually by resolvers. "
            "Known issue: some resolvers close tickets before the fix is confirmed, "
            "deflating MTTR. Engineering-owned tickets are worse than Service Desk tickets."
        ),
    ),
    ContextItem(
        id="H-04",
        component="History",
        query_shape="ci_id → prior_false_escalations_count (P1s downgraded to P2 within 2h, trailing 90d)",
        source="ServiceNow — requires custom report (not pre-built)",
        owner="No current owner — would need ITSM Process Owner to commission",
        confidence="LOW",
        confidence_reason=(
            "The data exists in ServiceNow but no report surfaces it. "
            "False escalation rate has never been measured as an operational metric."
        ),
    ),
    ContextItem(
        id="H-05",
        component="History",
        query_shape="incident_id → resolution_notes_text (last 3 P2 incidents on same CI)",
        source="ServiceNow — 'close_notes' field",
        owner="No owner — free-text, ungoverned",
        confidence="LOW",
        confidence_reason=(
            "Field exists but content quality is highly variable. "
            "Some resolvers write detailed RCA notes; others write 'fixed'. "
            "Not reliably queryable for structured information."
        ),
    ),
    ContextItem(
        id="H-06",
        component="History",
        query_shape="ci_id → deployment_event_within_2h: bool (recent change as causal candidate)",
        source="ServiceNow Change table — 'end_date' field on change records",
        owner="Change Manager",
        confidence="HIGH",
        confidence_reason=(
            "ServiceNow Change records are reliable for planned changes. "
            "Emergency changes are less reliably recorded in real-time."
        ),
    ),
]


# ─────────────────────────────────────────────
# AMBIGUITIES  (Phase 3 inputs)
# ─────────────────────────────────────────────

AMBIGUITIES: List[Ambiguity] = [
    Ambiguity(
        id="A-01",
        question=(
            "When the CMDB CI tier is MEDIUM but a real-time monitoring alert "
            "signals Tier-1-level blast radius, which signal wins in the escalation decision?"
        ),
        why_unresolved=(
            "Engineering and CMDB governance have never agreed on a reconciliation rule. "
            "Each team treats their signal as authoritative."
        ),
        feeds_phase3="Schema choice for Meaning component — how to represent CI criticality when sources conflict.",
    ),
    Ambiguity(
        id="A-02",
        question=(
            "What is the agent's decision when a regulatory-scoped CI is affected "
            "but the regulatory flag in the CMDB has not been updated in >6 months — "
            "should it assume the flag is stale and treat as unscoped, or escalate conservatively?"
        ),
        why_unresolved=(
            "Legal prefers conservative escalation; Engineering prefers accuracy. "
            "No policy decision has been made — this ambiguity has been deferred twice."
        ),
        feeds_phase3="Refusal / fallback behavior design — stale-data escalation posture.",
    ),
    Ambiguity(
        id="A-03",
        question=(
            "Should the agent have access to MSA penalty data (RU-04) to factor "
            "financial exposure into the escalation decision?"
        ),
        why_unresolved=(
            "Legal has explicitly blocked machine-readable penalty data "
            "citing liability concerns. The organization has not resolved "
            "whether operational agents should have access to contract terms."
        ),
        feeds_phase3="Decision log: explicit 'NOT included in context layer' decision required.",
    ),
    Ambiguity(
        id="A-04",
        question=(
            "What is the agent's behavior during a known maintenance window — "
            "should it suppress escalation for CIs under planned maintenance, "
            "or escalate regardless because the impact is real?"
        ),
        why_unresolved=(
            "Change Management says suppress (it's expected). "
            "Customer Success says escalate (the customer doesn't care why it's down)."
        ),
        feeds_phase3="Rules schema — maintenance window override logic.",
    ),
    Ambiguity(
        id="A-05",
        question=(
            "If the agent cannot complete its decision within 90 seconds "
            "(e.g., CMDB is unavailable), what is the default: escalate or hold?"
        ),
        why_unresolved=(
            "No policy exists for agentic timeout behavior. "
            "Timeout behavior has not been defined for any automated ITSM decision to date."
        ),
        feeds_phase3="Refusal / fallback design — timeout default posture.",
    ),
]


# ─────────────────────────────────────────────
# REPORT + JSON EXPORT
# ─────────────────────────────────────────────

ALL_ITEMS = MEANING_ITEMS + RELATIONSHIP_ITEMS + RULE_ITEMS + HISTORY_ITEMS


def confidence_summary():
    summary = {"HIGH": 0, "MEDIUM": 0, "LOW": 0, "MISSING": 0}
    for item in ALL_ITEMS:
        summary[item.confidence] += 1
    return summary


def print_phase02_report():
    print("=" * 70)
    print("PHASE 02 · CONTEXT INVENTORY")
    print(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)

    for component, items in [
        ("MEANING", MEANING_ITEMS),
        ("RELATIONSHIPS", RELATIONSHIP_ITEMS),
        ("RULES", RULE_ITEMS),
        ("HISTORY", HISTORY_ITEMS),
    ]:
        print(f"\n── {component} ({'─' * (58 - len(component))})")
        for item in items:
            print(f"\n  [{item.id}] [{item.confidence}]  {item.query_shape}")
            print(f"    Source : {item.source}")
            print(f"    Owner  : {item.owner}")
            print(f"    Why    : {item.confidence_reason}")
            if item.notes:
                print(f"    Note   : {item.notes}")

    print("\n── CONFIDENCE SUMMARY ────────────────────────────────────────────")
    for level, count in confidence_summary().items():
        bar = "█" * count
        print(f"  {level:7} : {bar} ({count})")

    print("\n── AMBIGUITIES → PHASE 3 INPUTS ─────────────────────────────────")
    for a in AMBIGUITIES:
        print(f"\n  [{a.id}]  {a.question}")
        print(f"    Why unresolved : {a.why_unresolved}")
        print(f"    Feeds Phase 3  : {a.feeds_phase3}")

    print("\n" + "=" * 70)
    print("END OF PHASE 02")
    print("=" * 70)


def export_inventory_json(path: str = "artifacts/context_inventory.json"):
    data = {
        "generated": datetime.now().isoformat(),
        "items": [asdict(i) for i in ALL_ITEMS],
        "ambiguities": [asdict(a) for a in AMBIGUITIES],
        "confidence_summary": confidence_summary(),
    }
    import os
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(data, f, indent=2)
    print(f"\nInventory exported → {path}")


if __name__ == "__main__":
    print_phase02_report()
    export_inventory_json()
