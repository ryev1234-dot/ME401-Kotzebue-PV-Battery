"""
ME 401 Track A — Kotzebue PV + Battery + Diesel Optimization
All equations and block comments map to WS2 Eq. (1)-(19).
Run from repository root: python src/energy_model.py
Default input is explicitly SYNTHETIC (data/kotzebue_synthetic_proxy_8760.csv). Replace it with an
8760-row CSV that has the columns hour, load_kW, G_Wm2, T_amb_C (see src/prepare_data.py).
"""
from pathlib import Path
import argparse, json, math
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
FIG = ROOT / "figures"
OUT = ROOT / "results"
# Sizing grids, as multiples of peak load (kW) or of peak load in kWh. One place so the model,
# the heat map and the report always use the same candidates.
GRID = {"S1_pv": (0.5, 1, 1.5, 2, 3, 4),
        "S2_pv": (0.5, 1, 1.5, 2, 3, 4), "S2_e": (0.25, 0.5, 1, 2, 4, 6, 8), "S2_p": (0.1, 0.25, 0.5, 1.0),
        "S3_pv": (2, 3, 4, 5), "S3_e": (4, 6, 8, 12), "S3_p": (0.5, 1.0)}
P = {
    "dt": 1.0, "NOCT": 45.0, "gamma": -0.004, "L_sys": 0.14,
    "eta_inv": 0.96, "eta_RT": 0.90, "SOC_min": 0.10, "SOC_max": 0.90,
    "a": 0.246, "b": 0.081, "L_per_gal": 3.785, "EF": 10.2,
    "discount": 0.07, "life": 25, "diesel_price": 3.27,
    "pv_capex_per_kw": 1592.0, "battery_capex_per_kwh": 388.0,
    "battery_power_capex_per_kw": 775.0,
    "pv_om_per_kw_yr": 17.0, "battery_om_fraction": 0.04,
}

def load_inputs(path):
    """Load user-supplied CSV; reject incomplete or non-hourly input."""
    d = pd.read_csv(path)
    required = ["hour", "load_kW", "G_Wm2", "T_amb_C"]
    missing = [c for c in required if c not in d.columns]
    if missing:
        raise ValueError(f"CSV missing required columns: {missing}")
    d = d[required].copy()
    if len(d) != 8760:
        raise ValueError(f"Expected 8,760 hourly rows; received {len(d)}.")
    if d.isna().any().any():
        raise ValueError("Input contains missing values; clean them before modeling.")
    if (d["load_kW"] < 0).any() or (d["G_Wm2"] < 0).any():
        raise ValueError("Load and irradiance must be nonnegative.")
    return d

# Block 1, Eq. (1)-(2): cell temperature and PV output per installed kW.
def pv_unit_power(G, Tamb):
    Tcell = Tamb + ((P["NOCT"] - 20.0) / 800.0) * G
    temp_factor = 1.0 + P["gamma"] * (Tcell - 25.0)
    return (G / 1000.0) * temp_factor * (1.0-P["L_sys"]) * P["eta_inv"]

# Blocks 3-4, Eq. (4)-(10): hourly battery and diesel dispatch.
def simulate(load, pv_unit, pv_kw, e_bat, p_bat, dg_kw):
    n = len(load); dt = P["dt"]; eta = math.sqrt(P["eta_RT"])
    soc = 0.50
    keys = ("pv","ch","dis","dg","unmet","curt","fuel_L","soc","load")
    out = {k: np.zeros(n) for k in keys}
    for j in range(n):
        # Block 1-2, Eq. (2)-(3): PV generation and net load.
        pv = max(0.0, pv_kw * pv_unit[j])
        net = load[j] - pv
        ch = dis = 0.0
        # Block 3, Eq. (4)-(6): charge only on surplus; discharge only on shortfall.
        if e_bat > 0 and p_bat > 0:
            if net < 0:
                room = (P["SOC_max"]-soc)*e_bat/(eta*dt)
                ch = min(-net, p_bat, max(0.0, room))
            else:
                avail = (soc-P["SOC_min"])*e_bat*eta/dt
                dis = min(net, p_bat, max(0.0, avail))
            soc += (eta*ch - dis/eta)*dt/e_bat
            soc = min(P["SOC_max"], max(P["SOC_min"], soc))
        # Block 4, Eq. (7)-(10): diesel fills remaining load up to rated capacity.
        dg = min(dg_kw, max(0.0, net-dis))
        unmet = max(0.0, net-dis-dg)
        curt = max(0.0, -net-ch)
        fuel = (P["a"]*dg + P["b"]*dg_kw) if dg > 1e-9 else 0.0
        for k,v in (("pv",pv),("ch",ch),("dis",dis),("dg",dg),
                    ("unmet",unmet),("curt",curt),("fuel_L",fuel),
                    ("soc",soc),("load",load[j])):
            out[k][j] = v
    return out

