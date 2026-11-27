"""
Generate the SYNTHETIC proxy input for the Kotzebue, AK model (66.9 N).
Output: data/kotzebue_synthetic_proxy_8760.csv with columns hour, load_kW, G_Wm2, T_amb_C.
Everything here is artificial: it has realistic Arctic solar geometry (polar night in winter,
midnight sun in summer) and a cold climate, but it is NOT measured data. Annual load is scaled
to ~19.3 GWh (Kotzebue Electric Association annual sales, used only as a scaling reference).
Replace with real data using src/prepare_data.py.
"""
from pathlib import Path
import numpy as np, pandas as pd

LAT = np.radians(66.9)
ANNUAL_LOAD_KWH = 19.3e6

def build(seed=401):
    rng = np.random.default_rng(seed)
    h = np.arange(8760); day = h // 24; hod = h % 24
    dec = np.radians(23.45 * np.sin(2 * np.pi * (284 + day + 1) / 365))
    w = np.radians(15 * (hod + 0.5 - 12))                      # hours from solar noon
    cosz = np.sin(LAT) * np.sin(dec) + np.cos(LAT) * np.cos(dec) * np.cos(w)
    g_clear = 1100 * np.clip(cosz, 0, None)            # clear-sky GHI (W/m2)
    kt_day = np.clip(rng.beta(5, 3, 365), 0.1, 0.95)       # cloudy Arctic days
    kt = kt_day[day] * np.clip(rng.normal(1, 0.10, 8760), 0.5, 1.2)
    G = g_clear * np.clip(kt, 0, 1)
    seasonal = -6 + 17 * np.sin(2 * np.pi * (day - 110) / 365)
    diurnal = (1 + 2 * np.clip(np.sin(2 * np.pi * (day - 80) / 365), 0, None)) * np.sin(2 * np.pi * (hod - 9) / 24)
    T = seasonal + diurnal + rng.normal(0, 1.5, 8760)
    shape = 0.80 + 0.30 * np.exp(-((hod - 19) / 3.0) ** 2) + 0.12 * np.exp(-((hod - 8) / 2.5) ** 2)
    load = shape * (1 + 0.15 * np.cos(2 * np.pi * (day - 20) / 365)) * rng.normal(1, 0.04, 8760)
    load = load / load.sum() * ANNUAL_LOAD_KWH
    return pd.DataFrame({"hour": h + 1, "load_kW": load.round(2), "G_Wm2": G.round(1), "T_amb_C": T.round(2)})

if __name__ == "__main__":
    out = Path(__file__).resolve().parents[1] / "data" / "kotzebue_synthetic_proxy_8760.csv"
    out.parent.mkdir(exist_ok=True)
    d = build(); d.to_csv(out, index=False)
    print(f"Wrote {out}  rows={len(d)}  annual load={d.load_kW.sum()/1e6:.2f} GWh  "
          f"peak={d.load_kW.max():.0f} kW  annual GHI={d.G_Wm2.sum()/1000:.0f} kWh/m2  mean T={d.T_amb_C.mean():.1f} C")
