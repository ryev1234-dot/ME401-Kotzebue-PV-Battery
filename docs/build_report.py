"""Builds docs/ME401_Kotzebue_Final_Report.docx (Times New Roman, black) from the model's results files, then a PDF
copy with LibreOffice if available. Every number comes from results/*.csv|json and data/aedg/public_capacity.csv.
Run after src/energy_model.py:   python docs/build_report.py"""
from pathlib import Path
import sys, re, subprocess, shutil
import numpy as np, pandas as pd
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "src"))
import energy_model as em
R = ROOT / "results"; F = ROOT / "figures"; P = em.P

# ------------------------------------------------------------------ numbers
sc = pd.read_csv(R / "scenario_comparison.csv").set_index("Scenario"); allc = pd.read_csv(R / "all_cases_base_run.csv")
sens = pd.read_csv(R / "sensitivity_results.csv")
d = em.load_inputs(ROOT / "data" / "kotzebue_synthetic_proxy_8760.csv")
load = d.load_kW.to_numpy(float); unit = em.pv_unit_power(d.G_Wm2.to_numpy(float), d.T_amb_C.to_numpy(float))
s0, s1, s2 = sc.loc["S0"], sc.loc["S1"], sc.loc["S2"]; s3 = allc[allc.Scenario == "S3"].sort_values("LPSP").iloc[0]
pv_gen = float(np.sum(s1.PV_kW * unit)); cf = pv_gen / (s1.PV_kW * 8760)
jan_feb = float(np.sum(unit[: 24 * 59] * s1.PV_kW)); dec = float(np.sum(unit[24 * 334:] * s1.PV_kW))
cap = pd.read_csv(ROOT / "data" / "aedg" / "public_capacity.csv"); cap = cap[cap.name == "Kotzebue"].sort_values("service_area_capacity_mw", ascending=False)
cmw = dict(zip(cap.fuel_type, cap.service_area_capacity_mw)); peak, avg = load.max(), load.mean()
fm = lambda v, n=0: f"{v:,.{n}f}"
fuel_save_pct = s1.Fuel_saved_vs_S0_gal_yr / s0.Fuel_gal_yr * 100
n_s3 = int((allc.Scenario == "S3").sum())

# ------------------------------------------------------------------ document helpers
doc = Document(); FONT = "Times New Roman"; BLACK = RGBColor(0, 0, 0)
sec = doc.sections[0]; sec.page_width, sec.page_height = Inches(8.5), Inches(11)
for m in ("left_margin", "right_margin", "top_margin", "bottom_margin"): setattr(sec, m, Inches(1))

def setfont(style, size, bold=False, italic=False):
    style.font.name = FONT; style.font.size = Pt(size); style.font.bold = bold; style.font.italic = italic; style.font.color.rgb = BLACK
    rpr = style.element.get_or_add_rPr(); rf = rpr.find(qn("w:rFonts"))
    if rf is None: rf = OxmlElement("w:rFonts"); rpr.append(rf)
    for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"): rf.set(qn(a), FONT)
    for a in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        if rf.get(qn(a)) is not None: del rf.attrib[qn(a)]
setfont(doc.styles["Normal"], 12)
doc.styles["Normal"].paragraph_format.space_after = Pt(6); doc.styles["Normal"].paragraph_format.line_spacing = 1.15
for name, size in (("Heading 1", 14), ("Heading 2", 12), ("Title", 20)):
    setfont(doc.styles[name], size, bold=True, italic=(name == "Heading 2"))
    pf = doc.styles[name].paragraph_format; pf.keep_with_next = True
    pf.space_before = Pt(14 if name == "Heading 1" else 8); pf.space_after = Pt(4)

TOK = re.compile(r"(_\{[^}]*\}|\^\{[^}]*\}|\*\*[^*]+\*\*|\*[^*]+\*)")
def runs(p, text, size=None, bold=None, italic=None):
    for part in TOK.split(text):
        if not part: continue
        sub = sup = False; b, i = bold, italic
        if part.startswith("_{"): part, sub = part[2:-1], True
        elif part.startswith("^{"): part, sup = part[2:-1], True
        elif part.startswith("**"): part, b = part[2:-2], True
        elif part.startswith("*"): part, i = part[1:-1], True
        r = p.add_run(part); r.font.name = FONT; r.font.color.rgb = BLACK
        r._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
        if size: r.font.size = Pt(size)
        if b is not None: r.font.bold = b
        if i is not None: r.font.italic = i
        r.font.subscript = sub; r.font.superscript = sup
    return p