def economics(result, pv_kw, e_bat, p_bat, diesel_price=None, batt_cost=None):
    """Blocks 5-7, Eq. (11)-(18): reliability, emissions and annualized economics."""
    load_e = np.sum(result["load"])*P["dt"]
    unmet_e = np.sum(result["unmet"])*P["dt"]
    dg_e = np.sum(result["dg"])*P["dt"]
    fuel_gal = np.sum(result["fuel_L"])*P["dt"]/P["L_per_gal"]
    lpsp = unmet_e/load_e if load_e else 0.0
    rf = 1.0 - dg_e/load_e if load_e else 0.0
    co2_kg = fuel_gal*P["EF"]
    # Existing diesel equipment is retained; diesel generator CapEx is excluded.
    bcost = P["battery_capex_per_kwh"] if batt_cost is None else batt_cost
    battery_capex = e_bat*bcost + p_bat*P["battery_power_capex_per_kw"]
    p_capex = pv_kw*P["pv_capex_per_kw"] + battery_capex
    annual_om = pv_kw*P["pv_om_per_kw_yr"] + battery_capex*P["battery_om_fraction"]
    fuel_cost = fuel_gal*(P["diesel_price"] if diesel_price is None else diesel_price)
    i=P["discount"]; n=P["life"]
    crf = i*(1+i)**n/((1+i)**n-1)
    annual_cost = crf*p_capex + annual_om + fuel_cost
    served = load_e-unmet_e
    lcoe = annual_cost/served if served>0 else float("inf")
    return {"PV_kW":pv_kw,"Battery_kWh":e_bat,"Battery_kW":0 if e_bat==0 else None,
            "LPSP":lpsp,"RF":rf,"Fuel_gal_yr":fuel_gal,"CO2_tonnes_yr":co2_kg/1000,
            "CapEx_$":p_capex,"Annual_OM_$":annual_om,"Fuel_cost_$":fuel_cost,
            "Annual_cost_$":annual_cost,"LCOE_$_kWh":lcoe,
            "Unmet_kWh":unmet_e,"Curtail_kWh":np.sum(result["curt"])*P["dt"],
            "Diesel_kWh":dg_e}

ALL_CASES=[]   # every simulated case (feasible or not); main() saves the base-run copy
def make_case(label, pv_kw, e_kwh, p_kw, dg_kw, load, pv_unit, fuel_price, battery_cost):
    r=simulate(load,pv_unit,pv_kw,e_kwh,p_kw,dg_kw)
    m=economics(r,pv_kw,e_kwh,p_kw,fuel_price,battery_cost)
    m.update({"Scenario":label,"Diesel_kW":dg_kw,"Battery_kW":p_kw})
    ALL_CASES.append(dict(m))
    return m,r

