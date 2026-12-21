"""Stage 7: monitoring plan, evidence/confidence report, redundancy flags and manifest."""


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


def build_evidence_report(
    services,
    allocated,
    service_dvs,
    confidence_by_svc=None,
    flags_by_svc=None,
):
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
