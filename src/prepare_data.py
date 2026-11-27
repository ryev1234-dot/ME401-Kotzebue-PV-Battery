"""
Convert a real NASA POWER hourly download into the model's input CSV.

How to get the weather file (free, no account):
  1. Go to the NASA POWER Data Access Viewer (https://power.larc.nasa.gov/data-access-viewer/).
  2. Community: Renewable Energy. Location: lat 66.898, lon -162.597 (Kotzebue, AK).
  3. Temporal: Hourly. Pick ONE full non-leap year (for example 2023-01-01 to 2023-12-31).
  4. Parameters: "All Sky Surface Shortwave Downward Irradiance" (ALLSKY_SFC_SW_DWN) and
     "Temperature at 2 Meters" (T2M). Time standard: LST. Format: CSV. Download.

Usage:
  python src/prepare_data.py --nasa path/to/POWER_file.csv
  python src/prepare_data.py --nasa POWER.csv --load my_hourly_load.csv     # load csv: columns hour, load_kW
Then:
  python src/energy_model.py --input data/kotzebue_real_weather_8760.csv

If no real load file is given, the synthetic load shape is reused, scaled to the annual energy below.
"""
import argparse
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[1]

def read_power_csv(path):
    lines = Path(path).read_text().splitlines()
    start = next((i + 1 for i, l in enumerate(lines) if "-END HEADER-" in l), 0)
    d = pd.read_csv(path, skiprows=start)
    need = {"YEAR", "MO", "DY", "HR", "ALLSKY_SFC_SW_DWN", "T2M"}
    if not need <= set(d.columns):
        raise ValueError(f"NASA POWER CSV must contain {sorted(need)}; found {list(d.columns)}")
    d = d.replace(-999, np.nan)
    d = d[~((d.MO == 2) & (d.DY == 29))].reset_index(drop=True)          # drop Feb 29 if present
    if len(d) != 8760:
        raise ValueError(f"Expected one full year (8,760 hourly rows after dropping Feb 29); got {len(d)}.")
    for c in ("ALLSKY_SFC_SW_DWN", "T2M"):
        d[c] = d[c].interpolate(limit=6, limit_direction="both")           # fill short gaps only
    if d[["ALLSKY_SFC_SW_DWN", "T2M"]].isna().any().any():
        raise ValueError("Long gaps of missing data remain; choose another year.")
    return d

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nasa", required=True, help="NASA POWER hourly CSV (one year)")
    ap.add_argument("--load", help="optional CSV with columns hour, load_kW (8,760 rows)")
    ap.add_argument("--annual-gwh", type=float, default=19.3, help="annual energy for the synthetic load shape")
    ap.add_argument("--out", default=str(ROOT / "data" / "kotzebue_real_weather_8760.csv"))
    a = ap.parse_args()
    w = read_power_csv(a.nasa)
    if a.load:
        L = pd.read_csv(a.load)
        if len(L) != 8760 or "load_kW" not in L.columns: raise ValueError("Load CSV needs 8,760 rows with a load_kW column.")
        load = L["load_kW"].to_numpy(float); src = "supplied load file"
    else:
        syn = pd.read_csv(ROOT / "data" / "kotzebue_synthetic_proxy_8760.csv")
        load = syn.load_kW.to_numpy(float) / syn.load_kW.sum() * a.annual_gwh * 1e6; src = "SYNTHETIC load shape (not measured)"
    out = pd.DataFrame({"hour": np.arange(1, 8761), "load_kW": load.round(2),
                        "G_Wm2": w.ALLSKY_SFC_SW_DWN.clip(lower=0).round(1), "T_amb_C": w.T2M.round(2)})
    Path(a.out).parent.mkdir(exist_ok=True); out.to_csv(a.out, index=False)
    print(f"Wrote {a.out}: weather = NASA POWER, load = {src}; annual GHI {out.G_Wm2.sum()/1000:.0f} kWh/m2, mean T {out.T_amb_C.mean():.1f} C")

if __name__ == "__main__":
    main()
