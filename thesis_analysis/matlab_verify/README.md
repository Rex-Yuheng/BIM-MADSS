# Independent MATLAB recomputation of the thesis results

These scripts recompute, independently of the MAS calculation code, the numbers reported in the thesis. Each script checks one block only. They use base MATLAB (R2025b) only, with no toolboxes.

| Script | Block | Thesis | Method |
| --- | --- | --- | --- |
| `check_gwp_lod100.m` | GWP of the four walls of the LOD 100 wall model | 5.2.1, tables 22, 23, 43; 5.2.4 | Revit native layer volume or area × library factor (A1–A3 plus declared C3/C4) × (1 + N), N = max(0, ⌈50/L⌉ − 1) (eq. 3.1–3.4, EN 15978, QNG v1.4) |
| `check_gwp_residential.m` | GWP of the residential model, 288 components and 573 positions, baseline and multi-material variant | 5.3.1, 5.3.3 table 27, 5.5 table 33, A.9 | Same rule for every position from material package V2.2 (fixed RC recipes as the sum of constituents); component, category and building sums; module split |
| `check_lcc_scaffold.m` | Scaffolding work packages | 5.3.2 table 26 | K = A (p_setup + w p_rent + p_remove), PV as eq. 3.6 (eq. 3.10a–c) |
| `check_color_position.m` | GWP colour position and colour | 5.3.3, eq. 3.13c/d | p = (GWP − L)/(H − L), two-segment linear green–yellow–red interpolation per RGB channel |
| `check_lcc_discounting.m` | LCC scenarios and g/d grid | 5.3.4 table 28, figure 20, A.10 | PV = K0 (1+g)^t/(1+d)^t over the 29,967 saved cash flows (eq. 3.6, BNB 2.1.1); cost items and phases (eq. 3.7) |
| `check_lcc_items.m` | Annual maintenance, terminal demolition, glazing | 3.4.8, 5.3.2 table 25 | B0 = C_I + C_G,con, K = α B0 (eq. 3.11); quantity × unit price per removal line |
| `check_search_results.m` | Alternative search, seeds 42, 5, 123 and 579 | 4.4, 5.4 tables 29–31, A.7 | Pairwise non-dominated set, 2-D hypervolume with the fixed and the existing-construction reference point, reference point rebuilt from the preliminary series, counts, ratios, Spearman rank correlation |
| `check_search_convergence.m` | NSGA-II convergence per generation | 4.4, 5.4.1, 5.4.3 | Generations rebuilt from the run store, hypervolume per generation, stop rule (HV change < 1 % over 5 generations) |
| `check_uvalue_iso6946.m` | U values of the wall-01 candidates | 5.4.1 table 30, A.5, A.7 | U = 1/(Rsi + Σ d/λ + Rse) (ISO 6946:2017), minimum R 1.2 / 1.75 (DIN 4108-2:2013-02), U ≤ 0.28 (GModG annex 1) |
| `run_all.m` | Runs all checks | | Writes `out/summary.csv` |

`common/` holds the shared helpers (hypervolume, non-dominated filter, Spearman with average ranks, comparison and output). `export/` holds two Python scripts that only extract data from a copy of a run store into JSON; they do no calculation.

## Running

```
matlab -batch "cd('thesis_analysis/matlab_verify'); run_all"
```

Input locations are set in `common/mv_paths.m` (run outputs under `C:\BIM-MAS\thesis_evidence`, unpacked data packages and store exports under `data/`). The data packages and run outputs are not part of this repository (see the data section of the main README).

Each script writes `out/<script>/<script>_rows.csv`: item, thesis value, MATLAB value, difference, status. A value matches when the MATLAB value rounded to the printed decimals equals the thesis value. Internal checks against the saved system results use 1E-6 kg or EUR; the actual differences are below 1E-9.

## Result (thesis version s505)

All checked values match except seven small differences (four sums of rounded values, one percentage rounded down instead of up, one front span taken from rounded end values, and one statement about the generation in which NSGA-II first exceeds random sampling). Cost values (LCC items, scaffolding, candidate costs) are not shipped as expected values: they come from commercial price data that cannot be published. Those rows report the value computed from your own data packages with status "new".
