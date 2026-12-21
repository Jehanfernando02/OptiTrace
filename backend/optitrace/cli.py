"""Command-line interface for OptiTrace (`python -m optitrace ...`)."""
import argparse
import json
from pathlib import Path
import yaml

from optitrace.pipeline.stage0_discovery import run_stage0
from optitrace.pipeline.stage1_floors import run_stage1
from optitrace.pipeline.stage2_tiers import run_stage2
from optitrace.pipeline.stage3_replay import measure_cell_dv, run_stage3
from optitrace.pipeline.stage4_estimation import run_stage4
from optitrace.pipeline.stage5_allocate import run_stage5
from optitrace.pipeline.stage6_validate import run_stage6
from optitrace.pipeline.stage7_plan import run_stage7


def cmd_run(args):
    cfg_path = Path(args.config)
    cfg = yaml.safe_load(cfg_path.read_text()) if cfg_path.exists() else {}
    repo_root = Path(args.repo or cfg_path.parent)
    budget = args.budget if args.budget is not None else int(cfg.get("pipeline", {}).get("default_budget", 35))

    s0 = run_stage0(repo_root)
    services = [s["service_id"] for s in s0["services"]]
    cfg_floors = cfg.get("floors", {})
    s1 = run_stage1(s0["services"], budget=budget, overrides={s: cfg_floors[s] for s in services if s in cfg_floors})
    run_stage2(services)

    measured = {}
    if not args.cold_start and args.dv_csv and Path(args.dv_csv).exists():
        measured = run_stage3(Path(args.dv_csv))

    s4 = run_stage4(measured, services, topology_edges=s0["topology"])
    s5 = run_stage5(services, s4, budget, s1["floors"])
    s6 = run_stage6(services, s1["floors"], budget)
    crit_map = {s["service_id"]: s.get("criticality", "unknown") for s in s0["services"]}
    plan = run_stage7(services, s5["plan"], s1["floors"], s4, crit_map, budget, output_path=args.out)
    plan["stage6_baselines"] = s6["baseline_costs"]
    print(json.dumps(plan, indent=2))
    return 0


def cmd_replay(args):
    res = measure_cell_dv(Path(args.case), args.target, args.inject)
    print(json.dumps(res, indent=2))
    return 0


def cmd_eval(args):
    cfg = yaml.safe_load(Path(args.config).read_text()) if Path(args.config).exists() else {}
    services = list(cfg.get("floors", {}).keys()) or ["api-gateway", "order-service", "payment-service"]
    floors = {s: cfg.get("floors", {}).get(s, "basic") for s in services}
    out = run_stage6(services, floors, args.budget, results_path=Path(args.results) if args.results else None)
    print(json.dumps(out, indent=2))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="optitrace")
    sub = ap.add_subparsers(dest="command", required=True)

    p_run = sub.add_parser("run", help="Run end-to-end OptiTrace pipeline")
    p_run.add_argument("--config", default="config.yaml")
    p_run.add_argument("--repo", default=None)
    p_run.add_argument("--budget", type=int, default=None)
    p_run.add_argument("--cold-start", action="store_true")
    p_run.add_argument("--dv-csv", default=None)
    p_run.add_argument("--out", default=None)
    p_run.set_defaults(func=cmd_run)

    p_rep = sub.add_parser("replay", help="Run single-case masked replay")
    p_rep.add_argument("--case", required=True)
    p_rep.add_argument("--target", required=True)
    p_rep.add_argument("--inject", type=int, required=True)
    p_rep.set_defaults(func=cmd_replay)

    p_eval = sub.add_parser("eval", help="Evaluate baseline plans at budget")
    p_eval.add_argument("--config", default="config.yaml")
    p_eval.add_argument("--budget", type=int, default=35)
    p_eval.add_argument("--results", default=None)
    p_eval.set_defaults(func=cmd_eval)

    args = ap.parse_args(argv)
    return args.func(args)
