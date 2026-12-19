"""Run the Streamlit app headless with Streamlit's test runner."""
from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def run(**widgets):
    at = AppTest.from_file(APP, default_timeout=60)
    at.run()
    return at


def test_app_runs_and_flags_seven_cells():
    at = run()
    assert not at.exception
    metrics = {m.label: m.value for m in at.metric}
    assert metrics["Cells"] == "15"
    assert metrics["Critical cells"] == "7"
    assert "synthetic sample" in at.caption[0].value


def test_technology_filter():
    at = run()
    at.sidebar.multiselect[0].set_value(["NR"]).run()
    assert not at.exception
    metrics = {m.label: m.value for m in at.metric}
    assert metrics["Cells"] == "6"
    assert metrics["Critical cells"] == "3"


def test_cell_filter_with_healthy_cell():
    at = run()
    at.sidebar.multiselect[1].set_value(["S01-1"]).run()
    assert not at.exception
    assert {m.label: m.value for m in at.metric}["Critical cells"] == "0"
    assert any("No cell breaks the rules" in s.value for s in at.success)


def test_every_kpi_can_be_charted():
    at = run()
    for k in ["rsrp_dbm", "rsrq_db", "sinr_db", "dl_throughput_mbps"]:
        at.sidebar.selectbox[0].set_value(k).run()
        assert not at.exception, k
