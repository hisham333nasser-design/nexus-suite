"""Command line entry point: ``python -m nexus demo`` / ``bench``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import bench, db, eta_match, landed_cost, outflow, report, synth


def _print_summary(counts: dict[str, int]) -> None:
    width = max(len(k) for k in counts)
    print("Workspace rows")
    for key, value in counts.items():
        print(f"  {key:<{width}}  {value:>10,}")


def cmd_demo(args: argparse.Namespace) -> int:
    con = db.connect(":memory:")
    counts = synth.generate(con, seed=args.seed, bills=args.bills)
    _print_summary(counts)

    eta = eta_match.reconcile(con)
    kpis = outflow.outflow_kpis(con)
    lc = landed_cost.landed_cost_summary(con)

    print("\nAP x ETA reconciliation")
    for verdict, n in eta["summary"].items():
        if n:
            print(f"  {verdict:<20} {n:>8,}")
    print(f"  {'missing value':<20} {eta['missing_in_odoo_value']:>15,.2f} EGP")

    print("\nCash outflow")
    print(f"  paid total           {kpis['total_paid']:>15,.2f} EGP")
    print(f"  payments             {kpis['payments']:>15,}")
    print(f"  average per week     {kpis['avg_week']:>15,.2f} EGP")

    print("\nLanded cost")
    print(f"  lines                {lc['lines']:>15,}")
    print(f"  landed value         {lc['landed']:>15,.2f} EGP")
    print(f"  margin               {lc['margin']:>15,.2f} EGP")
    print(f"  below-cost lines     {lc['negative_margin_lines']:>15,}")

    out = Path(args.out)
    dash = report.build_dashboard(con, out / "dashboard.html")
    report.export_csv(outflow.weekly_outflow(con), out / "weekly_outflow.csv")
    report.export_csv(eta["results"], out / "eta_reconciliation.csv")
    report.export_csv(landed_cost.landed_cost(con), out / "landed_cost.csv")
    print(f"\nArtifacts written to {out.resolve()}")
    print(f"  dashboard.html        ({dash['weeks']} weeks, {dash['eta_matched']} ETA matches)")
    con.close()
    return 0


def cmd_bench(args: argparse.Namespace) -> int:
    rows = bench.run(bills=args.bills, seed=args.seed)
    print(bench.render(rows))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="nexus",
        description="Nexus Suite - internal finance operations demo (synthetic data).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    demo = sub.add_parser("demo", help="generate a workspace, run every report and write artifacts")
    demo.add_argument("--bills", type=int, default=12_000, help="number of vendor bills (scale knob)")
    demo.add_argument("--seed", type=int, default=7, help="generator seed (deterministic data)")
    demo.add_argument("--out", default="out", help="output folder for the dashboard and CSVs")
    demo.set_defaults(func=cmd_demo)

    b = sub.add_parser("bench", help="time each pipeline stage on an in-memory workspace")
    b.add_argument("--bills", type=int, default=12_000)
    b.add_argument("--seed", type=int, default=7)
    b.set_defaults(func=cmd_bench)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
