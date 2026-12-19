"""Synthetic generator and CSV validation."""
import pandas as pd
import pytest

from kpidash import data


def test_shape_and_columns(sample):
    df, truth = sample
    assert list(df.columns) == data.COLUMNS
    assert len(df) == 15 * 14 * 24
    assert set(truth) == set(df["cell_id"])
    assert set(df["technology"]) == {"LTE", "NR"}


def test_values_stay_in_reporting_ranges(sample):
    df, _ = sample
    for k, (lo, hi) in data.RANGES.items():
        assert df[k].between(lo, hi).all(), k
    assert (df["dl_throughput_mbps"] >= 0).all()


def test_same_seed_same_data():
    a, _ = data.generate(days=2, seed=5)
    b, _ = data.generate(days=2, seed=5)
    c, _ = data.generate(days=2, seed=6)
    pd.testing.assert_frame_equal(a, b)
    assert not a.equals(c)


def test_committed_sample_matches_generator(sample):
    committed = data.validate(pd.read_csv(data_path("sample_kpis.csv")))
    df, _ = sample
    pd.testing.assert_frame_equal(committed.reset_index(drop=True), df, check_dtype=False)


def test_scenarios_shape_the_kpis(sample):
    df, truth = sample
    med = df.groupby("cell_id")[data.KPIS].median()
    healthy = [c for c, s in truth.items() if s == "healthy"]
    for cell, s in truth.items():
        if s == "coverage":
            assert med.loc[cell, "rsrp_dbm"] < med.loc[healthy, "rsrp_dbm"].min()
        if s == "interference":
            assert med.loc[cell, "rsrp_dbm"] > -100
            assert med.loc[cell, "sinr_db"] < med.loc[healthy, "sinr_db"].min()


def test_late_fault_starts_halfway(sample):
    df, truth = sample
    cell = next(c for c, s in truth.items() if s == "late_coverage")
    d = df[df["cell_id"] == cell].reset_index(drop=True)
    half = len(d) // 2
    assert d["rsrp_dbm"][half:].mean() < d["rsrp_dbm"][:half].mean() - 20


def test_validate_rejects_missing_columns():
    with pytest.raises(ValueError, match="sinr_db"):
        data.validate(pd.DataFrame({c: [] for c in data.COLUMNS if c != "sinr_db"}))


def test_validate_drops_bad_numbers():
    df, _ = data.generate(days=1, seed=1)
    df = df.astype({"rsrp_dbm": object})
    df.loc[0, "rsrp_dbm"] = "n/a"
    assert len(data.validate(df)) == len(df) - 1


def data_path(name):
    from pathlib import Path
    return Path(__file__).resolve().parent.parent / "data" / name
