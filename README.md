# Solar PV + Battery Optimization for Kotzebue, Alaska (ME 401, Track A)

Authors: Ryan Aman and Matt Conti. Boise State University, ME 401.

## What this project does
A Python model of a remote Arctic community's electric system (diesel plant plus optional solar PV and battery storage).
It simulates 8,760 hours, compares four scenarios (S0 diesel only, S1 diesel + PV, S2 diesel + PV + battery,
S3 high-renewable with diesel capped at 75% of peak), searches PV and battery sizes, rejects designs with more than
1% unmet load (LPSP), and keeps the lowest levelized cost of energy (LCOE). It also reports fuel, CO2, renewable fraction,
payback, and a diesel-price / battery-cost sensitivity.

## IMPORTANT: data status
The default input, `data/kotzebue_synthetic_proxy_8760.csv`, is **synthetic** (artificial Arctic weather and a load shape scaled to
~19.3 GWh/year). Results are a demonstration of the workflow, not site-validated numbers.
To use real weather, see "Using real data" below.

## Quick start
```
pip install -r requirements.txt
python src/make_synthetic_data.py      # creates the synthetic input CSV
python src/energy_model.py             # ~1 minute; writes results/ and figures/
python docs/build_report.py            # rebuilds the Word report (and a PDF if LibreOffice is installed) from results/
```
Faster run without the sensitivity study: `python src/energy_model.py --skip-sensitivity`.

## Repository layout
| Path | Contents |
|---|---|
| `src/energy_model.py` | The model (equation numbers match the WS2 systems map, Eq. 1-19) |
| `src/make_synthetic_data.py` | Generates the synthetic proxy input |
| `src/prepare_data.py` | Converts a real NASA POWER hourly download into the model's input format |
| `data/aedg/` | Real Alaska Energy Data Gateway capacity dataset (2021), unmodified; used for context (existing Kotzebue capacity), not as a model input |
| `data/` | Input CSVs (columns: `hour, load_kW, G_Wm2, T_amb_C`, 8,760 rows) |
| `results/` | `scenario_comparison.csv`, `sensitivity_results.csv`, `all_cases_base_run.csv`, `final_results.json`, `run_output.txt` |
| `figures/` | All plots used in the report |
| `docs/` | Final report (Word + PDF) and its builder, AI documentation, context file, WS2 systems map |

## Using real data
1. Download one non-leap year of hourly data for Kotzebue (lat 66.898, lon -162.597) from the NASA POWER Data Access Viewer
   (parameters `ALLSKY_SFC_SW_DWN` and `T2M`, hourly, CSV).
2. `python src/prepare_data.py --nasa POWER_file.csv [--load hourly_load.csv]`
3. `python src/energy_model.py --input data/kotzebue_real_weather_8760.csv`
4. `python docs/build_report.py`

Without a real load file, the synthetic load shape is reused (clearly labeled in the script output).

## Main results (synthetic proxy data)
See `results/run_output.txt` and the report. In short: S1 (about 6.7 MW PV, no battery) is the lowest-cost feasible design;
a battery does not lower cost; S3 cannot meet LPSP <= 1%.

## AI use
AI assistance (Claude) was used for planning, code scaffolding and report drafting. See `docs/AI_DOCUMENTATION.md`.
All equations, assumptions and results must be explainable and reproducible by the authors.

## License
Add the license your course requires (the example repository uses MIT).
