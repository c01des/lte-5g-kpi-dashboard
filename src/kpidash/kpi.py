"""Filters, per-cell statistics, critical-cell detection and suggested actions."""
import tomllib
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from .data import KPIS

DEFAULT_CONFIG = Path(__file__).resolve().parents[2] / "config" / "thresholds.toml"

LABELS = {"rsrp_dbm": "RSRP [dBm]", "rsrq_db": "RSRQ [dB]", "sinr_db": "SINR [dB]",
          "dl_throughput_mbps": "DL throughput [Mbit/s]"}

# Rule-based suggestions shown for each diagnosis. They are standard first
# checks for each kind of problem, not results of this project.
ACTIONS = {
    "coverage": [
        "Check antenna tilt and azimuth against the design (reduce downtilt if the cell edge is short).",
        "Check for hardware alarms: transmit power, feeder or antenna faults.",
        "If the area is far from the site, study a new site or a small cell.",
    ],
    "interference": [
        "Look for overshooting neighbour cells and increase their downtilt.",
        "Check the PCI plan (LTE: PCI mod 3 clashes) and the frequency plan.",
        "Review neighbour lists and handover margins to reduce cell overlap.",
    ],
    "capacity": [
        "Balance load toward neighbour cells or other carriers.",
        "Plan an extra carrier or more bandwidth for the cell.",
        "Check the transport (backhaul) link if radio quality is good but throughput stays low.",
    ],
    "ok": [],
}


@dataclass(frozen=True)
class Config:
    thresholds: dict
    critical_share: float
    watch_share: float


def load_config(path=DEFAULT_CONFIG):
    with open(path, "rb") as f:
        raw = tomllib.load(f)
    thresholds = {k: float(raw["thresholds"][k]) for k in KPIS}
    rules = raw["rules"]
    cfg = Config(thresholds, float(rules["critical_share"]), float(rules["watch_share"]))
    if not 0 < cfg.watch_share <= cfg.critical_share < 1:
        raise ValueError("need 0 < watch_share <= critical_share < 1")
    return cfg


def filter_data(df, technologies=None, cells=None, start=None, end=None):
    """Keep rows that match every filter given. `end` is inclusive (whole day)."""
    mask = pd.Series(True, index=df.index)
    if technologies:
        mask &= df["technology"].isin(technologies)
    if cells:
        mask &= df["cell_id"].isin(cells)
    if start is not None:
        mask &= df["timestamp"] >= pd.Timestamp(start)
    if end is not None:
        mask &= df["timestamp"] < pd.Timestamp(end) + pd.Timedelta(days=1)
    return df[mask]


def poor_share(df, cfg):
    """Share of samples below the threshold, per cell and KPI."""
    flags = pd.DataFrame({k: df[k] < cfg.thresholds[k] for k in KPIS})
    flags["cell_id"] = df["cell_id"].values
    return flags.groupby("cell_id")[KPIS].mean()


def diagnose_cell(shares, cfg):
    """Return (status, diagnosis, score) for one row of poor_share()."""
    def bad(k, limit):
        return shares[k] > limit

    for limit, status in ((cfg.critical_share, "critical"), (cfg.watch_share, "watch")):
        if bad("rsrp_dbm", limit):
            return status, "coverage", float(shares["rsrp_dbm"])
        if bad("sinr_db", limit) or bad("rsrq_db", limit):
            return status, "interference", float(max(shares["sinr_db"], shares["rsrq_db"]))
        if bad("dl_throughput_mbps", limit):
            return status, "capacity", float(shares["dl_throughput_mbps"])
    return "ok", "ok", float(shares.max())


def cell_summary(df, cfg):
    """One row per cell: medians, 10th percentiles, poor shares, status, diagnosis, actions."""
    if df.empty:
        return pd.DataFrame()
    g = df.groupby("cell_id")
    med = g[KPIS].median().add_suffix("_median")
    p10 = g[KPIS].quantile(0.10).add_suffix("_p10")
    shares = poor_share(df, cfg)
    rows = []
    for cell_id, row in shares.iterrows():
        status, diag, score = diagnose_cell(row, cfg)
        rows.append({"cell_id": cell_id, "status": status, "diagnosis": diag, "score": round(score, 3),
                     "actions": " ".join(ACTIONS[diag])})
    info = g[["site", "technology"]].first()
    out = (info.join(med).join(p10).join(shares.add_suffix("_poor_share"))
           .join(pd.DataFrame(rows).set_index("cell_id")))
    order = {"critical": 0, "watch": 1, "ok": 2}
    out = out.reset_index()
    out["_o"] = out["status"].map(order)
    return out.sort_values(["_o", "score"], ascending=[True, False]).drop(columns="_o").reset_index(drop=True)


def daily(df, kpi):
    """Daily mean of one KPI per cell (for trend charts)."""
    d = df.assign(day=df["timestamp"].dt.floor("D"))
    return d.groupby(["day", "cell_id"])[kpi].mean().reset_index()
