"""Write the synthetic sample data set used by the dashboard.

    python scripts/make_sample.py

Writes data/sample_kpis.csv and data/sample_truth.csv (the hidden scenario of
each cell, used only to check the detection rules).
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from kpidash import data  # noqa: E402


def main():
    df, truth = data.generate(days=14, start="2026-01-05", seed=2026)
    out = ROOT / "data"
    out.mkdir(exist_ok=True)
    df.to_csv(out / "sample_kpis.csv", index=False, lineterminator="\n")
    pd.DataFrame(sorted(truth.items()), columns=["cell_id", "scenario"]).to_csv(
        out / "sample_truth.csv", index=False, lineterminator="\n")
    print(f"wrote data/sample_kpis.csv ({len(df)} rows, {df['cell_id'].nunique()} cells) and data/sample_truth.csv")


if __name__ == "__main__":
    main()
