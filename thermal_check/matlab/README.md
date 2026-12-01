# Independent thermal verification in MATLAB (BIM-MADSS, formerly BIM-MAS, V2.1)

Independent check of the experimental U-value feature. The scripts have their own implementation of
U = 1/(Rsi + Σd/λ + Rse) (DIN 4108-4:2017-03, DIN EN ISO 6946) and of the GEG limits. They share only data with
MAS: the λ / Ug catalogue and the compositions in the run files. They never start MAS and never write outside
the output folder.

## Run

MATLAB R2020a or later (the scripts are UTF-8 with Chinese figure text). No toolbox is needed.

    matlab -batch "cd('thermal_check\matlab'); thermal_verify"

To run only one part, add `'part','t21'` or `'part','runs'`, for example
`matlab -batch "cd('thermal_check\matlab'); thermal_verify('part','runs')"`.
Part 1 takes under a minute. Part 2 takes a few minutes once all the runs are in.

## Inputs (read only)

| Input | Default path |
|---|---|
| λ / Ug catalogue | ..\..\thermal_extension\payload\mas\thermal_r1\catalogue.json |
| Full-building run t21 | evidence\t21_assessment.json |
| On-device test results | results\ (analysis\A1–A10.json, one folder per run) |

Any path can be changed with a name-value pair: 'catalogue', 't21', 'results', 'out', 'pools'.
Part 2 is skipped (with a note in the log) while the results folder does not exist.

## Outputs, out\

- thermal_verify_log.txt, the console log including the K1–K8 lines.
- t21\ (part 1)
  - component_scenarios.csv: U and verdict for each of the 288 components under 15 value scenarios
    (S0 conservative, S1 favourable, S9 original values only, S2–S8 sensitivity).
  - summary.json: counts per scenario, cross-check with the MAS captures A1/A2/A9, Monte Carlo P5/P50/P95,
    and the design-space shares.
  - fig_thermal_components, fig_thermal_scenarios and fig_thermal_design_space, each as _zh and _en (600 dpi PNG, plus a vector PDF in MATLAB).
- runs\ (part 2)
  - correctness.csv: criteria K1–K8, which must all be 100 %. Failures are listed in the log.
  - analysis_check.csv, candidates.csv, runs.csv, pairs.csv, same_pool.csv, band_scan.csv and alternatives.csv
    (alternative generation test: each maximum U scenario against the thickness-only control, B0/B1/B2/B7, D1/D2/D3/D12).
  - summary.json.
  - fig_same_pool_<pool>, fig_paired_<wall01|wall04|roof01>, fig_alternatives_<wall01|wall04> and fig_seeds, each as _zh and _en (600 dpi PNG, plus a vector PDF in MATLAB).

## External wall 01 against the new-building requirement (separate script)

matlab -batch "cd('thermal_check\matlab'); thermal_wall01_geg"
U of the existing construction and the non-dominated candidates of the limit-150 search (read only from
evidence\progress_final.json), compared with GModG Annex 1 row 1.1
(reference building, external wall 0.28, Section 16) and the minimum R 1.2 of DIN 4108-2:2013-02 (Section 11);
Annex 7 (0.24, existing buildings) for comparison only. Writes out\wall01_geg: wall01_geg_{zh,en}.csv,
wall01_geg_summary.json and fig_wall01_geg_{zh,en}.

## Files

thermal_verify.m (entry), thermal_independent_t21.m (part 1), thermal_compare_runs.m (part 2), thermal_wall01_geg.m, and the helpers
tv_*.m (JSON access, catalogue, layers, U, limits, Pareto, hypervolume, CSV, figure style).
The same scripts also run in GNU Octave 8, which is how they were tested. Chinese figure text needs a
CJK font. MATLAB on Windows uses Microsoft YaHei.


## LCC re-discounting (lcc_rediscount.m)

Independent check of the life-cycle cost scenarios (thesis eq. 3.6, PV = sum of K0 x ((1+g)/(1+d))^t). It reads the saved cash flows of the full-building baseline run (lcc_cashflows.json: cost item, year, amount at year-0 prices, component category) and recomputes the known LCC for the five scenarios, the cost items and life-cycle phases of the baseline, and the g/d grid (g 0-4 %, d 1-5 %, step 0.5 percentage points). Every value is compared with the MAS runs to the cent. Outputs (lcc_grid.csv, lcc_rediscount_result.json, lcc_grid_en/zh.png/.pdf) go to out\.

    matlab -batch "cd('<folder>'); lcc_rediscount('cashflows','<path>\lcc_cashflows.json')"

The cash-flow file is derived from licensed cost data and is not included.