def para(text, align=None, size=None, bold=None, italic=None, after=None, indent=None, keep=False):
    p = doc.add_paragraph(); runs(p, text, size, bold, italic)
    if align == "c": p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    elif align == "j": p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if after is not None: p.paragraph_format.space_after = Pt(after)
    if indent: p.paragraph_format.left_indent = Inches(indent)
    p.paragraph_format.keep_with_next = keep
    return p
def h1(t): return doc.add_heading(t, 1)
def h2(t): return doc.add_heading(t, 2)
def bullets(items, style="List Bullet"):
    for t in items:
        p = doc.add_paragraph(style=style); runs(p, t); p.paragraph_format.space_after = Pt(3)
def eq(text): 
    p = para(text, align="c", after=3); p.paragraph_format.space_before = Pt(2); return p
def shade(cell, fill):
    tcPr = cell._element.get_or_add_tcPr(); sh = OxmlElement("w:shd"); sh.set(qn("w:val"), "clear"); sh.set(qn("w:color"), "auto"); sh.set(qn("w:fill"), fill); tcPr.append(sh)
def table(header, rows, widths=None, size=10, left_cols=(0,)):
    t = doc.add_table(rows=1, cols=len(header)); t.style = "Table Grid"; t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]; c.text = ""; p = c.paragraphs[0]; runs(p, h, size, bold=True); p.alignment = WD_ALIGN_PARAGRAPH.CENTER; shade(c, "D9D9D9")
    trPr = t.rows[0]._tr.get_or_add_trPr(); th = OxmlElement("w:tblHeader"); th.set(qn("w:val"), "true"); trPr.append(th)
    for r in rows:
        cells = t.add_row().cells
        for i, v in enumerate(r):
            cells[i].text = ""; p = cells[i].paragraphs[0]; runs(p, str(v), size)
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if i in left_cols else WD_ALIGN_PARAGRAPH.CENTER
    for row in t.rows:
        trPr = row._tr.get_or_add_trPr(); cs = OxmlElement("w:cantSplit"); cs.set(qn("w:val"), "true"); trPr.append(cs)
        for c in row.cells:
            for p in c.paragraphs: p.paragraph_format.space_after = Pt(1); p.paragraph_format.space_before = Pt(1); p.paragraph_format.line_spacing = 1.0
    if widths:
        t.autofit = False
        for row in t.rows:
            for c, w in zip(row.cells, widths): c.width = Inches(w)
    return t
def caption(t): 
    p = para(t, align="c", size=10.5, after=10); return p
def figure(name, width, cap):
    doc.add_picture(str(F / name), width=Inches(width)); p = doc.paragraphs[-1]; p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True; p.paragraph_format.space_after = Pt(2); caption(cap)
def boxed(text):
    t = doc.add_table(rows=1, cols=1); t.style = "Table Grid"; c = t.rows[0].cells[0]; c.text = ""; p = c.paragraphs[0]; runs(p, text, 11); p.paragraph_format.space_after = Pt(2)
    shade(c, "F2F2F2"); doc.add_paragraph().paragraph_format.space_after = Pt(2)
# footer page number
fp = sec.footer.paragraphs[0]; fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
runs(fp, "ME 401 | Kotzebue Solar PV and Battery Optimization | Page ", 9)
r = fp.add_run(); r.font.size = Pt(9); r.font.name = FONT; r.font.color.rgb = BLACK
for tag, txt in (("begin", None), (None, "PAGE"), ("end", None)):
    if tag: e = OxmlElement("w:fldChar"); e.set(qn("w:fldCharType"), tag)
    else: e = OxmlElement("w:instrText"); e.set(qn("xml:space"), "preserve"); e.text = txt
    r._r.append(e)

