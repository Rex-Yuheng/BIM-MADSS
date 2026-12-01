# BIM-MADSS

Formerly named BIM-MAS.

> **Frozen version.** The content of this repository was last updated on 1 December 2026 (tag `thesis-2026-12-01`). It is kept unchanged as the system prototype and as the code of the master's thesis. Later updates and further development are published in a separate repository.

**BIM-integrated multi-agent decision support system for sustainability (BIM-MADSS), for material and component options in early building design.**

BIM-MADSS links a Revit model to a library of material options and evaluates design alternatives over a 50-year study period. For every sub-component it reads the actual material and quantity from the model, calculates the life-cycle global warming potential (GWP) and life-cycle cost (LCC), collects socially relevant (SOC) performance evidence (thermal, fire and acoustic declarations), and returns the results to the individual components in the model. An optional search for alternative assemblies with NSGA-II looks for material combinations of one component that lower both GWP and the net initial supply and installation cost within a thickness range.

The code accompanies a master's thesis at the Karlsruhe Institute of Technology (KIT). It is published so that the methods and tests in the thesis can be inspected and reproduced.

## Features

* Model connection: Revit 2026 add-in and Dynamo capture graph send a model snapshot (components, layers, material bindings, native quantities) to the local MAS service.
* Six rule-based agents for model and data preparation, environmental assessment, economic assessment, socially relevant (SOC) performance evidence, alternative exploration and decision analysis, coordinated by their input dependencies. Numerical results come only from deterministic calculation tools. No large language model is used at run time.
* Life-cycle GWP per material batch (modules A1–A3, B4, C3, C4; module D reported separately) and LCC present value of six cost items (initial supply and installation, replacement supply and installation, maintenance, scaffolding, removal, waste treatment and disposal).
* GWP reference ranges and color coding of components in the model, bidirectional component selection between client and Revit.
* Search for alternative assemblies with two search methods, selectable in the optimization set-up (Search method): NSGA-II (pymoo 0.6.2, Ask/Tell, population 64), which runs for a set number of Generations, and uniform random sampling, which runs for a Budget of distinct candidates (batches of 64). Both use the same combination space, thickness range and evaluation path, and take an optional seed for reproducible runs.
* Experimental thermal check of candidate constructions (U-value according to ISO 6946 and DIN 4108-4), optionally used as a search constraint.

## Repository structure

| Folder | Content |
|---|---|
| `system/` | Installer scripts, MAS back end (`payload/mas`), web client pages, Dynamo graphs. Includes the thermal check (`payload/mas/thermal_r1`) with the U-value search constraint. Version used for the tests of the thesis. |
| `revit_addin/` | Source of the Revit 2026 connection add-in (C#, .NET 8), including the write-back of a selected candidate to the model. |
| `samples/` | Format guide for the three data packages and the Revit material library, and the tools that build a Revit material library and test model from a material package. The synthetic sample files themselves are attached to the release. |
| `thermal_check/` | MATLAB scripts that recompute U-values and the LCC re-discounting (scenarios and g/d grid) independently, and the tool that builds the thermal-conductivity catalogue from a material package. |
| `thesis_analysis/` | Scripts that recompute the robustness summaries (five NSGA-II seeds, five random-sampling rounds) and the convergence check (NSGA-II up to 10 generations against random sampling with the same budget) from exported run files or a run store. `run_scripts/` holds the PowerShell and Node.js drivers used to start the series in the MAS client and capture screenshots; they were written for the earlier set-up page with one evaluation-limit field. `matlab_verify/` holds the independent MATLAB recomputation of the thesis results (GWP, LCC, scaffolding, color position, search for alternative assemblies with four seeds, U values), one script per block. |

## Requirements

* Windows 10 or 11, Autodesk Revit 2026 with Dynamo
* PowerShell 7
* Python 3.13 with the packages in `requirements.txt`
* Node.js 24.16.0 for the client pages
* .NET 8 SDK to build the Revit add-in
* MATLAB R2025b for `thermal_check/` (optional)

## Getting started

The release `thesis-2026-12-01` provides a ready installer (`BIM-MADSS_Setup.zip`) with the bundled runtimes and the Revit add-in, and a sample zip with synthetic data packages and Revit files.

1. Unpack the installer to a short folder such as `C:\BIM-MADSS_Setup` and run `Setup MAS.cmd`. Some bundled paths are long, so a deep folder can exceed the Windows path limit of 260 characters unless long paths are enabled. The default install folder is `%LOCALAPPDATA%\MAS`.
2. Close Revit and run `revit_addin\Install-RevitAddin.ps1` from the installer zip with PowerShell 7. Then open a Revit model and run the installed MAS graph in Dynamo once. The MAS client opens.
3. Load a material, a removal and disposal and a scaffolding package in step 1 of the client, then follow steps 2 to 4 and start an assessment.
4. For another scenario (other economic rates, another model or a design variant), use **Open or create project…** at the top of Project & Data. One installation holds several projects, each with its own settings, model and saved results. Switching takes one to two minutes and needs no reinstall. Imported data packages stay in the shared library and are loaded into the new project in step 1.

`samples/README.md` walks through a full run with the synthetic samples and describes how to convert your own data into the three package formats and into a Revit material library.

To build from source instead, install the Python packages (`pip install -r requirements.txt`), build the add-in in `revit_addin/` with `dotnet build -c Release`, and run `system/Setup MAS.cmd`. The bundled runtimes (embedded Python, Node.js, desktop shell) are only in the installer zip.

## Data

No source data are included. The installer is an empty shell, and the samples contain invented values only.

* Cost and technical records from SIRADOS are licensed and cannot be published. Material packages have to be built from your own sources with the conversion rules described in the thesis. Rule keys in the code refer to SIRADOS item numbers only.
* The thermal-conductivity catalogue is derived from a material package and is therefore not included. `thermal_check/_tools/build_catalogue.py` rebuilds it.
* Environmental data come from ÖKOBAUDAT (EN 15804+A2) and service lives from the BBSR table, both available from their publishers.
* The BIM models used in the thesis tests are not published.

Scripts that read run outputs expect them in an `evidence/` folder next to the script, or take the path as a parameter.

## Reproducing the thesis results

* Robustness of the search for alternative assemblies: export the run files of the five NSGA-II and five random-sampling runs to `thesis_analysis/evidence/robustness_500-600_limit150/` and run `python thesis_analysis/robust_summary.py` and `python thesis_analysis/robust_random5.py`.
* Convergence check: `thesis_analysis/run_scripts/convergence_sets.ps1` runs, per seed, NSGA-II for up to 10 generations (earlier stop when the hypervolume changes by less than 1 % over 5 generations) and then random sampling with the same number of distinct combinations. `run_extract.py` reads a run directly from the store (read-only), cut at a generation, and `convergence_report.py` draws the hypervolume curves and fronts.
* U-values of the existing construction and the non-dominated candidates: see `thermal_check/matlab/README.md`.

## License

Released under the MIT License, see `LICENSE`. When you use the code, please keep the copyright notice and cite the work.

## Citation

Citation metadata are in `CITATION.cff`. Please also cite the master's thesis that describes the methods and tests.
