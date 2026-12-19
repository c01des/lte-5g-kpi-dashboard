# Review notes

This file lists where each part of the repository comes from, what is synthetic, and what was checked.

## 1. Sources

| Source | Used for |
|---|---|
| Your CVs (French and English versions), project entry "Dashboard d'Analyse KPI 4G/5G" / "4G/5G KPI Analysis Dashboard" | Scope: Python, Streamlit, Plotly; KPIs RSRP, RSRQ, SINR, throughput; filters by cell and period; automatic detection of critical cells; recommended optimisation actions |
| Your answer to Q2 | No original files exist for this project |

No code, data, screenshot or report from the original project was available. Nothing in this repository is copied from one.

## 2. What is rebuilt and what is synthetic

| Item | Status |
|---|---|
| `app.py`, `src/kpidash/`, `scripts/`, `tests/` | New implementation of the features the CV lists |
| `data/sample_kpis.csv`, `data/sample_truth.csv` | Synthetic, produced by `scripts/make_sample.py` (seed 2026) |
| `results/rule_check.*` | Output of `scripts/evaluate_rules.py` on synthetic data |
| `docs/images/dashboard_*.png` | Screenshots of `streamlit run app.py` on the sample, taken with headless Chrome at 1400 px width |

No team member is named: you did not list a teammate for this project.

## 3. Choices made without a source

| # | Choice | Why |
|---|---|---|
| C1 | Thresholds RSRP −110 dBm, RSRQ −15 dB, SINR 0 dB, throughput 5 Mbit/s | Round values that separate poor from usable radio conditions; they are in a config file and labelled as project choices |
| C2 | Critical above 20 % poor samples, watch above 10 % | Project choice, in the config file |
| C3 | Rule order coverage, interference, capacity | Weak signal also lowers SINR and throughput, so it is checked first |
| C4 | Suggested actions | Generic first checks for each problem type; described as suggestions, not results |
| C5 | Network of 5 sites × 3 sectors, sites 1 to 3 LTE, 4 and 5 NR, 14 days hourly | Small enough to read, large enough to show filters |
| C6 | Generator values (levels, noise, daily traffic shape, 20 / 100 MHz, spectral efficiency cap 5.5 bit/s/Hz) | Simulation choices to make the scenarios visible; not taken from any network |
| C7 | Clipping to RSRP −140 to −44 dBm, RSRQ −19.5 to −3 dB, SINR −23 to 40 dB | Usual reporting ranges, so values look like tool exports |

## 4. What the results mean

The rule check reaches 100 % on every fault scenario because the generator separates the scenarios clearly. It shows that the code finds what the generator puts in. It is not evidence of accuracy on real data, and the README says so next to each number.

## 5. Tests

| Check | Result |
|---|---|
| `python -m pytest` (Python 3.14, Windows 10, packages from `requirements.txt`) | 25 passed ([output](results/test_output.txt)) |
| App started with `streamlit run app.py`, opened in Chrome | Page loads, tiles show 15 cells and 7 critical, charts render |
| Fresh clone and fresh virtual environment | 25 passed; `make_sample.py` and `evaluate_rules.py` output identical to the committed files |
| Mermaid diagrams | 3 diagrams render with mermaid-cli 11 |

Not tested: real network data; Linux and macOS; other browsers. The clone URL works only after the repository is published.

## 6. Open questions

None.
