"""Stage 4: value estimation for measured and unmeasured services."""
from collections import deque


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
