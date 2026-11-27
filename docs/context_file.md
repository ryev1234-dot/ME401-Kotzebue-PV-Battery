# Context file given to the AI (final model)
Role: implement ONLY what is described; do not add assumptions; ask if unclear; explain each equation in a comment.
Project: ME 401 Track A. Size PV + battery for a remote community (Kotzebue, AK) with existing diesel; lowest LCOE with LPSP <= 1%.
Scenarios: S0 diesel only; S1 diesel + PV; S2 diesel + PV + battery; S3 large PV + battery with diesel capped at 75% of peak.
Rules: 1-hour steps, 8,760 h; one bus, no network losses; no battery degradation; existing diesel capital cost excluded.
Equations: the 19 equations on the WS2 systems map (docs/WS2_Systems_Map.pdf and the report, section 3.1).
Inputs: CSV with columns hour, load_kW, G_Wm2, T_amb_C. If no real data, generate a clearly labeled SYNTHETIC proxy.
Outputs: dispatch weeks, fuel and CO2 bars, LCOE bars, S2 heat map, payback curve, energy sources, sensitivity heat map,
scenario table, final results.
