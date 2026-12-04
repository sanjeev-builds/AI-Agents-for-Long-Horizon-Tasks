"""
Reproducible Synthetic Dataset Generator for AAFLHT Pilot Evaluation (seed=42).

All datasets generated here are explicitly SYNTHETIC and contain zero private data.
"""

from __future__ import annotations

import csv
import json
import random
from decimal import Decimal
from pathlib import Path
from typing import Any

MANIFEST_PATH = Path("benchmarks/datasets/manifest.json")


def generate_all_datasets(out_dir: Path = Path("benchmarks/datasets"), seed: int = 42) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    out_dir.mkdir(parents=True, exist_ok=True)
    specs: list[dict[str, Any]] = []

    csv_configs = [
        ("syn_rev_01_small", 5, 3, "date", "revenue", 2, False, 1000, 6000),
        ("syn_rev_02_medium", 24, 6, "date", "revenue", 2, False, 200, 4500),
        ("syn_rev_03_custom_cols", 18, 4, "tx_date", "amount", 2, False, 50, 2000),
        ("syn_rev_04_subcent", 15, 3, "date", "revenue", 3, False, 0, 10),
        ("syn_rev_05_refunds", 20, 4, "order_date", "net_sales", 2, True, 100, 3000),
        ("syn_rev_06_large_vals", 12, 3, "date", "revenue", 2, False, 250000, 950000),
        ("syn_rev_07_full_year", 60, 12, "date", "revenue", 2, False, 500, 8000),
        ("syn_rev_08_dense_120", 120, 6, "tx_date", "amount", 2, False, 10, 500),
        ("syn_rev_09_micro_drift", 30, 3, "date", "revenue", 3, False, 0, 1),
    ]

    for ds_id, rows, months, dcol, acol, decimals, allow_neg, lo, hi in csv_configs:
        fpath = out_dir / f"{ds_id}.csv"
        monthly: dict[str, Decimal] = {}
        with fpath.open("w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([dcol, "region", acol])
            for i in range(rows):
                m = (i % months) + 1
                day = ((i * 7) % 27) + 1
                dstr = f"2026-{m:02d}-{day:02d}"
                scale = 10 ** decimals
                val_int = rng.randint(lo * scale + 1, max(hi * scale, lo * scale + 50))
                if allow_neg and i % 5 == 0:
                    val_int = -abs(val_int // 3)
                dec = (Decimal(val_int) / Decimal(scale)).quantize(Decimal(10) ** -decimals)
                writer.writerow([dstr, rng.choice(["North", "South", "East", "West"]), format(dec, "f")])
                ym = dstr[:7]
                monthly[ym] = monthly.get(ym, Decimal("0")) + dec
        total = sum(monthly.values(), Decimal("0"))
        specs.append(
            {
                "dataset_id": ds_id,
                "synthetic": True,
                "seed": seed,
                "domain": "revenue_v1",
                "file": fpath.name,
                "row_count": rows,
                "date_column": dcol,
                "amount_column": acol,
                "oracle": {
                    "total_revenue": format(total.normalize(), "f"),
                    "monthly_breakdown": {k: format(v.normalize(), "f") for k, v in sorted(monthly.items())},
                },
            }
        )

    json_configs = [
        ("syn_json_01_cloud", 12, "category", "amount", ["compute", "storage", "network"]),
        ("syn_json_02_inventory", 30, "dept", "cost", ["ai_lab", "hpc", "edge", "ops"]),
        ("syn_json_03_precision", 18, "bucket", "value", ["alpha", "beta", "gamma"]),
    ]
    for ds_id, count, gfield, vfield, cats in json_configs:
        fpath = out_dir / f"{ds_id}.json"
        records = []
        grouped: dict[str, Decimal] = {}
        for i in range(count):
            cat = cats[i % len(cats)]
            dec = Decimal(rng.randint(100, 50000)) / Decimal("100")
            records.append({"id": f"r{i+1:03d}", gfield: cat, vfield: float(dec)})
            grouped[cat] = grouped.get(cat, Decimal("0")) + dec
        fpath.write_text(json.dumps(records, indent=2), encoding="utf-8")
        total = sum(grouped.values(), Decimal("0"))
        specs.append(
            {
                "dataset_id": ds_id,
                "synthetic": True,
                "seed": seed,
                "domain": "structured_json_v1",
                "file": fpath.name,
                "row_count": count,
                "group_by_field": gfield,
                "value_field": vfield,
                "oracle": {
                    "record_count": count,
                    "total_value": format(total.normalize(), "f"),
                    "summary_by_category": {k: format(v.normalize(), "f") for k, v in sorted(grouped.items())},
                },
            }
        )

    (out_dir / "manifest.json").write_text(json.dumps({"seed": seed, "datasets": specs}, indent=2), encoding="utf-8")
    return specs


if __name__ == "__main__":
    generated = generate_all_datasets()
    print(f"Generated {len(generated)} synthetic benchmark datasets under benchmarks/datasets/.")