# Block 8, Eq. (19): scenario-specific sizing sweep; reject LPSP > 1%.
def run_model(d, fuel_price=None, battery_cost=None):
    load=d.load_kW.to_numpy(float); unit=pv_unit_power(d.G_Wm2.to_numpy(float),d.T_amb_C.to_numpy(float))
    peak=float(load.max()); diesel0=peak
    # Grid is deliberately transparent and adjustable; sizes are engineering design variables.
    K=lambda mults:[int(round(peak*m)) for m in mults]
    cases=[]; best_results={}
    # S0: diesel only.
    m,r=make_case("S0",0,0,0,diesel0,load,unit,fuel_price,battery_cost); cases.append(m); best_results["S0"]=(m,r)
    # S1: diesel + PV; no battery.
    s1=[]
    for pv in K(GRID["S1_pv"]):
        m,r=make_case("S1",pv,0,0,diesel0,load,unit,fuel_price,battery_cost)
        if m["LPSP"]<=0.01: s1.append((m,r))
    if s1: best_results["S1"]=min(s1,key=lambda x:x[0]["LCOE_$_kWh"]); cases.append(best_results["S1"][0])
    else: cases.append({"Scenario":"S1","LPSP":np.nan,"LCOE_$_kWh":np.nan})
    # S2: diesel + PV + battery; full diesel backup.
    s2=[]
    for pv in K(GRID["S2_pv"]):
        for eb in K(GRID["S2_e"]):
            for pb in K(GRID["S2_p"]):
                m,r=make_case("S2",pv,eb,pb,diesel0,load,unit,fuel_price,battery_cost)
                s2.append((m,r))
    feasible=[x for x in s2 if x[0]["LPSP"]<=0.01]
    if feasible: best_results["S2"]=min(feasible,key=lambda x:x[0]["LCOE_$_kWh"]); cases.append(best_results["S2"][0])
    else: cases.append({"Scenario":"S2","LPSP":np.nan,"LCOE_$_kWh":np.nan})
    # S3: high-renewable; large PV + battery and diesel backup limited to 75% of peak.
    s3=[]
    for pv in K(GRID["S3_pv"]):
        for eb in K(GRID["S3_e"]):
            for pb in K(GRID["S3_p"]):
                m,r=make_case("S3",pv,eb,pb,0.75*peak,load,unit,fuel_price,battery_cost)
                s3.append((m,r))
    feasible=[x for x in s3 if x[0]["LPSP"]<=0.01]
    if feasible: best_results["S3"]=min(feasible,key=lambda x:x[0]["LCOE_$_kWh"]); cases.append(best_results["S3"][0])
    else: cases.append({"Scenario":"S3","LPSP":np.nan,"LCOE_$_kWh":np.nan})
    # Baseline-relative savings and simple payback.
    baseline=best_results["S0"][0]
    for name,(m,r) in best_results.items():
        m["Fuel_saved_vs_S0_gal_yr"]=baseline["Fuel_gal_yr"]-m["Fuel_gal_yr"]
        m["CO2_saved_vs_S0_tonnes_yr"]=baseline["CO2_tonnes_yr"]-m["CO2_tonnes_yr"]
        savings=(baseline["Annual_OM_$"]+baseline["Fuel_cost_$"])-(m["Annual_OM_$"]+m["Fuel_cost_$"])
        m["Payback_yr"]=(m["CapEx_$"]-baseline["CapEx_$"])/savings if savings>0 and m["CapEx_$"]>baseline["CapEx_$"] else (0.0 if m["CapEx_$"]==0 else float("nan"))
    summary=pd.DataFrame(cases)
    eligible=[(name,mr) for name,mr in best_results.items() if mr[0]["LPSP"]<=0.01]
    best=min(eligible,key=lambda x:x[1][0]["LCOE_$_kWh"]) if eligible else None
    return summary,best_results,best

SC = {"S0": "#6b7280", "S1": "#e0a100", "S2": "#2e7d5b", "S3": "#1f5fa8"}
plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Liberation Serif", "DejaVu Serif"],
                     "font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "mathtext.fontset": "stix"})

def pick_best_display(best_results, best):
    """Case to show in dispatch/Sankey plots: best feasible non-baseline case if any."""
    cands = [(k, v) for k, v in best_results.items() if k != "S0" and v[0]["LPSP"] <= 0.01]
    return min(cands, key=lambda kv: kv[1][0]["LCOE_$_kWh"]) if cands else ("S0", best_results["S0"])

