"""Filters, per-cell summary and detection rules."""
import pandas as pd
import pytest

from kpidash import data, kpi

EXPECTED = {"healthy": "ok", "coverage": "coverage", "late_coverage": "coverage",
            "interference": "interference", "capacity": "capacity"}


def test_config_values(cfg):
    assert cfg.thresholds == {"rsrp_dbm": -110.0, "rsrq_db": -15.0, "sinr_db": 0.0, "dl_throughput_mbps": 5.0}
    assert cfg.critical_share == 0.20 and cfg.watch_share == 0.10


def test_bad_config_is_rejected(tmp_path):
    p = tmp_path / "t.toml"
    p.write_text("[thresholds]\nrsrp_dbm=-110\nrsrq_db=-15\nsinr_db=0\ndl_throughput_mbps=5\n"
                 "[rules]\ncritical_share=0.1\nwatch_share=0.3\n")
    with pytest.raises(ValueError):
        kpi.load_config(p)


def test_filters(sample):
    df, _ = sample
    assert set(kpi.filter_data(df, technologies=["NR"])["technology"]) == {"NR"}
    assert set(kpi.filter_data(df, cells=["S01-1", "S02-2"])["cell_id"]) == {"S01-1", "S02-2"}
    one_day = kpi.filter_data(df, start="2026-01-06", end="2026-01-06")
    assert len(one_day) == 15 * 24
    assert one_day["timestamp"].dt.date.astype(str).unique().tolist() == ["2026-01-06"]
    assert kpi.filter_data(df, technologies=[], cells=[]).shape == df.shape   # empty filter = all


def test_sample_diagnosis_matches_hidden_scenarios(sample, cfg):
    df, truth = sample
    s = kpi.cell_summary(df, cfg).set_index("cell_id")
    for cell, scenario in truth.items():
        assert s.loc[cell, "diagnosis"] == EXPECTED[scenario], cell
        assert (s.loc[cell, "status"] == "critical") == (scenario != "healthy"), cell


def test_period_filter_reveals_late_fault(sample, cfg):
    df, truth = sample
    cell = next(c for c, s in truth.items() if s == "late_coverage")
    before = kpi.cell_summary(kpi.filter_data(df, cells=[cell], end="2026-01-11"), cfg)
    after = kpi.cell_summary(kpi.filter_data(df, cells=[cell], start="2026-01-12"), cfg)
    assert before.loc[0, "status"] == "ok"
    assert after.loc[0, "status"] == "critical" and after.loc[0, "diagnosis"] == "coverage"


def test_summary_columns_and_order(sample, cfg):
    s = kpi.cell_summary(sample[0], cfg)
    for k in data.KPIS:
        assert {f"{k}_median", f"{k}_p10", f"{k}_poor_share"} <= set(s.columns)
    rank = s["status"].map({"critical": 0, "watch": 1, "ok": 2})
    assert rank.is_monotonic_increasing
    assert (s.loc[s["status"] != "ok", "actions"].str.len() > 0).all()
    assert (s.loc[s["status"] == "ok", "actions"] == "").all()


@pytest.mark.parametrize("shares, expected", [
    ({"rsrp_dbm": 0.5, "rsrq_db": 0.0, "sinr_db": 0.6, "dl_throughput_mbps": 0.9}, ("critical", "coverage")),
    ({"rsrp_dbm": 0.0, "rsrq_db": 0.3, "sinr_db": 0.0, "dl_throughput_mbps": 0.9}, ("critical", "interference")),
    ({"rsrp_dbm": 0.0, "rsrq_db": 0.0, "sinr_db": 0.0, "dl_throughput_mbps": 0.25}, ("critical", "capacity")),
    ({"rsrp_dbm": 0.15, "rsrq_db": 0.0, "sinr_db": 0.0, "dl_throughput_mbps": 0.0}, ("watch", "coverage")),
    ({"rsrp_dbm": 0.10, "rsrq_db": 0.10, "sinr_db": 0.10, "dl_throughput_mbps": 0.10}, ("ok", "ok")),
])
def test_rule_order(cfg, shares, expected):
    assert kpi.diagnose_cell(pd.Series(shares), cfg)[:2] == expected


def test_empty_selection(cfg, sample):
    assert kpi.cell_summary(sample[0].iloc[0:0], cfg).empty


def test_daily_means(sample):
    d = kpi.daily(sample[0], "sinr_db")
    assert len(d) == 15 * 14
