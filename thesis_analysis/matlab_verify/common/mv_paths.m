function P = mv_paths()
%MV_PATHS  Input locations of the thesis recomputation (all read only) and the output folder.
%   Originals under C:\BIM-MAS are only read. Run-store data were exported from scratch copies of the
%   stores by export\*.py into data\ (data export only, no calculation).
root = fileparts(fileparts(mfilename('fullpath')));
ev = 'C:\BIM-MAS\thesis_evidence';
P = struct();
P.root = root;
P.data = fullfile(root, 'data');
P.out = fullfile(root, 'out');
P.ev = ev;
% material, removal and scaffolding packages V2.2 (unpacked copies of C:\BIM-MAS\inputs\v2.2\*.zip)
P.materials = fullfile(root, 'data', 'packages_v2.2', 'MAS_Materials_V2.2', 'records.json');
P.scaffold = fullfile(root, 'data', 'packages_v2.2', 'MAS_Scaffolding_V2.2', 'records.json');
P.removal = fullfile(root, 'data', 'packages_v2.2', 'MAS_Removal_Disposal_V2.2', 'rules.json');
% LOD 100 wall model (t11 run, R14 library; values identical to the thesis tables)
P.lod100_details = 'C:\BIM-MAS\_logs\t11_details.json';
P.lod100_assessment = 'C:\BIM-MAS\_logs\t11_assessment.json';
P.lod100_library = 'C:\BIM-MAS-chain\deliver\v2_r14\materials_v2_lean.json';
P.lod100_update = fullfile(ev, 'ew_update_t41');
% residential model
P.res_baseline = fullfile(ev, 'figs_t43', 'assessment_baseline.json');
P.res_variant = fullfile(ev, 'figs_t43', 'B_variant', 'assessment_variant.json');
P.res_slots_baseline = fullfile(root, 'data', 'env_slots_t45_baseline.json');
P.res_slots_variant = fullfile(root, 'data', 'env_slots_t44_variant.json');
P.cashflows = fullfile(ev, 't21', 'lcc_cashflows.json');
P.building_detail = 'C:\BIM-MAS\_logs\t21_building_detail.json';
P.terminal_rows = fullfile(ev, 't21', 'terminal_breakdown_rows.json');
P.scenario_runs = fullfile(ev, 't22_scenarios');
% thermal catalogue built into MAS (data file, identical in t36, t40 and t45)
P.lambda_catalogue = 'C:\BIM-MAS\runs\t45\App\mas\thermal_r1\catalogue.json';
% alternative search
b5 = fullfile(ev, 'convergence_5seeds_10gen');
P.seeds = [42 5 123 579];
P.nsga = {fullfile(ev, 'convergence_seed42', 'nsga2_seed42', 'progress_final.json'), ...
          fullfile(b5, 'seed5', 'nsga2_seed5', 'progress_replay.json'), ...
          fullfile(b5, 'seed123', 'nsga2_seed123', 'progress_replay.json'), ...
          fullfile(b5, 'seed579', 'nsga2_seed579', 'store_extract.json')};
P.rand = {fullfile(ev, 'convergence_seed42', 'random_seed42', 'progress_final.json'), ...
          fullfile(b5, 'seed5', 'random_seed5', 'progress_final.json'), ...
          fullfile(b5, 'seed123', 'random_seed123', 'progress_final.json'), ...
          fullfile(b5, 'seed579', 'random_seed579', 'progress_final.json')};
P.search_store = {fullfile(root, 'data', 'search_store_t36.json'), fullfile(root, 'data', 'search_store_t40.json'), ...
                  fullfile(root, 'data', 'search_store_t45.json')};
P.robustness = fullfile(ev, 'robustness_500-600_limit150');
if ~exist(P.out, 'dir'), mkdir(P.out); end
end