def plot_results(d, summary, best_results, best, outdir):
    outdir.mkdir(parents=True, exist_ok=True)
    name, (m, r) = pick_best_display(best_results, best)
    valid = summary.dropna(subset=["Fuel_gal_yr"])
    cols = [SC[s] for s in valid.Scenario]
    # Figure 1: winter week vs summer week dispatch (Arctic seasonal contrast).
    fig, axs = plt.subplots(1, 2, figsize=(13, 4.6), sharey=True)
    for ax, (label, day0) in zip(axs, (("Winter week (Jan 15–21)", 14), ("Summer week (Jun 24–30)", 175))):
        sl = slice(24 * day0, 24 * day0 + 168); x = np.arange(168) / 24
        pv_used = np.minimum(r["pv"][sl], r["load"][sl])
        ax.stackplot(x, pv_used, r["dis"][sl], r["dg"][sl], colors=[SC["S1"], SC["S2"], SC["S0"]],
                     labels=["PV to load", "Battery discharge", "Diesel"])
        ax.plot(x, r["load"][sl], color="black", lw=1.5, label="Load")
        ax.set_title(label); ax.set_xlabel("Days"); ax.set_xlim(0, 7)
    axs[0].set_ylabel("Power (kW)")
    axs[0].legend(ncol=4, loc="upper center", bbox_to_anchor=(1.0, -0.18), frameon=False)
    fig.suptitle(f"Hourly dispatch, {name} best feasible case (PV {m['PV_kW']:.0f} kW, battery {m['Battery_kWh']:.0f} kWh / {m['Battery_kW']:.0f} kW)", y=1.0)
    fig.tight_layout(); fig.savefig(outdir/"01_dispatch_week.png", dpi=180, bbox_inches="tight"); plt.close(fig)
    # Figure 2: fuel and emissions.
    fig, ax = plt.subplots(1, 2, figsize=(10, 4))
    ax[0].bar(valid.Scenario, valid.Fuel_gal_yr/1e6, color=cols); ax[0].set_ylabel("Diesel (million gal/year)"); ax[0].set_title("Annual fuel use")
    ax[1].bar(valid.Scenario, valid.CO2_tonnes_yr/1e3, color=cols); ax[1].set_ylabel("CO₂ (thousand tonnes/year)"); ax[1].set_title("Annual emissions")
    for a_, col in zip(ax, ("Fuel_gal_yr", "CO2_tonnes_yr")):
        div = 1e6 if col == "Fuel_gal_yr" else 1e3
        for i, v in enumerate(valid[col]): a_.text(i, v/div, f"{v/div:.2f}" if div == 1e6 else f"{v/div:.1f}", ha="center", va="bottom")
    fig.tight_layout(); fig.savefig(outdir/"02_fuel_emissions.png", dpi=180); plt.close(fig)
    # Figure 3: LCOE.
    fig, ax = plt.subplots(figsize=(7, 4)); bars = ax.bar(valid.Scenario, valid["LCOE_$_kWh"], color=cols)
    for bb, v in zip(bars, valid["LCOE_$_kWh"]): ax.text(bb.get_x()+bb.get_width()/2, v, f"${v:.3f}", ha="center", va="bottom")
    ax.set_ylabel("LCOE ($/kWh)"); ax.set_title("Lowest feasible LCOE by scenario (LPSP ≤ 1%)")
    fig.tight_layout(); fig.savefig(outdir/"03_lcoe.png", dpi=180); plt.close(fig)
    # Figure 4: S2 PV x battery-energy heat map (best across battery power ratings).
    load = d.load_kW.to_numpy(float); unit = pv_unit_power(d.G_Wm2.to_numpy(float), d.T_amb_C.to_numpy(float)); peak = load.max()
    pvs = [int(round(peak*x)) for x in GRID["S2_pv"]]; ebs = [int(round(peak*x)) for x in GRID["S2_e"]]
    z = np.full((len(ebs), len(pvs)), np.nan)
    for i, eb in enumerate(ebs):
        for j, pv in enumerate(pvs):
            vals = [make_case("S2", pv, eb, int(round(peak*x)), peak, load, unit, None, None)[0]["LCOE_$_kWh"] for x in GRID["S2_p"]]
            z[i, j] = min(vals)
    fig, ax = plt.subplots(figsize=(8, 5)); im = ax.imshow(z, aspect="auto", origin="lower", cmap="viridis_r")
    fig.colorbar(im, label="LCOE ($/kWh)")
    for yi in range(len(ebs)):
        for xi in range(len(pvs)): ax.text(xi, yi, f"{z[yi,xi]:.3f}", ha="center", va="center", color="white" if z[yi,xi] > np.nanmedian(z) else "black", fontsize=8)
    ax.set_xticks(range(len(pvs)), pvs); ax.set_yticks(range(len(ebs)), ebs)
    ax.set_xlabel("PV size (kW)"); ax.set_ylabel("Battery energy (kWh)"); ax.set_title("S2: LCOE by PV and battery energy size")
    fig.tight_layout(); fig.savefig(outdir/"04_s2_heatmap.png", dpi=180); plt.close(fig)
    # Figure 5: payback.
    cands = [(k, v[0]) for k, v in best_results.items() if k != "S0" and v[0]["LPSP"] <= 0.01]
    if cands:
        k, bm = min(cands, key=lambda x: x[1]["LCOE_$_kWh"]); b0 = best_results["S0"][0]
        sav = (b0["Annual_OM_$"]+b0["Fuel_cost_$"]) - (bm["Annual_OM_$"]+bm["Fuel_cost_$"]); yrs = np.arange(0, 26)
        fig, ax = plt.subplots(figsize=(7, 4)); ax.plot(yrs, yrs*sav/1e6, color=SC[k], lw=2, label="Cumulative operating savings")
        ax.axhline(bm["CapEx_$"]/1e6, ls="--", color="#b91c1c", label="Incremental capital cost")
        ax.set_xlabel("Years"); ax.set_ylabel("Million $"); ax.set_title(f"Simple payback, {k} vs. S0"); ax.legend(frameon=False)
        fig.tight_layout(); fig.savefig(outdir/"05_payback.png", dpi=180); plt.close(fig)
    # Figure 6: block diagram.
    fig, ax = plt.subplots(figsize=(12, 3)); ax.axis("off")
    boxes = [("Hourly demand", 0.03), ("PV model", 0.22), ("Net load", 0.41), ("Battery dispatch", 0.58), ("Diesel backup", 0.77), ("Cost / CO₂ /\nreliability", 0.91)]
    for label, xp in boxes: ax.text(xp, 0.55, label, ha="center", va="center", bbox=dict(boxstyle="round,pad=0.6", fc="white", ec="black"), transform=ax.transAxes)
    for i in range(len(boxes)-1): ax.annotate("", xy=(boxes[i+1][1]-0.055, 0.55), xytext=(boxes[i][1]+0.055, 0.55), xycoords=ax.transAxes, arrowprops=dict(arrowstyle="->"))
    ax.set_title("Kotzebue remote-community energy system model"); fig.tight_layout(); fig.savefig(outdir/"06_system_diagram.png", dpi=180); plt.close(fig)
    # Figure 7: where the served energy comes from, by scenario (stacked bars).
    rows = []
    for k, (mm, rr) in best_results.items():
        pv_direct = float(np.sum(np.minimum(rr["pv"], rr["load"])))
        rows.append((k, pv_direct, float(np.sum(rr["dis"])), float(np.sum(rr["dg"])), float(np.sum(rr["unmet"]))))
    fig, ax = plt.subplots(figsize=(8, 4.2)); bottom = np.zeros(len(rows)); labs = [r_[0] for r_ in rows]
    for idx, (lab, col) in enumerate((("PV direct to load", SC["S1"]), ("Battery discharge", SC["S2"]), ("Diesel", SC["S0"]), ("Unmet", "#b91c1c")), start=1):
        vals = np.array([r_[idx] for r_ in rows])/1e6; ax.bar(labs, vals, bottom=bottom, color=col, label=lab); bottom += vals
    ax.set_ylabel("Energy (GWh/year)"); ax.set_title("Annual energy supplied to load, by source"); ax.legend(frameon=False, ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.1))
    fig.tight_layout(); fig.savefig(outdir/"07_energy_sources.png", dpi=180); plt.close(fig)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default=str(DATA/"kotzebue_synthetic_proxy_8760.csv"))
    ap.add_argument("--fuel-price", type=float, default=P["diesel_price"])
    ap.add_argument("--battery-cost", type=float, default=P["battery_capex_per_kwh"])
    ap.add_argument("--skip-sensitivity", action="store_true", help="faster run")
    args = ap.parse_args()
    d = load_inputs(args.input)
    ALL_CASES.clear()
    summary, bests, best = run_model(d, args.fuel_price, args.battery_cost)
    base_cases = pd.DataFrame(ALL_CASES)
    OUT.mkdir(exist_ok=True); FIG.mkdir(exist_ok=True)
    base_cases.to_csv(OUT/"all_cases_base_run.csv", index=False)
    summary.to_csv(OUT/"scenario_comparison.csv", index=False)
    plot_results(d, summary, bests, best, FIG)
    # Sensitivity: 3 x 3 grid, diesel price and battery cost at 70%, 100%, 130% of base values.
    if not args.skip_sensitivity:
        sens = []
        for fp in [args.fuel_price*0.7, args.fuel_price, args.fuel_price*1.3]:
            for bc in [args.battery_cost*0.7, args.battery_cost, args.battery_cost*1.3]:
                sm, bm, bt = run_model(d, fp, bc)
                if bt:
                    rec = dict(bt[1][0]); rec.update({"Fuel_price_$_gal": fp, "Battery_cost_$_kWh": bc, "Best_scenario": bt[0]}); sens.append(rec)
        sens_df = pd.DataFrame(sens); sens_df.to_csv(OUT/"sensitivity_results.csv", index=False)
        if not sens_df.empty:
            pv_ = sens_df.pivot(index="Battery_cost_$_kWh", columns="Fuel_price_$_gal", values="LCOE_$_kWh")
            sc_ = sens_df.pivot(index="Battery_cost_$_kWh", columns="Fuel_price_$_gal", values="Best_scenario")
            fig, ax = plt.subplots(figsize=(7, 5)); im = ax.imshow(pv_.values, origin="lower", aspect="auto", cmap="viridis_r")
            fig.colorbar(im, label="Best feasible LCOE ($/kWh)")
            for yi in range(pv_.shape[0]):
                for xi in range(pv_.shape[1]):
                    ax.text(xi, yi, f"{pv_.values[yi,xi]:.3f}\n{sc_.values[yi,xi]}", ha="center", va="center", color="white" if pv_.values[yi,xi] > np.nanmedian(pv_.values) else "black")
            ax.set_xticks(range(len(pv_.columns)), [f"{v:.2f}" for v in pv_.columns]); ax.set_yticks(range(len(pv_.index)), [f"{v:.0f}" for v in pv_.index])
            ax.set_xlabel("Diesel price ($/gal)"); ax.set_ylabel("Battery capital cost ($/kWh)")
            ax.set_title("Sensitivity of optimized LCOE (cell label: best scenario)")
            fig.tight_layout(); fig.savefig(FIG/"08_sensitivity_heatmap.png", dpi=180); plt.close(fig)
    cols = ["Scenario", "PV_kW", "Battery_kWh", "Battery_kW", "Diesel_kW", "LPSP", "RF", "Fuel_gal_yr", "CO2_tonnes_yr", "CapEx_$", "LCOE_$_kWh", "Payback_yr"]
    txt = ["FINAL RESULTS — INPUT DATA: " + Path(args.input).name,
           "Best feasible scenario: " + (best[0] if best else "none"), "",
           "Scenario comparison:", summary[[c for c in cols if c in summary.columns]].to_string(index=False, float_format=lambda v: f"{v:,.4g}")]
    (OUT/"run_output.txt").write_text("\n".join(txt))
    if best: (OUT/"final_results.json").write_text(json.dumps(best[1][0], indent=2, default=float))
    print("\n".join(txt))

if __name__ == "__main__":
    main()
