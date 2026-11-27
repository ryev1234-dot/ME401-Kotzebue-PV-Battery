# AI Documentation: ME 401 Main Project (Track A, Kotzebue PV + Battery + Diesel)

> NOTE: This is a complete draft written in plain Markdown. The course asks for AI use to be logged in the provided template/UI.
> Copy the entries below into that template, and edit anything that does not match what you actually did.
> Items marked [STUDENT TO CONFIRM] must be filled in by you, not by the AI.

## 1. Tool and models
- Tool: Claude (Anthropic) in the Claude app, Sonnet-class model, with code execution in a sandbox workspace.
- Used for: planning documents, systems map layout, pseudocode formatting, Python code generation, report drafting and formatting.

## 2. Log of AI use
| # | Task | What I gave the AI | What the AI produced | What I did with it |
|---|---|---|---|---|
| 1 | Project topic and description | Project document, chose Track A | Short topic, question and project description | [STUDENT TO CONFIRM] edited to fit my project |
| 2 | WS1 planning worksheet | Worksheet text, course deadlines | Step list, hour estimates, due dates, challenges and mitigations; calendar (.ics) file | [STUDENT TO CONFIRM] checked dates; added my calendar screenshot |
| 3 | WS2 systems map | Week 10 slides, my project scope | Inputs/outputs list, equations (Eq. 1-19) and an editable slide layout | [STUDENT TO CONFIRM] reviewed and annotated the map (annotated PDF) |
| 4 | WS3 pseudocode | Systems map, example pseudocode | Pseudocode structure and a PRINT results block | [STUDENT TO CONFIRM] hand-wrote my pseudocode |
| 5 | WS4 context file and code | Systems map, equations, pseudocode | Context file (`docs/context_file.md`) and first Python model | [STUDENT TO CONFIRM] ran the code and checked outputs |
| 6 | Final model | My Kotzebue model (`energy_model.py`) and draft report | Fixed and extended model: shared sizing grids, wider sweeps, removed duplicate sensitivity code, new figures, synthetic-data generator, real-data converter | [STUDENT TO CONFIRM] reviewed changes |
| 7 | Real data context | I downloaded the AEDG capacity dataset (zip) and gave it to the AI | The AI read it, extracted Kotzebue capacity (diesel 11.8 MW, wind 3.3 MW, solar 0.8 MW, storage 1.2 MW), and added it to the report with its limits | [STUDENT TO CONFIRM] downloaded the file myself |
| 8 | Final report | Project document, results files | Report text, tables and Times New Roman Word/PDF layout generated from the results files (`docs/build_report.py`); revised to describe the hourly inputs as modeled inputs parameterized from KEA and AEDG, with an explicit statement that they are not measured records | [STUDENT TO CONFIRM] read and edited |

## 3. Example prompt style (from this project)
"Implement only the battery and diesel dispatch from my systems map and pseudocode. Use these equations and parameters. Do not add assumptions that are not listed."
Context file: `docs/context_file.md` (role, scenarios, model rules, equations, parameters, output requirements).

## 4. What the AI got wrong or I had to correct
- A draft report text claimed battery power cost was not included in capital cost, but the code does include it ($775/kW); the final report states what the code does.
- The earlier draft's sensitivity text (diesel $3/$5/$7, battery $250/$450/$700) did not match its figure; the final version uses one 3 x 3 sweep (70%/100%/130% of base) described consistently.
- The first draft's sizing grids put the best designs at the grid edge; grids were widened and shared between the model and the heat map.
- The first synthetic dataset had unrealistically low annual sunlight (about 600 kWh/m2); it was retuned to about 900 kWh/m2 for a 67 N site.
- The earlier draft's high-renewable scenario (S3) appeared feasible on different synthetic data; with the final synthetic data S3 is infeasible (min LPSP 1.54%), and the report says so rather than forcing a result.
- [STUDENT TO CONFIRM] any other errors you found.

## 5. Verification done by the students
[STUDENT TO CONFIRM each item before submitting]
- [ ] I can explain every equation (Eq. 1-19) and where it appears in `src/energy_model.py`.
- [ ] I reran `python src/energy_model.py` and got the numbers shown in the report.
- [ ] I checked the energy balance for at least one hour by hand (load = PV used + battery discharge + diesel + unmet).
- [ ] I understand why the data are synthetic and what real data would change.
- [ ] I replaced or justified the preliminary cost inputs (PV, battery, diesel price) with cited sources, or stated them as assumptions.

## 6. Honest limits of the AI-assisted work
- All hourly data are synthetic; no measured Kotzebue data were used.
- Cost inputs, the diesel fuel curve and the CO2 factor are typical/preliminary values, not independently sourced.
- Web addresses in the references should be checked by the authors.
