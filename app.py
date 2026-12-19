"""4G/5G radio KPI dashboard.

    streamlit run app.py

Uses the synthetic sample in data/sample_kpis.csv, or a CSV you upload with
the same columns.
"""
import sys
from pathlib import Path

import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from kpidash import data, kpi  # noqa: E402

SAMPLE = ROOT / "data" / "sample_kpis.csv"
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17"]  # fixed order
MAX_LINES = len(SERIES)
STATUS_TEXT = {"critical": "Critical", "watch": "Watch", "ok": "OK"}

st.set_page_config(page_title="4G/5G KPI dashboard", layout="wide")


@st.cache_data
def load_sample():
    import pandas as pd
    return data.validate(pd.read_csv(SAMPLE))


def load_upload(file):
    import pandas as pd
    return data.validate(pd.read_csv(file))


cfg = kpi.load_config()

# ---- sidebar: data source and filters ---------------------------------------
st.sidebar.header("Data")
upload = st.sidebar.file_uploader("CSV with the same columns as the sample", type="csv")
try:
    df = load_upload(upload) if upload is not None else load_sample()
    source = upload.name if upload is not None else "synthetic sample (generated, not real network data)"
except ValueError as exc:
    st.error(f"Cannot read the file: {exc}")
    st.stop()

st.sidebar.header("Filters")
techs = st.sidebar.multiselect("Technology", sorted(df["technology"].unique()),
                               default=sorted(df["technology"].unique()))
cell_options = sorted(df[df["technology"].isin(techs)]["cell_id"].unique())
cells = st.sidebar.multiselect("Cells (empty = all)", cell_options)
first, last = df["timestamp"].min().date(), df["timestamp"].max().date()
period = st.sidebar.date_input("Period", value=(first, last), min_value=first, max_value=last)
start, end = (period if isinstance(period, tuple) and len(period) == 2 else (first, last))
kpi_name = st.sidebar.selectbox("KPI for the charts", data.KPIS, format_func=kpi.LABELS.get)

view = kpi.filter_data(df, techs, cells or None, start, end)

# ---- header and KPI tiles ---------------------------------------------------
st.title("4G/5G radio KPI dashboard")
st.caption(f"Data: {source}. Rules: config/thresholds.toml.")
if view.empty:
    st.warning("No data for these filters.")
    st.stop()

summary = kpi.cell_summary(view, cfg)
n_crit = int((summary["status"] == "critical").sum())
n_watch = int((summary["status"] == "watch").sum())
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Cells", len(summary))
c2.metric("Critical cells", n_crit)
c3.metric("Cells on watch", n_watch)
c4.metric("Median RSRP", f"{view['rsrp_dbm'].median():.1f} dBm")
c5.metric("Median SINR", f"{view['sinr_db'].median():.1f} dB")

# ---- critical cells and actions --------------------------------------------
st.subheader("Cells that need attention")
flagged = summary[summary["status"] != "ok"]
if flagged.empty:
    st.success("No cell breaks the rules for this selection.")
else:
    table = flagged[["cell_id", "technology", "status", "diagnosis", "score",
                     "rsrp_dbm_median", "sinr_db_median", "dl_throughput_mbps_median", "actions"]].copy()
    table["status"] = table["status"].map(STATUS_TEXT)
    table["score"] = (table["score"] * 100).round(0).astype(int).astype(str) + " % poor samples"
    table[["rsrp_dbm_median", "sinr_db_median", "dl_throughput_mbps_median"]] = table[
        ["rsrp_dbm_median", "sinr_db_median", "dl_throughput_mbps_median"]].round(1)
    st.dataframe(table.rename(columns={
        "cell_id": "Cell", "technology": "Tech", "status": "Status", "diagnosis": "Likely cause",
        "score": "Worst KPI", "rsrp_dbm_median": "RSRP median", "sinr_db_median": "SINR median",
        "dl_throughput_mbps_median": "Throughput median", "actions": "Suggested actions"}),
        hide_index=True, width="stretch")

# ---- trend chart -----------------------------------------------------------
st.subheader(f"Daily mean: {kpi.LABELS[kpi_name]}")
default_lines = (flagged["cell_id"].tolist() + summary[summary["status"] == "ok"]["cell_id"].tolist())[:4]
lines = st.multiselect(f"Cells to plot (up to {MAX_LINES})", summary["cell_id"].tolist(),
                       default=default_lines, max_selections=MAX_LINES)
trend = kpi.daily(view, kpi_name)
fig = go.Figure()
for color, cell in zip(SERIES, lines):
    d = trend[trend["cell_id"] == cell]
    fig.add_trace(go.Scatter(x=d["day"], y=d[kpi_name], mode="lines+markers", name=cell,
                             line=dict(color=color, width=2), marker=dict(size=8),
                             hovertemplate=f"{cell}<br>%{{x|%d %b}}<br>%{{y:.1f}}<extra></extra>"))
fig.add_hline(y=cfg.thresholds[kpi_name], line=dict(color="#191919", width=1, dash="dash"),
              annotation_text="poor below", annotation_position="bottom right")
fig.update_layout(height=380, margin=dict(l=10, r=10, t=10, b=10), hovermode="closest",
                  plot_bgcolor="white", yaxis_title=kpi.LABELS[kpi_name],
                  legend=dict(orientation="h", y=1.08, x=0))
fig.update_xaxes(showgrid=False, linecolor="#666666")
fig.update_yaxes(gridcolor="#e6e6e6", zeroline=False, linecolor="#666666")
st.plotly_chart(fig, width="stretch")

# ---- distribution per cell -------------------------------------------------
st.subheader(f"Distribution per cell: {kpi.LABELS[kpi_name]}")
order = summary["cell_id"].tolist()
box = go.Figure()
for cell in order:
    is_flagged = cell in set(flagged["cell_id"])
    box.add_trace(go.Box(y=view.loc[view["cell_id"] == cell, kpi_name], name=cell, boxpoints=False,
                         marker_color="#f47230" if is_flagged else "#257de0", line=dict(width=1.5)))
box.add_hline(y=cfg.thresholds[kpi_name], line=dict(color="#191919", width=1, dash="dash"))
box.update_layout(height=360, showlegend=False, margin=dict(l=10, r=10, t=10, b=10), plot_bgcolor="white",
                  yaxis_title=kpi.LABELS[kpi_name])
box.update_yaxes(gridcolor="#e6e6e6", zeroline=False)
st.plotly_chart(box, width="stretch")
st.caption("Orange: cells flagged critical or on watch. Blue: cells within the rules.")

# ---- full table and export -------------------------------------------------
with st.expander("All cells: medians, 10th percentiles and share of poor samples"):
    st.dataframe(summary.drop(columns=["actions"]).round(2), hide_index=True, width="stretch")
st.download_button("Download filtered data (CSV)", view.to_csv(index=False).encode(), "kpis_filtered.csv",
                   "text/csv")
