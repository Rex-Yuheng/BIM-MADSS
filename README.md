# BIM-MADSS

Formerly named BIM-MAS.

> **Frozen version.** The content of this repository was last updated on 1 December 2026 (tag `thesis-2026-12-01`). It is kept unchanged as the system prototype and as the code of the master's thesis. Later updates and further development are published in a separate repository.

**BIM-integrated multi-agent decision support system for sustainability (BIM-MADSS), for material and component options in early building design.**

BIM-MADSS links a Revit model to a library of material options and evaluates design alternatives over a 50-year study period. For every sub-component it reads the actual material and quantity from the model, calculates the life-cycle global warming potential (GWP) and life-cycle cost (LCC), attaches thermal, fire and acoustic evidence, and returns the results to the individual components in the model. An optional NSGA-II search looks for material combinations of one component that lower both GWP and initial installation cost within a thickness limit.

The code accompanies a master's thesis at the Karlsruhe Institute of Technology (KIT). It is published so that the methods and tests in the thesis can be inspected and reproduced.

## Features

* Model connection: Revit 2026 add-in and Dynamo capture graph send a model snapshot (components, layers, material bindings, native quantities) to the local MAS service.
* Six rule-based agents (model and data preparation, environment, economy, social evidence, option search, decision analysis) coordinated by input dependencies. Numerical results come only from deterministic domain tools; no language model is called at run time.
* Life-cycle GWP per material batch (modules A1–A3, B4, C3, C4; module D reported separately) and LCC present value of six cost types (initial supply and installation, replacement, annual maintenance, scaffolding, demolition, waste treatment and disposal).
* GWP reference ranges and colour coding of components in the model, bidirectional navigation between client and Revit.
* Combination search with two search methods, selectable in the optimization set-up (Search method): NSGA-II (pymoo 0.6.2, Ask/Tell, population 64), which runs for a set number of Generations, and uniform random sampling, which runs for a Budget of distinct candidates (batches of 64). Both use the same combination space, thickness limit and MAS evaluation path, and take an optional seed for reproducible runs.
* Thermal check of candidate constructions (U-value according to ISO 6946 and DIN 4108-4), optionally used as a search constraint.

## Repository structure

| Folder | Content |
|---|---|
| `system/` | Installer scripts, MAS back end (`payload/mas`), web client pages, Dynamo graphs. Includes the thermal check (`payload/mas/thermal_r1`) with the U-value search constraint. Version used for the tests of the thesis. |
| `revit_addin/` | Source of the Revit 2026 connection add-in (C#, .NET 8), including the write-back of a selected candidate to the model. |
| `thermal_check/` | MATLAB scripts that recompute U-values and the LCC re-discounting (scenarios and g/d grid) independently, and the tool that builds the thermal-conductivity catalogue from a material package. |
| `thesis_analysis/` | Scripts that recompute the robustness summaries (five NSGA-II seeds, five random-sampling rounds) and the convergence check (NSGA-II up to 10 generations against random sampling with the same budget) from exported run files or a run store. `run_scripts/` holds the PowerShell and Node.js drivers used to start the series in the MAS client and capture screenshots; they were written for the earlier set-up page with one evaluation-limit field. `matlab_verify/` holds the independent MATLAB recomputation of the thesis results (GWP, LCC, scaffolding, colour position, alternative search with four seeds, U values), one script per block. |

## Requirements

* Windows 10 or 11, Autodesk Revit 2026 with Dynamo
* PowerShell 7
* Python 3.13 with the packages in `requirements.txt`
* Node.js 24.16.0 for the client pages
* .NET 8 SDK to build the Revit add-in
* MATLAB R2025b for `thermal_check/` (optional)

## Getting started

1. Install the Python packages: `pip install -r requirements.txt`.
2. Build the Revit add-in in `revit_addin/` with `dotnet build -c Release` and register it in Revit.
3. Run `system/Setup MAS.cmd`. The installer uses `C:\BIM-MAS` as its default folder. It expects the bundled runtimes (embedded Python, Node.js, desktop shell), which are distributed separately and are not part of this repository.
4. Import your material, removal and scaffolding packages in the client, bind them to a project, open the Revit model and start an assessment.

## Data

No source data are included.

* Cost and technical records from SIRADOS are licensed and cannot be published. Material packages have to be built from your own sources with the conversion rules described in the thesis. Rule keys in the code refer to SIRADOS item numbers only.
* The thermal-conductivity catalogue is derived from a material package and is therefore not included. `thermal_check/_tools/build_catalogue.py` rebuilds it.
* Environmental data come from ÖKOBAUDAT (EN 15804+A2) and service lives from the BBSR table, both available from their publishers.
* The BIM models used in the thesis tests are not published.

Scripts that read run outputs expect them in an `evidence/` folder next to the script, or take the path as a parameter.

## Reproducing the thesis results

* Robustness of the combination search: export the run files of the five NSGA-II and five random-sampling runs to `thesis_analysis/evidence/robustness_500-600_limit150/` and run `python thesis_analysis/robust_summary.py` and `python thesis_analysis/robust_random5.py`.
* Convergence check: `thesis_analysis/run_scripts/convergence_sets.ps1` runs, per seed, NSGA-II for up to 10 generations (earlier stop when the hypervolume changes by less than 1 % over 5 generations) and then random sampling with the same number of distinct combinations. `run_extract.py` reads a run directly from the store (read-only), cut at a generation, and `convergence_report.py` draws the hypervolume curves and fronts.
* U-values of the existing construction and the non-dominated candidates: see `thermal_check/matlab/README.md`.

## License

Released under the MIT License, see `LICENSE`. When you use the code, please keep the copyright notice and cite the work.

## Citation

Citation metadata are in `CITATION.cff`. Please also cite the master's thesis that describes the methods and tests.
