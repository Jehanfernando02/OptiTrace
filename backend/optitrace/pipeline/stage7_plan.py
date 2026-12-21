"""Stage 7: monitoring plan, evidence/confidence report, redundancy flags and manifest."""
import json
from pathlib import Path
import subprocess
import time

from optitrace import __version__
from optitrace.pipeline.stage2_tiers import TIER_COSTS


def detect_telemetry_flags(service_dvs, redundant_pairs=None, tool_disagreements=None):
    """
    Detect non-monotone tiers (Deep < Medium, i.e. metric dilution),
    pairwise redundancy, and cross-tool disagreement.
    """
    flags = {s: [] for s in service_dvs}
    for svc, dvs in service_dvs.items():
        if dvs.get("deep", 0.0) < dvs.get("medium", 0.0):
            flags[svc].append({
                "type": "non_monotone_dilution",
                "message": "Deep scores below Medium for this service; extra metrics may add noise.",
            })
    for pair in (redundant_pairs or []):
        s1, s2 = pair[0], pair[1]
        for svc, other in ((s1, s2), (s2, s1)):
            if svc in flags:
                flags[svc].append({
                    "type": "pairwise_redundancy",
                    "message": f"Overlapping diagnostic signal with {other}; single-group DVs may under-state both.",
                })
    for svc in (tool_disagreements or []):
        if svc in flags:
            flags[svc].append({
                "type": "tool_disagreement",
                "message": "BARO and CorrGraph rank this service differently; treat its value as uncertain.",
            })
    return flags


def build_evidence_report(services, allocated, service_dvs, confidence_by_svc=None, flags_by_svc=None):
    """
    Build per-service evidence & confidence profile. Never invents confidence scores:
    outputs 'Insufficient evidence' whenever CI/support data is absent.
    """
    confidence_by_svc = confidence_by_svc or {}
    flags_by_svc = flags_by_svc or {}
    report = {}
    for svc in services:
        tier = allocated[svc]
        dvs = service_dvs.get(svc, {})
        prov = dvs.get("source", "measured")
        ci = confidence_by_svc.get(svc)
        report[svc] = {
            "recommended_tier": tier,
            "diagnostic_value": dvs.get(tier, 0.0),
            "provenance": prov,
            "rca_method": "BARO" if prov == "measured" else "None (predicted)",
            "confidence": ci if ci is not None else "Insufficient evidence",
            "flags": flags_by_svc.get(svc, []),
        }
    return report


def _git_head():
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        return "unknown"


def build_reproducibility_manifest(budget, floors, seed=42, split="train:1-3,test:4-6"):
    """Machine-readable reproducibility record for an OptiTrace run."""
    return {
        "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "optitrace_version": __version__,
        "git_commit": _git_head(),
        "seed": seed,
        "split": split,
        "tier_costs": dict(TIER_COSTS),
        "budget": budget,
        "floor_cost": sum(TIER_COSTS[t] for t in floors.values()),
        "floors": dict(floors),
    }


def build_plan(
    services,
    allocated,
    floors,
    service_dvs,
    criticality_by_svc,
    budget,
    redundant_pairs=None,
    tool_disagreements=None,
    confidence_by_svc=None,
):
    """Construct the complete auditable monitoring plan with plain-language reasons."""
    total_spent = sum(TIER_COSTS[allocated[s]] for s in services)
    floor_cost = sum(TIER_COSTS[floors[s]] for s in services)
    flags_by_svc = detect_telemetry_flags(service_dvs, redundant_pairs, tool_disagreements)
    evidence = build_evidence_report(services, allocated, service_dvs, confidence_by_svc, flags_by_svc)

    plan_entries, warnings = {}, []
    for svc in services:
        tier = allocated[svc]
        cost = TIER_COSTS[tier]
        floor = floors[svc]
        crit = criticality_by_svc.get(svc, "unknown")
        dv = service_dvs.get(svc, {}).get(tier, 0.0)
        prov = service_dvs.get(svc, {}).get("source", "measured")

        if cost == TIER_COSTS[floor] and floor != "basic":
            ev_mode = "floor-forced"
            reason = f"Mandatory Stage 1 floor ({floor.upper()}) enforced for {crit} criticality."
        elif cost > TIER_COSTS[floor]:
            ev_mode = prov
            reason = f"Upgraded {floor.upper()} -> {tier.upper()} (+{cost - TIER_COSTS[floor]}u) using {prov} DV ({dv:+.4f})."
        else:
            ev_mode = "baseline"
            reason = f"Assigned baseline {tier.upper()} tier."

        plan_entries[svc] = {
            "service": svc,
            "tier": tier,
            "cost_units": cost,
            "evidence_mode": ev_mode,
            "provenance": prov,
            "diagnostic_value": dv,
            "stage1_floor": floor,
            "criticality": crit,
            "reason": reason,
            "flags": flags_by_svc.get(svc, []),
        }
        if crit in ("critical", "high") and tier == "basic":
            warnings.append({"service": svc, "severity": "HIGH", "message": f"{svc} ({crit}) assigned only BASIC."})

    return {
        "reproducibility": build_reproducibility_manifest(budget, floors),
        "total_budget_spent": total_spent,
        "budget_adherence_verified": total_spent <= budget,
        "floor_adherence_verified": all(TIER_COSTS[allocated[s]] >= TIER_COSTS[floors[s]] for s in services),
        "infeasible": budget < floor_cost,
        "monitoring_plan": plan_entries,
        "evidence_report": evidence,
        "warnings": warnings,
    }


def run_stage7(services, allocated, floors, service_dvs, criticality_by_svc, budget, output_path=None):
    """Build Stage 7 plan and optionally write JSON to *output_path*."""
    plan = build_plan(services, allocated, floors, service_dvs, criticality_by_svc, budget)
    if output_path is not None:
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(plan, indent=2))
    return plan