# ------------------------------------------------------------------ title block
para("**Solar PV and Battery Energy Optimization for a Remote Community in Kotzebue, Alaska**", align="c", size=20, after=8)
para("ME 401 – Track A: Energy System Optimization | Main Project Technical Report", align="c", after=2)
para("Ryan Aman and Matt Conti", align="c", after=2); para("November 27, 2026", align="c", after=2)
para("GitHub repository: [add your repository URL here]", align="c", after=10)
boxed("**Data note.** Site context in this report comes from two published sources: (1) the Kotzebue Electric Association (KEA), which reports 19,296,540 kWh sold annually and is used to set the annual scale of demand; and (2) the 2021 Kotzebue service-area generation capacity published by the Alaska Center for Energy and Power (ACEP) through the Alaska Energy Data Gateway (AEDG). "
      "The hourly load, solar irradiance and temperature profiles are modeled inputs built for a Kotzebue-like system (66.9° N) and parameterized from those sources and typical Arctic conditions; they are not measured utility or weather-station records. "
      "Results are therefore model-based scenario comparisons, not measured or site-validated Kotzebue performance.")

# ------------------------------------------------------------------ executive summary
h1("Executive Summary")
para(f"Kotzebue, Alaska is a remote Arctic community whose electricity depends heavily on diesel. This project evaluates whether additional solar photovoltaic (PV) generation and battery storage could cut diesel use and CO_{{2}} emissions at competitive cost while keeping at least 99% of annual demand served (loss of power supply probability, LPSP ≤ 1%). "
     f"Published 2021 capacity data show that the Kotzebue service area already reports {cmw['Distillate Fuel Oil']:.1f} MW of distillate-fuel-oil capacity, {cmw['Wind']:.1f} MW of wind, {cmw['Solar']:.1f} MW of solar and {cmw['Electricity used for Energy Storage']:.1f} MW in an energy-storage category, so the diesel-only case in this study is a modeling comparator, not a description of the actual system.", align="j")
para(f"A Python model simulates one year hour by hour and compares four configurations: diesel only (S0), diesel plus PV (S1), diesel plus PV and battery (S2), and a high-renewable case with diesel limited to 75% of peak load (S3). For each scenario it searches a grid of PV and battery sizes and keeps the lowest levelized cost of energy (LCOE) that meets the reliability limit.", align="j")
para(f"**Main findings.** The lowest-cost feasible design is S1 with {fm(s1.PV_kW)} kW of PV and no battery. It reduces diesel use by {fm(s1.Fuel_saved_vs_S0_gal_yr)} gallons per year ({fuel_save_pct:.0f}%) and CO_{{2}} by {fm(s1.CO2_saved_vs_S0_tonnes_yr)} tonnes per year. LCOE is ${s1['LCOE_$_kWh']:.3f}/kWh compared with ${s0['LCOE_$_kWh']:.3f}/kWh for diesel only, with a simple payback of {s1.Payback_yr:.1f} years. "
     f"Adding a battery (S2) did not lower cost. The high-renewable case (S3) could not meet the reliability limit; the best of {n_s3} designs tested reached {s3.LPSP*100:.2f}% unmet load. The preferred configuration depends on diesel price: at $2.29/gal the diesel-only system is cheapest, while at $4.25/gal larger PV systems are best.", align="j")
para("**Recommendation (conditional).** Carry a PV-plus-diesel configuration forward to detailed study and do not pursue a battery-heavy design on this evidence. The recommendation must be re-checked against verified hourly utility load, traceable weather data and sourced cost inputs before it supports a real investment decision.", align="j")
rows = []
for k in ("S0", "S1", "S2", "S3"):
    r_ = sc.loc[k]
    if pd.isna(r_.PV_kW): rows.append([k, "–", "–", f"{s3.LPSP*100:.2f}% (best found)", "–", "–", "–", "–", "Infeasible"])
    else: rows.append([k, fm(r_.PV_kW), f"{fm(r_.Battery_kWh)} / {fm(r_.Battery_kW)}", f"{r_.LPSP*100:.2f}%", f"{r_.RF*100:.1f}%", fm(r_.Fuel_gal_yr), fm(r_.CO2_tonnes_yr), f"{r_['LCOE_$_kWh']:.3f}", "–" if k == "S0" else f"{r_.Payback_yr:.1f}"])
table(["Scenario", "PV (kW)", "Battery (kWh / kW)", "LPSP", "Renew. fraction", "Diesel (gal/yr)", "CO_{2} (t/yr)", "LCOE ($/kWh)", "Payback (yr)"], rows, size=9, widths=[0.75, 0.6, 0.85, 0.7, 0.8, 0.8, 0.65, 0.65, 0.7])
caption("Table 1. Best feasible design for each scenario (LPSP ≤ 1%). Modeled results.")

