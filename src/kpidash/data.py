"""Synthetic hourly KPI data for a small 4G/5G network.

Everything here is generated. No value comes from a real network. Each cell
gets a hidden scenario (healthy, coverage, interference, capacity, or a
coverage fault that starts during the period) so the detection rules can be
checked against a known answer.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

COLUMNS = ["timestamp", "site", "cell_id", "technology",
           "rsrp_dbm", "rsrq_db", "sinr_db", "dl_throughput_mbps"]
KPIS = ["rsrp_dbm", "rsrq_db", "sinr_db", "dl_throughput_mbps"]
SCENARIOS = ["healthy", "coverage", "interference", "capacity", "late_coverage"]

# Reporting ranges used to clip values (LTE RSRP / RSRQ ranges, SINR as reported by drive-test tools).
RANGES = {"rsrp_dbm": (-140.0, -44.0), "rsrq_db": (-19.5, -3.0), "sinr_db": (-23.0, 40.0)}
# Simulation choices: carrier bandwidth and peak spectral efficiency.
BANDWIDTH_MHZ = {"LTE": 20.0, "NR": 100.0}
MAX_SPECTRAL_EFF = 5.5


@dataclass(frozen=True)
class Cell:
    site: str
    cell_id: str
    technology: str
    scenario: str


def default_cells():
    """5 sites x 3 sectors. Sites 1 to 3 are LTE, sites 4 and 5 are NR."""
    plan = {  # fixed scenarios for the sample data set
        "S01-1": "healthy", "S01-2": "coverage", "S01-3": "healthy",
        "S02-1": "interference", "S02-2": "healthy", "S02-3": "capacity",
        "S03-1": "healthy", "S03-2": "late_coverage", "S03-3": "healthy",
        "S04-1": "healthy", "S04-2": "interference", "S04-3": "healthy",
        "S05-1": "capacity", "S05-2": "healthy", "S05-3": "coverage",
    }
    return [Cell(cid[:3], cid, "LTE" if int(cid[1:3]) <= 3 else "NR", sc) for cid, sc in plan.items()]


def random_cells(rng, n_sites=5):
    cells = []
    for s in range(1, n_sites + 1):
        for k in range(1, 4):
            cells.append(Cell(f"S{s:02d}", f"S{s:02d}-{k}", "LTE" if s <= 3 else "NR",
                              str(rng.choice(SCENARIOS, p=[0.5, 0.125, 0.125, 0.125, 0.125]))))
    return cells


def _load_profile(hours):
    """Daily traffic shape between 0 and 1, peak around 20:00 (simulation choice)."""
    h = hours % 24
    return 0.15 + 0.75 * np.exp(-((h - 20.0) ** 2) / (2 * 3.5 ** 2)) + 0.25 * np.exp(-((h - 12.0) ** 2) / (2 * 2.5 ** 2))


def _cell_series(cell, n, rng, onset):
    hours = np.arange(n)
    load = np.clip(_load_profile(hours) + rng.normal(0, 0.05, n), 0.05, 0.98)
    rsrp = rng.normal(-88.0, 2.0) + rng.normal(0, 4.0, n)
    sinr = rng.normal(13.0, 1.5) + rng.normal(0, 4.0, n) - 3.0 * load
    rsrq_offset = np.zeros(n)
    faulty = np.zeros(n, dtype=bool)
    if cell.scenario == "coverage":
        faulty[:] = True
    elif cell.scenario == "late_coverage":
        faulty[onset:] = True
    if faulty.any():
        rsrp[faulty] -= 25.0
        sinr[faulty] -= 9.0
    if cell.scenario == "interference":
        sinr -= 13.0
        rsrq_offset -= 3.0
    if cell.scenario == "capacity":
        load = np.clip(load * 1.25 + 0.1, 0.05, 0.99)
    rsrp = np.clip(rsrp, *RANGES["rsrp_dbm"])
    sinr = np.clip(sinr, *RANGES["sinr_db"])
    rsrq = np.clip(-10.8 + 0.25 * sinr - 2.0 * load + rsrq_offset + rng.normal(0, 0.8, n), *RANGES["rsrq_db"])
    se = np.minimum(0.75 * np.log2(1 + 10 ** (sinr / 10)), MAX_SPECTRAL_EFF)
    share = (1 - load) ** (2.0 if cell.scenario == "capacity" else 1.0)
    tput = BANDWIDTH_MHZ[cell.technology] * se * share * rng.uniform(0.85, 1.0, n)
    return rsrp, rsrq, sinr, np.round(tput, 2)


def generate(days=14, start="2026-01-05", seed=2026, cells=None):
    """Return (dataframe, truth). `truth` maps cell_id -> scenario."""
    rng = np.random.default_rng(seed)
    cells = cells if cells is not None else default_cells()
    n = days * 24
    times = pd.date_range(start, periods=n, freq="h")
    onset = n // 2
    frames = []
    for cell in cells:
        rsrp, rsrq, sinr, tput = _cell_series(cell, n, rng, onset)
        frames.append(pd.DataFrame({
            "timestamp": times, "site": cell.site, "cell_id": cell.cell_id, "technology": cell.technology,
            "rsrp_dbm": np.round(rsrp, 1), "rsrq_db": np.round(rsrq, 1), "sinr_db": np.round(sinr, 1),
            "dl_throughput_mbps": tput,
        }))
    df = pd.concat(frames, ignore_index=True)[COLUMNS]
    return df, {c.cell_id: c.scenario for c in cells}


def validate(df):
    """Check that a data frame (for example an uploaded CSV) has the expected columns."""
    missing = [c for c in COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"missing columns: {', '.join(missing)}")
    out = df[COLUMNS].copy()
    out["timestamp"] = pd.to_datetime(out["timestamp"])
    for k in KPIS:
        out[k] = pd.to_numeric(out[k], errors="coerce")
    return out.dropna(subset=KPIS)
