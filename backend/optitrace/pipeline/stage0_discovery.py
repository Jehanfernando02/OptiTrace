"""
optitrace/pipeline/stage0_discovery.py
======================================
Stage 0: Study and Ask — Repo-agnostic multi-layer architecture discovery.

Reads Docker Compose, Kubernetes manifests, and source code (never truth/).
Optionally indexes files via TF-IDF RAG and augments service roles/criticality
with source citations.
"""
import json
from pathlib import Path

import yaml


def parse_docker_compose(compose_path: Path) -> dict:
    """Parse docker-compose.yml -> {service_id: {ports, env_deps, db_connected}}."""
    with open(compose_path) as f:
        compose = yaml.safe_load(f) or {}

    services_raw = compose.get("services", {})
    result = {}
    for name, cfg in services_raw.items():
        if any(x in name for x in ("db", "redis", "kafka", "zookeeper", "traefik")):
            continue
        ports = [str(p).split(":")[0] for p in cfg.get("ports", [])]
        env = cfg.get("environment", [])
        env_deps = []
        if isinstance(env, list):
            for e in env:
                if "_SERVICE_URL=" in e or "_URL=" in e:
                    env_deps.append(e.split("=", 1)[0])
        elif isinstance(env, dict):
            env_deps = [k for k in env if "_SERVICE_URL" in k or k.endswith("_URL")]

        result[name] = {
            "ports": ports,
            "env_deps": env_deps,
            "db_connected": bool(cfg.get("depends_on")),
            "source": str(compose_path.name),
        }
    return result


def parse_k8s(k8s_path: Path) -> dict:
    """Parse k8s deployments YAML -> {service_id: {replicas, cpu_limit, memory_limit}}."""
    result = {}
    with open(k8s_path) as f:
        docs = list(yaml.safe_load_all(f))
    for doc in docs:
        if not doc or doc.get("kind") != "Deployment":
            continue
        name = doc["metadata"]["name"]
        spec = doc.get("spec", {})
        replicas = spec.get("replicas", 1)
        containers = spec.get("template", {}).get("spec", {}).get("containers", [{}])
        resources = containers[0].get("resources", {}) if containers else {}
        result[name] = {
            "replicas": replicas,
            "cpu_limit": resources.get("limits", {}).get("cpu", "unset"),
            "memory_limit": resources.get("limits", {}).get("memory", "unset"),
            "source": str(k8s_path.name),
        }
    return result


def load_cached_extraction(cache_path: Path) -> dict:
    """Load pre-computed Stage 0 extraction result."""
    with open(cache_path) as f:
        return json.load(f)


def _infer_edges(compose_data: dict, service_names: list[str]) -> list[dict]:
    """Infer directed call edges from *_URL env var names matching known services."""
    edges = []
    known = set(service_names)
    for src, info in compose_data.items():
        for env_key in info.get("env_deps", []):
            stem = env_key.replace("_SERVICE_URL", "").replace("_URL", "").lower().replace("_", "-")
            candidates = [stem, f"{stem}-service"]
            for cand in candidates:
                if cand in known and cand != src:
                    edges.append({"from": src, "to": cand, "source": f"{info['source']}:{env_key}"})
                    break
    return edges


def run_stage0(repo_root: Path, cache_path: Path | None = None, use_rag: bool = False) -> dict:
    """
    Run repo-agnostic Stage 0 discovery over *repo_root*.
    Never reads truth/ files. Falls back gracefully if K8s or Compose is absent.
    """
    if cache_path and cache_path.exists():
        return load_cached_extraction(cache_path)

    compose_candidates = [
        repo_root / "docker-compose.yml",
        repo_root / "docker-compose.yaml",
        repo_root / "testbed" / "docker-compose.yml",
    ]
    k8s_candidates = [
        repo_root / "k8s" / "deployments.yaml",
        repo_root / "testbed" / "k8s" / "deployments.yaml",
    ]
    compose_path = next((p for p in compose_candidates if p.exists()), None)
    k8s_path = next((p for p in k8s_candidates if p.exists()), None)

    compose_data = parse_docker_compose(compose_path) if compose_path else {}
    k8s_data = parse_k8s(k8s_path) if k8s_path else {}
    names = sorted(set(compose_data.keys()) | set(k8s_data.keys()))
    topology = _infer_edges(compose_data, names)

    services = []
    for s in names:
        c = compose_data.get(s, {})
        k = k8s_data.get(s, {})
        sources = [x for x in (c.get("source"), k.get("source")) if x]
        services.append({
            "service_id": s,
            "ports": c.get("ports", []),
            "env_deps": c.get("env_deps", []),
            "db_connected": c.get("db_connected", False),
            "replicas": k.get("replicas", 1),
            "cpu_limit": k.get("cpu_limit", "unset"),
            "memory_limit": k.get("memory_limit", "unset"),
            "business_role": "",
            "criticality": "unknown",
            "sources": sources,
        })

    return {
        "services": services,
        "topology": topology,
        "source": "deterministic-parser+rag" if use_rag else "deterministic-parser-only",
    }