# ------------------------------------------------------------------ 1
h1("1. Introduction and Motivation")
para("Remote communities often face high delivered-fuel costs, supply-chain risk and limited generation options. Hybrid systems combine dispatchable generation with variable renewable resources and storage. Solar PV can reduce daytime diesel generation, and batteries can move some renewable energy to hours when PV output is low. In the Arctic, solar output swings from nearly zero in winter to a 24-hour sun in summer, so PV alone cannot carry the system through the year. Wind is also important in Arctic communities, which makes it necessary to acknowledge existing resources before evaluating new ones.", align="j")
para("The engineering question is: *what PV and battery configuration minimizes modeled energy cost while keeping unmet demand at or below 1%?* The primary stakeholders are the local electric utility and the community it serves.", align="j")

# ------------------------------------------------------------------ 2
h1("2. Background and Site Data")
h2("2.1 Published 2021 capacity context")
para(f"The Alaska Center for Energy and Power (ACEP) at the University of Alaska Fairbanks publishes the *Yearly Electrical Generation Capacity by Community* dataset through the Alaska Energy Data Gateway. The Kotzebue records are for 2021 and list {cmw['Distillate Fuel Oil']:.1f} MW distillate fuel oil, {cmw['Wind']:.1f} MW wind, {cmw['Solar']:.1f} MW solar, and {cmw['Electricity used for Energy Storage']:.1f} MW under “Electricity used for Energy Storage” (ACEP, 2026). The unmodified file is included in the repository (data/aedg/).", align="j")
lab = {"Distillate Fuel Oil": "Distillate fuel oil", "Wind": "Wind", "Solar": "Solar", "Electricity used for Energy Storage": "Electricity used for energy storage"}
table(["2021 Kotzebue dataset category", "Service-area capacity (MW)"], [[lab[r_.fuel_type], f"{r_.service_area_capacity_mw:.1f}"] for r_ in cap.itertuples()], widths=[3.6, 2.2], size=11)
caption("Table 2. Kotzebue service-area generation capacity, ACEP / AEDG public_capacity dataset (2021).")
figure("00_aedg_capacity_2021.png", 5.0, "Figure 1. Published 2021 Kotzebue service-area capacity categories. Storage is a dataset category in MW, not MWh.")
para("*Interpretation caution.* AEDG defines these values as service-area nameplate capacity summed over the grid. Its documentation notes that interconnected grids can make plant-to-community assignment ambiguous and that the same grid capacity may be reported for several communities. The values should not be read as confirmed ratings of individual KEA generators, and the storage entry is power (MW), not battery energy capacity (MWh).", align="j")
h2("2.2 Annual demand scale")
para("The KEA website lists 19,296,540 kWh sold annually (no data year is stated). This study scales annual modeled demand to approximately 19.3 GWh. Utility sales differ from gross generation because of distribution losses and station service, so this is a reference scale rather than a reconciled generation figure.", align="j")
h2("2.3 Modeled hourly inputs")
para(f"The simulation uses an 8,760-hour input file with load, irradiance and ambient temperature. These profiles were generated for a Kotzebue-like system: Arctic solar geometry at 66.9° N (polar night in winter and midnight sun in summer, about {d.G_Wm2.sum()/1000:.0f} kWh/m² per year), a mean temperature near {d.T_amb_C.mean():.0f} °C, and a winter-peaking daily load shape scaled to the KEA annual figure (average {fm(avg)} kW, peak {fm(peak)} kW). They are model inputs, not measured Kotzebue observations. The published capacity data are site context only and are not used as hourly demand or production. The model also does not dispatch the existing wind capacity; this is a deliberate scope boundary for the PV, battery and diesel comparison and is listed as a limitation.", align="j")

