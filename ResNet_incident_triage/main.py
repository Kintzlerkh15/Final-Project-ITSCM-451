"""
MAIN RUNNER — Incident Priority Triage Agent
Agentic Context Layer Construction Plan

Executes all five phases in sequence and produces:
  - Console output for each phase
  - JSON artifacts in /artifacts/
  - A final summary

Usage:
  python main.py                   # Run all phases
  python main.py --phase 1         # Run a single phase
  python main.py --scenario storm  # Run one Phase 04 scenario
"""

import sys
import os
import argparse
import json
from datetime import datetime

# Add project root to path
sys.path.insert(0, os.path.dirname(__file__))


def run_phase01():
    from phase01.problem_discovery import print_phase01_report
    print_phase01_report()


def run_phase02():
    from phase02.context_inventory import print_phase02_report, export_inventory_json
    print_phase02_report()
    export_inventory_json("artifacts/context_inventory.json")


def run_phase03():
    from phase03.schema_design import print_phase03_report, export_schema_json
    print_phase03_report()
    export_schema_json("artifacts/schema_design.json")


def run_phase04(scenario: str = "all"):
    from phase04.agent import run_scenario, run_all_scenarios, SCENARIOS
    if scenario == "all":
        run_all_scenarios()
    elif scenario in SCENARIOS:
        run_scenario(scenario, export=True)
    else:
        print(f"Unknown scenario '{scenario}'. Available: {list(SCENARIOS.keys())}")
        sys.exit(1)


def run_phase05():
    from phase05.retrospective import Retrospective
    retro = Retrospective()
    retro.run_all()
    retro.print_report()
    retro.export_json("artifacts/retrospective.json")


def print_banner():
    print("\n" + "█" * 70)
    print("█" + " " * 68 + "█")
    print("█   INCIDENT PRIORITY TRIAGE AGENT                                 █")
    print("█   Agentic Context Layer Construction Plan                         █")
    print("█   P2 → P1 Escalation Decision | ServiceNow ITSM                  █")
    print("█" + " " * 68 + "█")
    print("█" * 70 + "\n")


def print_final_summary():
    print("\n" + "█" * 70)
    print("█   ALL PHASES COMPLETE                                             █")
    print("█" * 70)
    print(f"\n  Generated artifacts:")
    artifacts_dir = "artifacts"
    if os.path.exists(artifacts_dir):
        for f in sorted(os.listdir(artifacts_dir)):
            size = os.path.getsize(os.path.join(artifacts_dir, f))
            print(f"    {f:<40}  {size:>8} bytes")
    print(f"\n  Completed: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Incident Priority Triage Agent — All Phases"
    )
    parser.add_argument(
        "--phase", type=int, choices=[1, 2, 3, 4, 5],
        help="Run a single phase (1–5). Default: run all."
    )
    parser.add_argument(
        "--scenario",
        help="Phase 04 only: run a specific scenario (baseline, stale_cmdb, storm, regulatory_stale, timeout, hold_p2)"
    )
    args = parser.parse_args()

    os.makedirs("artifacts", exist_ok=True)
    print_banner()

    if args.phase == 1:
        run_phase01()
    elif args.phase == 2:
        run_phase02()
    elif args.phase == 3:
        run_phase03()
    elif args.phase == 4:
        run_phase04(args.scenario or "all")
    elif args.phase == 5:
        run_phase05()
    else:
        # Run all five phases in sequence
        print("Running all five phases...\n")

        print("▶ PHASE 01 — Problem Discovery")
        run_phase01()
        print()

        print("▶ PHASE 02 — Context Inventory")
        run_phase02()
        print()

        print("▶ PHASE 03 — Schema Design")
        run_phase03()
        print()

        print("▶ PHASE 04 — Agent + Trace Log (all scenarios)")
        run_phase04("all")
        print()

        print("▶ PHASE 05 — Retrospective")
        run_phase05()

        print_final_summary()
