"""
optitrace/pipeline/stage0_questions.py
======================================
Generate targeted SRE confirmation MCQs from Stage 0 discovery output
(Proposal O6: "questions left for the engineer") and apply confirmed answers.
"""


def generate_sre_questions(discovery: dict) -> list[dict]:
    """
    Build structured MCQ confirmation prompts for uncertain or high-impact facts:
      - unknown criticality
      - missing K8s CPU/memory limits
      - high-cost 'critical' floor candidates
    """
    questions = []
    for svc in discovery.get("services", []):
        sid = svc["service_id"]
        crit = svc.get("criticality", "unknown")
        sources = svc.get("sources", [])

        if crit in ("unknown", "", None):
            questions.append({
                "id": f"crit:{sid}",
                "service_id": sid,
                "field": "criticality",
                "prompt": f"What is the business criticality of '{sid}' (used to set its minimum safety floor)?",
                "options": ["critical", "high", "medium", "low"],
                "reason": "Criticality could not be confirmed from static manifests alone.",
                "sources": sources,
            })
        elif crit == "critical":
            questions.append({
                "id": f"floor:{sid}",
                "service_id": sid,
                "field": "floor_confirm",
                "prompt": f"Confirm mandatory Deep monitoring floor (7u) for critical service '{sid}'?",
                "options": ["deep", "medium", "basic"],
                "reason": "Deep floor consumes 7 budget units; requires engineer sign-off.",
                "sources": sources,
            })

        if svc.get("cpu_limit", "unset") == "unset" or svc.get("memory_limit", "unset") == "unset":
            questions.append({
                "id": f"limits:{sid}",
                "service_id": sid,
                "field": "resource_limits",
                "prompt": f"'{sid}' has unset CPU/memory limits in Kubernetes. Confirm runtime profile?",
                "options": ["compute-bound", "io-bound", "memory-sensitive", "unknown"],
                "reason": "Missing resource limits leave bottleneck type ambiguous.",
                "sources": sources,
            })
    return questions


def apply_sre_answers(discovery: dict, answers: dict[str, str]) -> dict:
    """
    Apply SRE MCQ answers ({question_id: selected_option}) onto a copy of *discovery*
    and mark confirmed fields with provenance='engineer-confirmed'.
    """
    updated = {
        **discovery,
        "services": [dict(s) for s in discovery.get("services", [])],
    }
    by_id = {s["service_id"]: s for s in updated["services"]}

    for qid, val in answers.items():
        if ":" not in qid:
            continue
        kind, sid = qid.split(":", 1)
        if sid not in by_id:
            continue
        svc = by_id[sid]
        if kind == "crit":
            svc["criticality"] = val
            svc["provenance"] = "engineer-confirmed"
        elif kind == "floor":
            svc["confirmed_floor"] = val
            svc["provenance"] = "engineer-confirmed"
        elif kind == "limits":
            svc["runtime_profile"] = val
            svc["provenance"] = "engineer-confirmed"

    return updated