# ------------------------------------------------------------------ 3
h1("3. Methodology")
para("The model uses a one-hour time step over 8,760 hours and represents one electrical bus without network losses. In each hour PV serves load first, surplus PV charges the battery, the battery discharges during shortfalls within its power and state-of-charge (SOC) limits, and diesel supplies the remaining deficit up to its rated capacity. Unmet load and curtailed PV are recorded. Existing diesel generator capital cost is excluded from all scenarios.", align="j")
h2("3.1 Governing equations")
eq("(1)  T_{cell} = T_{amb} + [(NOCT − 20)/800] · G")
eq("(2)  P_{pv} = P_{rated} · (G/1000) · [1 + γ(T_{cell} − 25)] · (1 − L_{sys}) · η_{inv}")
eq("(3)  P_{net} = P_{load} − P_{pv}")
eq("(4)  P_{ch} = min[ −P_{net}, P_{bat,max}, (SOC_{max} − SOC) E_{bat} / (η_{c} Δt) ]   (surplus)")
eq("(5)  P_{dis} = min[ P_{net}, P_{bat,max}, (SOC − SOC_{min}) E_{bat} η_{d} / Δt ]   (shortfall)")
eq("(6)  SOC(t+1) = SOC(t) + [ η_{c} P_{ch} − P_{dis} / η_{d} ] Δt / E_{bat}")
eq("(7)  P_{dg} = min[ P_{dg,rated}, max(0, P_{net} − P_{dis}) ]")
eq("(8)  P_{unmet} = max(0, P_{net} − P_{dis} − P_{dg})")
eq("(9)  P_{curt} = max(0, −P_{net} − P_{ch})")
eq("(10)  Fuel (L/h) = a · P_{dg} + b · P_{dg,rated}   (only in hours when P_{dg} > 0)")
eq("(11)  LPSP = Σ P_{unmet} Δt / Σ P_{load} Δt")
eq("(12)  RF = 1 − Σ P_{dg} Δt / Σ P_{load} Δt")
eq("(13)  CO_{2} = V_{fuel} · EF   (V_{fuel} in US gallons = liters / 3.785)")
eq("(14)  ΔCO_{2} = CO_{2,S0} − CO_{2,Sk}")
eq("(15)  CRF = i (1 + i)^{n} / [ (1 + i)^{n} − 1 ]")
eq("(16)  C_{ann} = CRF · CapEx + C_{O&M} + V_{fuel} · p_{fuel}")
eq("(17)  LCOE = C_{ann} / Σ (P_{load} − P_{unmet}) Δt")
eq("(18)  Payback = (CapEx_{k} − CapEx_{0}) / [ (O&M + fuel)_{0} − (O&M + fuel)_{k} ]")
eq("(19)  minimize LCOE over PV and battery size, subject to LPSP ≤ 0.01")
para("Here G is irradiance (W/m²), γ the PV temperature coefficient, L_{sys} the system-loss fraction, η_{inv} the inverter efficiency, η_{c} = η_{d} = √η_{RT} the battery charge and discharge efficiencies, RF the renewable fraction, EF the CO_{2} factor, CRF the capital recovery factor, i the discount rate and n the project life.", align="j")
h2("3.2 Scenarios and sizing")
bullets(["**S0:** diesel-only modeling comparator (diesel capacity equal to peak load); not a representation of the actual Kotzebue mix.",
         "**S1:** diesel plus PV (0.5 to 4 times peak load in kW).",
         "**S2:** diesel plus PV and battery (battery energy 0.25 to 8 times peak load in kWh; power 0.1 to 1 times peak in kW).",
         "**S3:** much larger PV (2 to 5 times peak) and battery (4 to 12 times peak in kWh), with diesel capacity limited to 75% of peak load."])
para("Every candidate is simulated for the full year. Designs with LPSP above 1% are discarded, and the lowest-LCOE survivor is kept for each scenario. The code includes both battery energy-capacity cost ($/kWh) and battery power-capacity cost ($/kW) in capital cost.", align="j")

