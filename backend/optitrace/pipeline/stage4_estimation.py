"""Stage 4: value estimation for measured and unmeasured services."""
from collections import deque
import json
from pathlib import Path

from optitrace.pipeline.stage2_tiers import TIER_NAMES

DEPENDANT_WEIGHT = 0.008
CENTRALITY_WEIGHT = 0.012
DEPTH_BONUS = 0.005


def compute_topology_features(services, topology_edges):
    """Compute dependants, degree centrality and BFS depth from Stage 0 edges."""
    in_deg = {s: 0 for s in services}
    out_adj = {s: [] for s in services}
    undir_adj = {s: set() for s in services}

    for edge in topology_edges:
        u, v = edge.get("from"), edge.get("to")
        if u in out_adj and v in in_deg and u != v:
            out_adj[u].append(v)
            in_deg[v] += 1
            undir_adj[u].add(v)
            undir_adj[v].add(u)

    roots = [s for s in services if in_deg[s] == 0] or (services[:1] if services else [])
    depth = {s: 2 for s in services}
    q = deque()
    for r in roots:
        depth[r] = 0
        q.append(r)
    seen = set(roots)
    while q:
        curr = q.popleft()
        for nxt in out_adj[curr]:
            if nxt not in seen:
                seen.add(nxt)
                depth[nxt] = min(3, depth[curr] + 1)
                q.append(nxt)

    max_deg = max((len(undir_adj[s]) for s in services), default=1) or 1
    return {
        s: {
            "dependants": in_deg[s],
            "centrality": round(min(0.95, 0.25 + 0.65 * (len(undir_adj[s]) / max_deg)), 3),
            "depth": depth[s],
        }
        for s in services
    }


def load_topology_from_stage0(stage0_path):
    """Load topology edges from a Stage 0 extraction JSON file."""
    if not stage0_path or not Path(stage0_path).exists():
        return []
    return json.loads(Path(stage0_path).read_text()).get("topology", [])


def structure_prior_dv(svc, features=None):
    """Linear structural prior for cold-start or unmeasured services."""
    feat = (features or {}).get(svc, {"dependants": 0, "centrality": 0.3, "depth": 2})
    base = (
        feat["dependants"] * DEPENDANT_WEIGHT
        + feat["centrality"] * CENTRALITY_WEIGHT
        + max(0, 3 - feat["depth"]) * DEPTH_BONUS
    )
    return {"basic": 0.0, "medium": round(base * 0.7, 4), "deep": round(base, 4)}


def fill_missing_with_lookup(measured_by_fault, services):
    """
    Fill unmeasured services using the mean measured DV per tier across observed services.
    Note: ML imputation (RandomForest) failed to beat this lookup table in SEED=4026 evaluation
    and is excluded from Stage 4.
    """
    if not measured_by_fault:
        return {}
    tier_means = {}
    for tier in TIER_NAMES:
        vals = [
            entry[tier]
            for svc_dvs in measured_by_fault.values()
            for entry in (svc_dvs.values() if isinstance(next(iter(svc_dvs.values()), {}), dict) else [svc_dvs])
            if tier in entry
        ]
        tier_means[tier] = round(sum(vals) / len(vals), 4) if vals else 0.0

    filled = {}
    for svc in services:
        if svc in measured_by_fault:
            src = measured_by_fault[svc]
            if isinstance(next(iter(src.values()), {}), dict):
                filled[svc] = {
                    t: round(sum(f_map[t] for f_map in src.values()) / len(src), 4)
                    for t in TIER_NAMES
                }
            else:
                filled[svc] = {t: float(src.get(t, 0.0)) for t in TIER_NAMES}
        else:
            filled[svc] = dict(tier_means)
    return filled


def apply_interaction_discounts(service_dvs, interaction_results, redundancy_threshold=0.01, discount_factor=0.5):
    """Discount the lower-DV service in any negatively interacting pair to avoid double-counting."""
    adjusted = {svc: dict(vals) for svc, vals in service_dvs.items()}
    discounts = []

    for pair_key, info in interaction_results.items():
        if "|" not in pair_key:
            continue
        s1, s2 = pair_key.split("|", 1)
        if s1 not in adjusted or s2 not in adjusted:
            continue
        excess = info.get("excess_baro", 0.0)
        if excess < -redundancy_threshold:
            overlap = abs(excess) * discount_factor
            target = s1 if adjusted[s1].get("deep", 0.0) <= adjusted[s2].get("deep", 0.0) else s2
            for tier in ("medium", "deep"):
                adjusted[target][tier] = round(max(0.0, adjusted[target].get(tier, 0.0) - overlap), 6)
            discounts.append({
                "pair": [s1, s2],
                "excess_baro": round(excess, 6),
                "discounted_service": target,
                "discount_applied": round(overlap, 6),
            })
    return adjusted, discounts


def run_stage4(measured_dvs, services, topology_edges=None, stage0_path=None):
    """
    Combine measured DVs (including zero/negative measured values) with lookup and
    dynamic Stage 0 structural priors for unmeasured or cold-start services.
    """
    edges = topology_edges
    if edges is None and stage0_path is not None:
        edges = load_topology_from_stage0(stage0_path)
    features = compute_topology_features(services, edges) if edges else None
    lookup_dvs = fill_missing_with_lookup(measured_dvs, services) if measured_dvs else {}

    out = {}
    for svc in services:
        if measured_dvs and svc in measured_dvs:
            out[svc] = {**{t: float(measured_dvs[svc][t]) for t in TIER_NAMES}, "source": "measured"}
        elif svc in lookup_dvs:
            out[svc] = {**lookup_dvs[svc], "source": "predicted-lookup"}
        else:
            out[svc] = {**structure_prior_dv(svc, features=features), "source": "predicted-structure"}
    return out