# ------------------------------------------------------------------ 4
h1("4. Model Assumptions")
A = [("Time step / duration", "1 hour / 8,760 hours"), ("PV NOCT", f"{P['NOCT']:.0f} °C"), ("PV temperature coefficient", f"{P['gamma']} per °C"),
     ("PV system losses", f"{P['L_sys']*100:.0f}%"), ("Inverter efficiency", f"{P['eta_inv']*100:.0f}%"), ("Battery round-trip efficiency", f"{P['eta_RT']*100:.0f}%"),
     ("Battery SOC limits", f"{P['SOC_min']*100:.0f}% – {P['SOC_max']*100:.0f}%"), ("Diesel fuel curve", f"{P['a']} L/kWh + {P['b']} L/kW-rated while running"),
     ("Diesel emissions factor", f"{P['EF']} kg CO_{{2}} per US gallon"), ("Discount rate / project life", f"{P['discount']*100:.0f}% / {P['life']} years"),
     ("Diesel price", f"${P['diesel_price']:.2f}/gal"), ("PV capital cost", f"${P['pv_capex_per_kw']:,.0f}/kW"), ("Battery energy capital cost", f"${P['battery_capex_per_kwh']:,.0f}/kWh"),
     ("Battery power capital cost", f"${P['battery_power_capex_per_kw']:,.0f}/kW"), ("PV O&M", f"${P['pv_om_per_kw_yr']:.0f}/kW-year"), ("Battery O&M", f"{P['battery_om_fraction']*100:.0f}% of battery capital cost per year"),
     ("Existing diesel plant", "Retained in all scenarios; capital cost excluded"), ("Reliability limit", "LPSP ≤ 1% of annual demand")]
table(["Parameter", "Value"], [list(a) for a in A], widths=[3.0, 3.4], size=11, left_cols=(0, 1))
caption("Table 3. Model assumptions used in the current run.")
para("These are working model inputs, not verified local quotations. The diesel price, equipment costs, fuel curve and emissions factor should be supported with current, appropriate references before the economic and emissions results are treated as decision-grade. Other simplifications: no battery degradation or replacement, no generator minimum-load or ramping limits, no outages, no fuel-delivery constraints, and global horizontal irradiance used as a proxy for plane-of-array irradiance.", align="j")

# ------------------------------------------------------------------ 5
h1("5. Results")
para(f"All values in this section are modeled outputs. The diesel-only comparator burns {fm(s0.Fuel_gal_yr)} gallons per year and emits {fm(s0.CO2_tonnes_yr)} tonnes of CO_{{2}}, at an LCOE of ${s0['LCOE_$_kWh']:.3f}/kWh (Table 1). "
     f"The best PV-diesel design (S1) installs {fm(s1.PV_kW)} kW of PV (about twice the peak load), generates {pv_gen/1e6:.1f} GWh per year (capacity factor {cf*100:.1f}%), and raises the renewable fraction to {s1.RF*100:.1f}%. Its capital cost is ${s1['CapEx_$']/1e6:.2f} million and about {fm(s1.Curtail_kWh/1000)} MWh of PV is curtailed each year. "
     f"The best battery case (S2) adds {fm(s2.Battery_kWh)} kWh / {fm(s2.Battery_kW)} kW of storage and saves a further {fm(s1.Fuel_gal_yr - s2.Fuel_gal_yr)} gallons, but costs more, so LCOE rises from ${s1['LCOE_$_kWh']:.3f} to ${s2['LCOE_$_kWh']:.3f}/kWh.", align="j")
para(f"The high-renewable scenario S3 is infeasible. Across {n_s3} tested designs the lowest LPSP was {s3.LPSP*100:.2f}% (with {fm(s3.PV_kW)} kW of PV and {fm(s3.Battery_kWh)} kWh of battery, LCOE ${s3['LCOE_$_kWh']:.2f}/kWh, renewable fraction {s3.RF*100:.0f}%), above the 1% limit. Winter PV output is almost nil ({jan_feb/1000:.0f} MWh in January and February and {dec/1000:.0f} MWh in December for the S1 array), so a smaller diesel plant cannot cover winter demand.", align="j")
figure("01_dispatch_week.png", 6.4, "Figure 2. Hourly dispatch in a winter week and a summer week for the best PV-diesel case.")
figure("02_fuel_emissions.png", 5.6, "Figure 3. Modeled annual diesel use and CO_{2} emissions by scenario (S3 omitted: no feasible design).")
figure("03_lcoe.png", 4.6, "Figure 4. Lowest feasible LCOE by scenario.")
figure("04_s2_heatmap.png", 5.4, "Figure 5. S2 sizing sweep: LCOE rises with battery energy; the lowest cost is at small batteries and PV near twice peak load.")
figure("05_payback.png", 5.0, f"Figure 6. Simple payback of the best PV-diesel design versus the diesel-only comparator ({s1.Payback_yr:.1f} years).")

# ------------------------------------------------------------------ 6
h1("6. Sensitivity Analysis")
para("The sizing search was repeated on a 3 × 3 grid of diesel price and battery energy capital cost at 70%, 100% and 130% of the base values ($3.27/gal and $388/kWh). Diesel price changes the answer: at $2.29/gal no investment beats the diesel-only comparator, at $3.27/gal the best design is S1, and at $4.25/gal larger PV systems (about three times peak load) are best. Battery cost has almost no effect on the choice because storage does not pay for itself in this model; only at the lowest battery cost and highest diesel price does a small battery become optimal. These are deterministic scenario tests, not a statistical uncertainty analysis.", align="j")
table(["Diesel ($/gal)", "Battery ($/kWh)", "Best scenario", "PV (kW)", "Battery (kWh)", "LCOE ($/kWh)"],
      [[f"{r_['Fuel_price_$_gal']:.2f}", f"{r_['Battery_cost_$_kWh']:.0f}", r_.Best_scenario, fm(r_.PV_kW), fm(r_.Battery_kWh), f"{r_['LCOE_$_kWh']:.3f}"] for _, r_ in sens.iterrows()], size=10, left_cols=())
caption("Table 4. Optimal design under diesel-price and battery-cost variations.")
figure("08_sensitivity_heatmap.png", 4.6, "Figure 7. Optimized LCOE under diesel-price and battery-cost variations (cell labels give the best scenario).")

# ------------------------------------------------------------------ 7-10
h1("7. Discussion and Engineering Trade-offs")
para(f"**Why PV helps but batteries do not.** The renewable fraction of S1 ({s1.RF*100:.0f}%) is higher than its fuel saving ({fuel_save_pct:.0f}%) because the diesel fuel curve (Eq. 10) has a fixed term: whenever the generator runs it burns about {P['b']*s0.Diesel_kW:.0f} L/h even at low output, so fuel is saved only in hours when PV (and storage) covers the entire load. A plant with several smaller engines could shut units off and save more. The Arctic solar profile also limits storage: summer PV is large and winter PV is nearly absent, so seasonal rather than daily storage would be needed.", align="j")
para("**Reliability.** S3 shows the limit of this approach. Limiting diesel to 75% of peak load, even with very large PV and batteries, leaves winter shortfalls above 1%. Reducing reliance on diesel further requires another winter resource, such as wind, or seasonal storage.", align="j")
para(f"**Cost.** The ranking is driven by diesel price and PV capital cost, not storage cost. LCOE differences among S0, S1 and S2 at the base price are small (about {(s0['LCOE_$_kWh']-s1['LCOE_$_kWh'])/s0['LCOE_$_kWh']*100:.0f}%), so the conclusion is sensitive to modest changes in assumed costs.", align="j")
para("**Limitations.** Hourly inputs are modeled rather than measured, costs are preliminary, and the model omits battery degradation, generator minimum loading, outages, fuel logistics, financing and multi-year variability. The 2021 capacity data show that Kotzebue already operates wind, solar and storage; none of these existing resources is dispatched in the model, so the results show the value of adding PV and storage to a diesel system of this size and do not evaluate the actual Kotzebue system. The renewable fraction is defined as one minus diesel energy over load energy, following the project equation, and is not a validated renewable share of Kotzebue consumption.", align="j")
h1("8. Engineering Recommendation")
para(f"For the current model and preliminary cost assumptions, the recommended configuration to study further is PV plus the existing diesel plant (S1), about {fm(s1.PV_kW)} kW of PV with no battery. It is the lowest-cost feasible option at the base diesel price, reduces diesel use by about {fuel_save_pct:.0f}%, and meets reliability by keeping the full diesel plant as backup. A battery-heavy or high-renewable design is not supported by this analysis. If diesel prices fall near $2.29/gal, the model favors keeping the diesel-only comparator. This is a conditional modeling recommendation, not a construction recommendation. Before any site-specific recommendation, the team should:", align="j")
bullets(["Obtain verified hourly KEA demand and generation records and reconcile sales with gross generation.",
         "Obtain traceable hourly irradiance and temperature data for Kotzebue.",
         "Decide how the existing wind and solar capacity should be represented in the baseline and dispatch model.",
         "Verify delivered diesel price, fuel curve, emissions factor, PV and battery costs, O&M and replacement costs.",
         "Stress-test reliability with battery degradation, generator minimum loading, outages, reserve requirements and multi-year weather.",
         "Re-run the model and regenerate all tables and figures after replacing the modeled inputs with measured data."], style="List Number")
h1("9. Future Work")
para("The next iteration should use measured utility data and a traceable hourly weather series, add wind generation or define a scenario that explicitly excludes it, represent the existing wind, solar and storage in the baseline, model multiple diesel units with minimum loading, include battery degradation and replacement, and perform a fuller lifecycle cost analysis. Multi-year weather and load data would help assess seasonal and interannual risk.", align="j")
h1("10. Conclusion")
para(f"This project developed a reproducible hourly framework for comparing diesel, PV, PV-battery and high-renewable configurations for a Kotzebue-based system. Published 2021 capacity data show that wind, solar and storage are already present in the service area. In the model, a large PV-diesel system (S1) is the cheapest feasible option, saves about {fuel_save_pct:.0f}% of diesel and {fm(s1.CO2_saved_vs_S0_tonnes_yr)} tonnes of CO_{{2}} per year, and pays back in about {s1.Payback_yr:.0f} years; batteries do not lower cost, and a high-renewable design cannot meet the 1% reliability limit. Because the hourly profiles and cost inputs are modeled and preliminary, the result demonstrates the workflow and the main trade-offs rather than a verified engineering design for Kotzebue.", align="j")

# ------------------------------------------------------------------ references
h1("References")
for t in ["Alaska Center for Energy and Power (ACEP), University of Alaska Fairbanks. (2026). *Yearly Electrical Generation Capacity by Community* (public_capacity) [Data set]. Alaska Energy Data Gateway. https://akenergygateway.alaska.edu/ (2021 data; accessed November 27, 2026).",
          "Alaska Center for Energy and Power. (2024). *2024 Alaska Electricity Trends Report: An analysis of electricity in Alaska, data years 2011–2021.* https://acep-uaf.github.io/aetr-web-book-2024/ (source lineage of the Alaska Energy Statistics workbooks behind the capacity dataset).",
          "Kotzebue Electric Association. (n.d.). Official website. https://www.kea.coop/ (reports 19,296,540 kWh sold annually; data year not stated; accessed November 27, 2026).",
          "National Renewable Energy Laboratory. (n.d.). *National Solar Radiation Database.* https://nsrdb.nrel.gov/ (candidate source for future hourly irradiance; not used to generate the current results).",
          "National Renewable Energy Laboratory. (n.d.). *Annual Technology Baseline.* https://atb.nrel.gov/ (candidate source for replacing preliminary cost inputs; not used to generate the current results).",
          "U.S. Environmental Protection Agency. (n.d.). *GHG Emission Factors Hub.* https://www.epa.gov/climateleadership/ghg-emission-factors-hub (candidate source for verifying the emissions factor; not used to generate the current results)."]:
    p = para(t, size=11, after=4); p.paragraph_format.left_indent = Inches(0.4); p.paragraph_format.first_line_indent = Inches(-0.4)
h1("Appendix A. Reproducibility and Data Files")
para("The project repository contains the Python model (src/energy_model.py), the modeled hourly input generator and file (src/make_synthetic_data.py, data/), the AEDG capacity file (data/aedg/), scenario and sensitivity outputs (results/), figures (figures/) and this report’s builder (docs/build_report.py). From the repository root: pip install -r requirements.txt; python src/make_synthetic_data.py; python src/energy_model.py (about one minute); python docs/build_report.py. To use measured weather, convert a NASA POWER hourly download with src/prepare_data.py and run the model with --input.", align="j")
h1("Appendix B. Data Integrity Statement")
para("The only Kotzebue data incorporated directly are (1) the AEDG 2021 service-area capacity categories and (2) KEA’s reported annual sales figure used as a demand scale. The 8,760-hour load, irradiance and temperature profiles are generated model inputs parameterized from those sources and typical Arctic conditions. No claim is made that the model uses measured hourly KEA load, wind, solar, battery state of charge or diesel consumption.", align="j")

out = ROOT / "docs" / "ME401_Kotzebue_Final_Report.docx"; doc.save(out)
for old in ("report.html",): (ROOT / "docs" / old).unlink(missing_ok=True)
if shutil.which("soffice"):
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(ROOT / "docs"), str(out)], capture_output=True)
print("built", out)
