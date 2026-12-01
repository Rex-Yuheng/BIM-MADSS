function R = thermal_compare_runs(catalogueFile, resultsDir, outDir, pools)
%THERMAL_COMPARE_RUNS  Independent check and comparison of the on-device thermal test series (MATLAB edition of
%   thermal_compare.py). Own U implementation and GEG limits; only the lambda / Ug catalogue is shared with MAS.
%   resultsDir = thermal\tests\results (analysis\A*.json captures and one folder per optimization run with
%   progress_final.json, run_view.json, meta.json). pools: e.g. 'P01:0.24,0.15,0.11;P04:0.24,0.20,0.15'.
%   Criteria (must all be 100 %):
%     K1 analysis U and verdict equal the independent result      K2 a scenario switch changes only supplemented values
%     K3 every usable candidate meets the limit (independent U)   K4 every excluded candidate: MAS U = independent U > limit
%     K5 every candidate without U is not computable independently K6 same limit and scenario, same classification
%     K7 saved settings equal the intended settings               K8 repeat and control runs reproduce exactly
%   Writes analysis_check.csv, candidates.csv, runs.csv, pairs.csv, same_pool.csv, band_scan.csv, correctness.csv,
%   summary.json, alternatives.csv and figures fig_same_pool_<pool>_{zh,en}.png, fig_paired_<group>_{zh,en}.png,
%   fig_alternatives_<wall01|wall04>_{zh,en}.png, fig_seeds_{zh,en}.png.
if nargin < 4 || isempty(pools), pools = 'P01:0.24,0.15,0.11;P04:0.24,0.20,0.15'; end
if ~exist(outDir, 'dir'), mkdir(outDir); end
CAT = tv_catalogue(catalogueFile);
TOL = 1e-12;                 % double precision against MAS's 34-digit decimals
SCEN = {'conservative', 'favourable', 'original_only'};
GROUPS = struct('name', {'wall01', 'wall04', 'roof01'}, 'control', {'B0', 'D1', 'R0'}, ...
    'sets', {{{'B1', 'B2', 'B5'}, {'B3', 'B4', 'B6'}, {'B9', 'B10', ''}}, {{'D2', 'D3', 'D10'}, {'D4', 'D5', 'D11'}}, {{'R1', 'R2', 'R3'}}});
SEEDS = {42, 'D4', 'D5'; 7, 'D6', 'D7'; 2026, 'D8', 'D9'};
REPEAT = {'B3', 'B12'};
% alternative generation test (thesis 4.4.3): same component and search set-up, thickness constraint only (control)
% against added maximum U scenarios (GEG Anlage 7 conservative / favourable end, GEG Anlage 1 reference value)
ALT = struct('name', {'wall01', 'wall04'}, 'runs', {{'B0', 'B1', 'B2', 'B7'}, {'D1', 'D2', 'D3', 'D12'}});
K = struct('n', num2cell(zeros(1, 8)), 'ok', num2cell(zeros(1, 8))); FAIL = cell(1, 8);
    function check(k, ok, detail)
        K(k).n = K(k).n + 1; K(k).ok = K(k).ok + logical(ok);
        if ~ok && numel(FAIL{k}) < 20, FAIL{k}{end + 1} = detail; end
    end

% ------------------------------------------------------------------ A: analysis captures
arows = {}; byCase = struct();
adir = fullfile(resultsDir, 'analysis');
files = dir(fullfile(adir, 'A*.json'));
for f = reshape(files, 1, [])
    cap = jsondecode(fileread(fullfile(adir, f.name))); [~, cs] = fileparts(f.name);
    if isfield(cap, 'error') && ~isempty(cap.error), check(7, false, [f.name ': ' cap.error]); continue, end
    byCase.(cs) = cap; s = cap.settings; res = containers.Map();
    for r = tv_cells(cap.results), res(r{1}.id) = r{1}; end
    comps = tv_cells(cap.components);
    check(7, length(res) == numel(comps), sprintf('%s: %d results for %d components', cs, length(res), numel(comps)));
    for c = comps
        c = c{1}; b = s.boundary.(c.category);
        [pids, mm] = rows_of(c.layers);
        L = tv_layers(CAT, pids, mm, s.scenario);
        u = tv_u(c.category, L, b); lim = tv_limit(s.preset, tv_get(s, 'custom', ''), c.category, b, L); mine = tv_verdict(u, lim);
        mu = NaN; ml = NaN; mas = 'not_computable';
        if isKey(res, c.id)
            r = res(c.id); ml = tv_num(tv_get(r, 'limit.u_max_W_m2K'));
            if strcmp(r.status, 'available')
                mu = tv_num(r.result.U);
                if isnan(ml), mas = 'no_requirement'; elseif r.limit.passes, mas = 'meets'; else, mas = 'above'; end
            end
            if ~isempty(tv_get(r, 'value_scenario')), check(7, strcmp(r.value_scenario, s.scenario), sprintf('%s %s: result scenario %s', cs, c.name, r.value_scenario)); end
        end
        du = abs(mu - u);
        border = ~isnan(u) && ~isnan(lim) && abs(u - lim) <= TOL;     % verdict at the limit decided by MAS's exact value
        ok = (strcmp(mine, mas) || border) && isnan(u) == isnan(mu) && (isnan(du) || du <= TOL) && (isequaln(ml, lim) || abs(ml - lim) <= TOL);
        check(1, ok, sprintf('%s %s: MAS %s %.17g limit %g, independent %s %.17g limit %g', cs, c.name, mas, mu, ml, mine, u, lim));
        arows(end + 1, :) = {cs, s.preset, tv_get(s, 'custom', ''), s.scenario, c.name, c.category, b, mu, u, du, ml, lim, mas, mine, ok}; %#ok<AGROW>
    end
end
if ~isempty(arows)
    tv_csv(fullfile(outDir, 'analysis_check.csv'), {'case', 'preset', 'custom', 'scenario', 'component', 'category', 'boundary', 'U_MAS', 'U_independent', ...
        'abs_diff', 'limit_MAS', 'limit_independent', 'verdict_MAS', 'verdict_independent', 'agree'}, arows);
end
% K2: only supplemented values move between the scenario captures
for pr = {'A1', 'A2'; 'A3', 'A4'; 'A5', 'A6'; 'A1', 'A9'; 'A5', 'A10'}'
    if ~isfield(byCase, pr{1}) || ~isfield(byCase, pr{2}), continue, end
    rb = containers.Map(); for r = tv_cells(byCase.(pr{2}).results), rb(r{1}.id) = r{1}; end
    only = strcmp(byCase.(pr{2}).settings.scenario, 'original_only');
    for r = tv_cells(byCase.(pr{1}).results)
        x = r{1}; if ~isKey(rb, x.id), continue, end
        la = tv_cells(tv_get(x, 'input_layers', {})); lb = tv_cells(tv_get(rb(x.id), 'input_layers', {}));
        for j = 1:min(numel(la), numel(lb))
            a = la{j}; b = lb{j}; tag = sprintf('%s/%s %s %s', pr{1}, pr{2}, x.id, tv_get(a, 'permanent_id', ''));
            if strcmp(a.status, 'original')
                check(2, isequal(tv_get(a, 'value'), tv_get(b, 'value')) && strcmp(b.status, 'original'), tag);
            elseif strcmp(a.status, 'supplemented')
                if only
                    check(2, any(strcmp(b.status, {'not_counted', 'unavailable'})) && isempty(tv_get(b, 'value')), [tag ' not counted']);
                else
                    fv = tv_get(b, 'favourable_value'); if isempty(fv), fv = tv_get(b, 'conservative_value'); end
                    check(2, isequal(tv_get(a, 'value'), tv_get(a, 'conservative_value')) && isequal(tv_get(b, 'value'), fv), [tag ' supplemented values']);
                end
            end
        end
    end
end

% ------------------------------------------------------------------ B / D: optimization runs
runs = struct(); d = dir(resultsDir);
for x = reshape(d([d.isdir]), 1, [])
    p = fullfile(resultsDir, x.name);
    if any(strcmp(x.name, {'.', '..', 'analysis', 'compare', 'compare_matlab', 'negative'})) || ~exist(fullfile(p, 'progress_final.json'), 'file'), continue, end
    run.id = x.name; run.prog = jsondecode(fileread(fullfile(p, 'progress_final.json')));
    run.view = []; if exist(fullfile(p, 'run_view.json'), 'file'), run.view = jsondecode(fileread(fullfile(p, 'run_view.json'))); end
    run.meta = struct('plan', struct('id', x.name, 'umax_preset', 'none')); if exist(fullfile(p, 'meta.json'), 'file'), run.meta = jsondecode(fileread(fullfile(p, 'meta.json'))); end
    runs.(matlab.lang.makeValidName(x.name)) = run;
end
rid = fieldnames(runs);
crow = {}; poolU = containers.Map(); classes = containers.Map();
for q = 1:numel(rid)
    run = runs.(rid{q}); prog = run.prog; plan = tv_get(run.meta, 'plan', struct());
    tl = tv_get(run.view, 'original_command.thermal_limit'); if isempty(tl), tl = tv_get(prog, 'original_command.thermal_limit'); end
    sc = 'conservative'; if ~isempty(tl) && ~isempty(tv_get(tl, 'value_scenario')), sc = tl.value_scenario; end
    if ~strcmp(tv_get(plan, 'umax_preset', 'none'), 'none') || ~isempty(tl)
        check(7, ~isempty(tl) && strcmp(tl.u_max_W_m2K, num2str_plan(tv_get(plan, 'umax_value', ''))) && strcmp(sc, tv_get(plan, 'scenario', 'conservative')), ...
            sprintf('%s: saved thermal limit vs plan', run.id));
    end
    if ~isempty(tv_get(plan, 'seed')) && ~isempty(run.view), check(7, isequal(tv_get(run.view, 'seed'), plan.seed), sprintf('%s: saved seed', run.id)); end
    cat = tv_get(prog, 'component_category', 'external_wall'); b = 'exterior_air'; if ~isempty(tl), b = tl.boundary; end
    lim = NaN; if ~isempty(tl), lim = tv_num(tl.u_max_W_m2K); end
    usable = containers.Map(); obj = containers.Map();
    for p = tv_cells(tv_get(prog, 'points', {}))
        pp = p{1}; o = tv_get(pp, 'objectives_per_m2_be'); if isempty(o), continue, end
        usable(pp.candidate_key) = pp; obj(pp.candidate_key) = reshape(double(o), 1, 2);
    end
    cands = tv_cells(tv_get(run.view, 'evaluated_candidates', {})); if isempty(cands), cands = values(usable); end
    order = cell(1, numel(cands));
    for i = 1:numel(cands)
        c = cands{i}; key = c.candidate_key; order{i} = key;
        comp = tv_get(c, 'composition_by_functional_slot', {}); if isempty(comp) && isKey(usable, key), comp = tv_get(usable(key), 'composition_by_functional_slot', {}); end
        [pids, mm] = rows_of(comp);
        u3 = nan(1, 3);
        if ~isempty(pids), for k = 1:3, u3(k) = tv_u(cat, tv_layers(CAT, pids, mm, SCEN{k}), b); end, end
        rs = tv_cells(tv_get(c, 'reasons', {})); ts = tv_get(c, 'thermal_screen');
        if isKey(usable, key), cls = 'usable';
        elseif any(strcmp(rs, 'COMPONENT_U_ABOVE_LIMIT')), cls = 'thermal_above';
        elseif any(strcmp(rs, 'THERMAL_VALUE_UNAVAILABLE')), cls = 'thermal_unavailable';
        elseif any(strcmp(rs, 'COMPONENT_TOTAL_THICKNESS_OUTSIDE_BOUNDS')), cls = 'thickness_outside';
        else, cls = ['other:' strjoin(sort(rs), ',')];
        end
        ur = u3(strcmp(SCEN, sc));
        if ~isempty(tl) && ~isempty(pids)
            if strcmp(cls, 'usable'), check(3, ~isnan(ur) && ur <= lim + TOL, sprintf('%s %s: usable with independent U %.17g', run.id, key(1:12), ur)); end
            if strcmp(cls, 'thermal_above')
                mu = tv_num(tv_get(ts, 'U_W_m2K')); tsc = tv_get(ts, 'value_scenario', 'conservative');
                check(4, ~isempty(ts) && abs(mu - ur) <= TOL && ur > lim - TOL && strcmp(tsc, sc), sprintf('%s %s: excluded with MAS U %.17g, independent %.17g', run.id, key(1:12), mu, ur));
            end
            if strcmp(cls, 'thermal_unavailable'), check(5, isnan(ur), sprintf('%s %s: unavailable in MAS but independent U %.17g', run.id, key(1:12), ur)); end
            if any(strcmp(cls, {'usable', 'thermal_above', 'thermal_unavailable'}))
                ck = sprintf('%s|%s|%s|%s|%s', tl.u_max_W_m2K, sc, cat, b, key);
                if isKey(classes, ck), classes(ck) = unique([classes(ck), {cls}]); else, classes(ck) = {cls}; end
            end
        end
        if strcmp(cls, 'usable') && ~isempty(pids), poolU(key) = u3; end
        o = [NaN NaN]; if isKey(obj, key), o = obj(key); end
        crow(end + 1, :) = {run.id, i - 1, key, cls, tv_get(c, 'registered_total_thickness_mm', ''), u3(1), u3(2), u3(3), tv_get(ts, 'U_W_m2K', ''), o(1), o(2)}; %#ok<AGROW>
    end
    run.usable = obj; run.limit = tl; run.scenario = sc; run.order = order; run.category = cat;
    runs.(rid{q}) = run;
end
for ck = keys(classes), check(6, numel(classes(ck{1})) == 1, ck{1}); end
if ~isempty(crow)
    tv_csv(fullfile(outDir, 'candidates.csv'), {'run', 'order', 'candidate_key', 'class', 'registered_total_mm', 'U_conservative', 'U_favourable', 'U_original_only', ...
        'U_MAS_screen', 'gwp_per_m2', 'cost_per_m2'}, crow);
end

% ------------------------------------------------------------------ Pareto, hypervolume per run
allO = zeros(0, 2);
for q = 1:numel(rid), v = values(runs.(rid{q}).usable); if ~isempty(v), allO = [allO; vertcat(v{:})]; end, end %#ok<AGROW>
if isempty(allO), ideal = [0 0]; nadir = [1 1]; else, ideal = min(allO, [], 1); nadir = max(allO, [], 1); end
rrow = {}; fronts = struct();
for q = 1:numel(rid)
    run = runs.(rid{q}); kk = keys(run.usable); P = zeros(0, 2); if ~isempty(kk), v = values(run.usable); P = vertcat(v{:}); end
    f = tv_pareto(P); fk = kk(f); fronts.(rid{q}) = fk;
    us = []; si = find(strcmp(SCEN, run.scenario));
    for k = fk, if isKey(poolU, k{1}), x = poolU(k{1}); us(end + 1) = x(si); end, end %#ok<AGROW>
    us = us(~isnan(us)); plan = tv_get(run.meta, 'plan', struct());
    cnt = tv_get(run.prog, 'counts', struct()); rs = tv_get(run.prog, 'reasons', struct()); el = tv_num(tv_get(run.meta, 'elapsed_s'));
    umax = ''; scn = ''; if ~isempty(run.limit), umax = run.limit.u_max_W_m2K; scn = run.scenario; end
    seed = tv_get(run.view, 'seed', tv_get(plan, 'seed', 42));
    rrow(end + 1, :) = {run.id, tv_get(plan, 'label', ''), umax, scn, seed, tv_get(run.prog, 'status', ''), tv_num(tv_get(cnt, 'proposals')), ...
        tv_num(tv_get(rs, 'COMPONENT_TOTAL_THICKNESS_OUTSIDE_BOUNDS', 0)), tv_num(tv_get(rs, 'COMPONENT_U_ABOVE_LIMIT', 0)), tv_num(tv_get(rs, 'THERMAL_VALUE_UNAVAILABLE', 0)), ...
        size(P, 1), tv_num(tv_get(run.prog, 'generations_completed')), el, el / max(1, size(P, 1)), sum(f), min_or_nan(P, 1), min_or_nan(P, 2), ...
        tv_hv(P(f, :), ideal, nadir), min_or_nan(us(:), 1), max_or_nan(us(:))}; %#ok<AGROW>
end
rhead = {'run', 'label', 'u_max', 'scenario', 'seed', 'status', 'proposals', 'thickness_outside', 'thermal_above', 'thermal_unavailable', 'usable', 'generations', ...
    'elapsed_s', 's_per_usable', 'pareto_size', 'min_gwp_per_m2', 'min_cost_per_m2', 'hypervolume_norm', 'pareto_U_min', 'pareto_U_max'};
if ~isempty(rrow), tv_csv(fullfile(outDir, 'runs.csv'), rhead, rrow); end

% alternative generation test: what each maximum U scenario keeps of the thickness-only search
arow = {};
for g = ALT
    c0 = g.runs{1}; if ~isfield(runs, c0), continue, end
    for q = 1:numel(g.runs)
        r = g.runs{q}; if ~isfield(runs, r), continue, end
        i = find(strcmp(rrow(:, 1), r), 1); f0 = fronts.(c0); f1 = fronts.(r);
        sh = numel(intersect(f0, f1)); un = numel(union(f0, f1));
        arow(end + 1, :) = {g.name, r, rrow{i, 2}, rrow{i, 3}, rrow{i, 4}, rrow{i, 7}, rrow{i, 9}, rrow{i, 11}, rrow{i, 15}, sh, sh / max(1, un), ...
            double(sh == un), rrow{i, 16}, rrow{i, 17}, rrow{i, 18}, rrow{i, 19}, rrow{i, 20}}; %#ok<AGROW>
    end
end
if ~isempty(arow)
    tv_csv(fullfile(outDir, 'alternatives.csv'), {'component', 'run', 'label', 'u_max', 'scenario', 'proposals', 'thermal_above', 'usable', 'pareto_size', ...
        'pareto_shared_with_control', 'pareto_jaccard_with_control', 'pareto_identical_to_control', 'min_gwp_per_m2', 'min_cost_per_m2', 'hypervolume_norm', ...
        'pareto_U_min', 'pareto_U_max'}, arow);
end

% paired runs: Jaccard of the Pareto sets and the first proposal where the two searches part
PAIRS = {};
for g = GROUPS
    for t = g.sets
        t = t{1}; t = t(~cellfun(@isempty, t));
        for i = 1:numel(t), for j = i + 1:numel(t), PAIRS(end + 1, :) = {t{i}, t{j}}; end, end %#ok<AGROW>
        for i = 1:numel(t), PAIRS(end + 1, :) = {g.control, t{i}}; end %#ok<AGROW>
    end
end
for s = 2:size(SEEDS, 1), PAIRS(end + 1, :) = SEEDS(s, 2:3); end %#ok<AGROW>
PAIRS(end + 1, :) = REPEAT;
prow = {};
for p = 1:size(PAIRS, 1)
    a = matlab.lang.makeValidName(PAIRS{p, 1}); b = matlab.lang.makeValidName(PAIRS{p, 2});
    if ~isfield(runs, a) || ~isfield(runs, b), continue, end
    fa = fronts.(a); fb = fronts.(b); inter = intersect(fa, fb); uni = union(fa, fb);
    oa = runs.(a).order; ob = runs.(b).order; m = min(numel(oa), numel(ob));
    first = find(~strcmp(oa(1:m), ob(1:m)), 1) - 1; if isempty(first) && numel(oa) ~= numel(ob), first = m; end
    jac = NaN; if ~isempty(uni), jac = numel(inter) / numel(uni); end
    prow(end + 1, :) = {[PAIRS{p, 1} '/' PAIRS{p, 2}], jac, numel(inter), first, isempty(first)}; %#ok<AGROW>
    if strcmp(PAIRS{p, 1}, REPEAT{1}) && strcmp(PAIRS{p, 2}, REPEAT{2})
        check(8, isempty(first) && same_objectives(runs.(a).usable, runs.(b).usable), sprintf('%s differs from %s', PAIRS{p, 2}, PAIRS{p, 1}));
    end
end
if ~isempty(prow), tv_csv(fullfile(outDir, 'pairs.csv'), {'pair', 'pareto_jaccard', 'pareto_shared', 'first_divergent_proposal', 'identical_sequence'}, prow); end
if isfield(runs, 'B0') && isfield(runs, 'V2_limit150')
    check(8, same_objectives(runs.B0.usable, runs.V2_limit150.usable), 'B0 vs V2 evidence run limit150');
end

% ------------------------------------------------------------------ same candidate pool, three value scenarios
srow = {}; brow = {}; poolPts = struct();
for pl = strsplit(pools, ';')
    pp = strsplit(pl{1}, ':'); if numel(pp) < 2, continue, end
    pid = matlab.lang.makeValidName(pp{1}); lims = str2double(strsplit(pp{2}, ','));
    if ~isfield(runs, pid) || ~isempty(runs.(pid).limit), continue, end
    kk = keys(runs.(pid).usable); kk = kk(cellfun(@(k) isKey(poolU, k) && ~isnan(first_of(poolU(k))), kk));
    if isempty(kk), continue, end
    P = cell2mat(cellfun(@(k) runs.(pid).usable(k), kk(:), 'UniformOutput', false)); UU = cell2mat(cellfun(@(k) poolU(k), kk(:), 'UniformOutput', false));
    poolPts.(pid) = struct('P', P, 'U', UU, 'lims', lims, 'name', pp{1});
    base = tv_pareto(P);
    for lim = lims
        F = UU <= lim;               % NaN compares false: not computable never meets
        fr = cell(1, 3); for k = 1:3, fr{k} = false(size(F, 1), 1); if any(F(:, k)), ix = find(F(:, k)); fr{k}(ix(tv_pareto(P(ix, :)))) = true; end, end
        band = F(:, 2) & ~F(:, 1);
        jac = @(x, y) ifelse(any(x | y), sum(x & y) / sum(x | y), NaN);
        srow(end + 1, :) = {pp{1}, lim, size(P, 1), sum(F(:, 1)), sum(F(:, 2)), sum(F(:, 3)), sum(band), sum(fr{1}), sum(fr{2}), sum(fr{3}), ...
            jac(fr{1}, fr{2}), jac(fr{1}, fr{3}), sum(band & fr{2}), tv_hv(P(fr{1}, :), ideal, nadir), tv_hv(P(fr{2}, :), ideal, nadir), tv_hv(P(fr{3}, :), ideal, nadir), ...
            tv_hv(P(base, :), ideal, nadir), min_or_nan(P(F(:, 1), :), 1), min_or_nan(P(F(:, 2), :), 1), min_or_nan(P(F(:, 3), :), 1), ...
            min_or_nan(P(F(:, 1), :), 2), min_or_nan(P(F(:, 2), :), 2), min_or_nan(P(F(:, 3), :), 2)}; %#ok<AGROW>
    end
    for i = 80:300
        lim = i / 1000; band = UU(:, 2) <= lim & lim < UU(:, 1);
        brow(end + 1, :) = {pp{1}, lim, sum(band), sum(band & base), sum(UU(:, 1) <= lim), sum(UU(:, 2) <= lim), sum(UU(:, 3) <= lim)}; %#ok<AGROW>
    end
end
if ~isempty(srow)
    tv_csv(fullfile(outDir, 'same_pool.csv'), {'pool', 'u_max', 'pool_size', 'feasible_conservative', 'feasible_favourable', 'feasible_original_only', 'band_candidates', ...
        'pareto_conservative', 'pareto_favourable', 'pareto_original_only', 'pareto_jaccard_cons_fav', 'pareto_jaccard_cons_orig', 'band_on_favourable_front', ...
        'hv_conservative', 'hv_favourable', 'hv_original_only', 'hv_no_thermal', 'min_gwp_conservative', 'min_gwp_favourable', 'min_gwp_original_only', ...
        'min_cost_conservative', 'min_cost_favourable', 'min_cost_original_only'}, srow);
    tv_csv(fullfile(outDir, 'band_scan.csv'), {'pool', 'u_max', 'band_candidates', 'band_on_pareto_without_thermal', 'feasible_conservative', 'feasible_favourable', 'feasible_original_only'}, brow);
end

% ------------------------------------------------------------------ correctness and summary
NAMES = {'Analysis U and verdict equal the independent result', 'Scenario switch changes only supplemented values', ...
    'Every usable candidate meets the limit (independent U)', 'Every excluded candidate: MAS U equals independent U and is above the limit', ...
    'Every candidate without U is also not computable independently', 'Same limit and scenario, same classification in every run', ...
    'Saved settings equal the intended settings', 'Repeat and control runs reproduce exactly'};
corr = cell(8, 5);
for k = 1:8
    rate = NaN; if K(k).n, rate = 100 * K(k).ok / K(k).n; end
    corr(k, :) = {sprintf('K%d', k), NAMES{k}, K(k).n, K(k).ok, rate};
    fprintf('K%d  %d/%d  %s\n', k, K(k).ok, K(k).n, NAMES{k});
    for x = FAIL{k}(1:min(5, end)), fprintf('  FAIL K%d %s\n', k, x{1}); end
end
tv_csv(fullfile(outDir, 'correctness.csv'), {'criterion', 'meaning', 'checked', 'passed', 'rate_percent'}, corr);
R = struct('correctness', {corr}, 'failures', {FAIL}, 'normalisation', struct('ideal', ideal, 'nadir', nadir), 'runs', {rrow}, 'pairs', {prow}, 'same_pool', {srow});
fid = fopen(fullfile(outDir, 'summary.json'), 'w', 'n', 'UTF-8'); fprintf(fid, '%s', jsonencode(R)); fclose(fid);

% ------------------------------------------------------------------ figures (separate zh / en)
T.zh = struct('x', '初始安装成本 [€/m²]', 'y', '50 年 GWP [kg CO2e/m²]', 'pool', '候选池（无隔热约束）', 'both', '保守端满足', 'band', '仅有利端满足（差异带）', ...
    'fc', '保守端 Pareto 前沿', 'ff', '有利端 Pareto 前沿', 'fo', '仅原值 Pareto 前沿', 'lim', 'U 上限 %s W/(m²·K)', 'b0', '无隔热约束的 Pareto 前沿', ...
    'cons', '保守端', 'fav', '有利端', 'orig', '仅原值', 'hv', '归一化超体积', 'seed', '种子', 'a0', '仅厚度约束：Pareto 前沿', 'a0pool', '仅厚度约束：可用候选', 'a1', 'U 上限 %s W/(m²·K)，%s：Pareto 前沿');
T.en = struct('x', 'Initial installation cost [€/m²]', 'y', '50-year GWP [kg CO2e/m²]', 'pool', 'Candidate pool (no thermal constraint)', 'both', 'Meets at the conservative end', ...
    'band', 'Meets only at the favourable end (band)', 'fc', 'Pareto front, conservative end', 'ff', 'Pareto front, favourable end', 'fo', 'Pareto front, original values only', ...
    'lim', 'Max. U %s W/(m²·K)', 'b0', 'Pareto front without thermal constraint', 'cons', 'Conservative end', 'fav', 'Favourable end', 'orig', 'Original values only', ...
    'hv', 'Normalised hypervolume', 'seed', 'Seed', 'a0', 'Thickness constraint only: Pareto front', 'a0pool', 'Thickness constraint only: usable candidates', ...
    'a1', 'Max. U %s W/(m²·K), %s: Pareto front');
for lang = {'zh', 'en'}
    t = T.(lang{1}); C = tv_style(lang{1});
    for pn = reshape(fieldnames(poolPts), 1, [])
        pt = poolPts.(pn{1}); nl = numel(pt.lims);
        fig = figure('Visible', 'off', 'Units', 'centimeters', 'Position', [2 2 min(17, 6.6 * nl + 1.5) 10.5]);
        [xl, yl] = pad_limits(pt.P);
        for j = 1:nl
            ax = tv_panel(fig, nl, j); hold(ax, 'on'); tv_axes(ax, C); F = pt.U <= pt.lims(j);
            h1 = scatter(ax, [pt.P(~F(:, 2), 2); NaN], [pt.P(~F(:, 2), 1); NaN], 9, C.light, 'filled');
            h2 = scatter(ax, [pt.P(F(:, 1), 2); NaN], [pt.P(F(:, 1), 1); NaN], 11, C.green, 'filled');
            bd = F(:, 2) & ~F(:, 1); h3 = plot(ax, [pt.P(bd, 2); NaN], [pt.P(bd, 1); NaN], 'o', 'MarkerSize', 5, 'MarkerFaceColor', 'none', 'MarkerEdgeColor', C.green, 'LineWidth', 0.9, 'LineStyle', 'none');
            h4 = front_line(ax, pt.P, F(:, 1), '-', C.ink, 1.2); h5 = front_line(ax, pt.P, F(:, 2), '--', C.ink, 1.0); h6 = front_line(ax, pt.P, F(:, 3), ':', C.mid, 1.2);
            tv_panel_label(ax, char('a' + j - 1), sprintf(t.lim, num2str(pt.lims(j))), C); xlabel(ax, t.x, 'FontName', C.font, 'FontSize', C.fs);
            set(ax, 'XLim', xl, 'YLim', yl);
            if j == 1, ylabel(ax, t.y, 'FontName', C.font, 'FontSize', C.fs); hl = [h1 h2 h3 h4 h5 h6]; end
        end
        tv_legend_below(hl, {t.pool, t.both, t.band, t.fc, t.ff, t.fo}, C, 2);
        tv_save(fig, fullfile(outDir, sprintf('fig_same_pool_%s_%s.png', pt.name, lang{1})));
    end
    for g = GROUPS
        sets = {};
        for s = g.sets, x = s{1}; have = cellfun(@(r) ~isempty(r) && isfield(runs, matlab.lang.makeValidName(r)), x); if sum(have) >= 2, x(~have) = {''}; sets{end + 1} = x; end, end %#ok<AGROW>
        if isempty(sets), continue, end
        fig = figure('Visible', 'off', 'Units', 'centimeters', 'Position', [2 2 min(17, max(6.6 * numel(sets) + 1.5, 12)) 10.5]); hl = []; nm = {};
        allP = zeros(0, 2);
        for s = sets, for r = s{1}, if ~isempty(r{1}), v = values(runs.(matlab.lang.makeValidName(r{1})).usable); if ~isempty(v), allP = [allP; vertcat(v{:})]; end, end, end, end %#ok<AGROW>
        [xl, yl] = pad_limits(allP);
        for j = 1:numel(sets)
            ax = tv_panel(fig, numel(sets), j); hold(ax, 'on'); tv_axes(ax, C);
            c0 = matlab.lang.makeValidName(g.control);
            if isfield(runs, c0)
                P0 = cell2mat(values(runs.(c0).usable, fronts.(c0))'); h = front_line(ax, P0, true(size(P0, 1), 1), '-', C.light, 2.4);
                if j == 1, hl(end + 1) = h; nm{end + 1} = t.b0; end %#ok<AGROW>
            end
            mk = {'o', 's', '^'}; face = {C.green, [1 1 1], C.mid}; edge = {C.green, C.green, C.mid}; lab = {t.cons, t.fav, t.orig};
            first = '';
            for k = 1:3
                r = sets{j}{k}; if isempty(r), continue, end
                rn = matlab.lang.makeValidName(r); if isempty(first), first = rn; end
                P = cell2mat(values(runs.(rn).usable)'); Pf = cell2mat(values(runs.(rn).usable, fronts.(rn))');
                scatter(ax, P(:, 2), P(:, 1), 7, C.light, 'filled');
                h = plot(ax, Pf(:, 2), Pf(:, 1), mk{k}, 'MarkerSize', 5, 'MarkerFaceColor', face{k}, 'MarkerEdgeColor', edge{k}, 'LineWidth', 1.1, 'LineStyle', 'none');
                if ~any(strcmp(nm, lab{k})), hl(end + 1) = h; nm{end + 1} = lab{k}; end %#ok<AGROW>
            end
            tv_panel_label(ax, char('a' + j - 1), sprintf(t.lim, runs.(first).limit.u_max_W_m2K), C); xlabel(ax, t.x, 'FontName', C.font, 'FontSize', C.fs);
            set(ax, 'XLim', xl, 'YLim', yl);
            if j == 1, ylabel(ax, t.y, 'FontName', C.font, 'FontSize', C.fs); end
        end
        tv_legend_below(hl, nm, C, 1 + (numel(nm) > 3));
        tv_save(fig, fullfile(outDir, sprintf('fig_paired_%s_%s.png', g.name, lang{1})));
    end
    for g = ALT
        have = g.runs(cellfun(@(r) isfield(runs, r), g.runs)); if numel(have) < 2 || ~strcmp(have{1}, g.runs{1}), continue, end
        fig = figure('Visible', 'off', 'Units', 'centimeters', 'Position', [2 2 13 13]);
        ax = tv_panel(fig, 1, 1, 0.40); hold(ax, 'on'); tv_axes(ax, C);
        allP = zeros(0, 2); for r = have, v = values(runs.(r{1}).usable); if ~isempty(v), allP = [allP; vertcat(v{:})]; end, end %#ok<AGROW>
        [xl, yl] = pad_limits(allP);
        P = cell2mat(values(runs.(have{1}).usable)'); h0 = scatter(ax, [P(:, 2); NaN], [P(:, 1); NaN], 8, C.light, 'filled');
        hl = h0; nm = {t.a0pool};
        sty = {{'-', C.light, 2.6, 'none', C.light, C.light, 4}, {'-', C.green, 1.1, 'o', C.green, C.green, 4.5}, ...
            {'--', C.green, 1.0, 's', [1 1 1], C.green, 5}, {':', C.ink, 1.2, '^', [1 1 1], C.ink, 5}};
        for q = 1:numel(g.runs)
            r = g.runs{q}; if ~isfield(runs, r), continue, end
            Pf = cell2mat(values(runs.(r).usable, fronts.(r))'); if isempty(Pf), Pf = [NaN NaN]; end
            Q = sortrows([Pf(:, 2), Pf(:, 1)]); st = sty{min(q, 4)};
            h = plot(ax, Q(:, 1), Q(:, 2), 'LineStyle', st{1}, 'Color', st{2}, 'LineWidth', st{3}, 'Marker', st{4}, 'MarkerFaceColor', st{5}, ...
                'MarkerEdgeColor', st{6}, 'MarkerSize', st{7});
            if q == 1, lab = t.a0; else, L = runs.(r).limit; sc = t.(scen_key(runs.(r).scenario)); if strcmp(lang{1}, 'en'), sc = [lower(sc(1)) sc(2:end)]; end, lab = sprintf(t.a1, L.u_max_W_m2K, sc); end
            hl(end + 1) = h; nm{end + 1} = lab; %#ok<AGROW>
        end
        set(ax, 'XLim', xl, 'YLim', yl); xlabel(ax, t.x, 'FontName', C.font, 'FontSize', C.fs); ylabel(ax, t.y, 'FontName', C.font, 'FontSize', C.fs);
        tv_legend_below(hl, nm, C, numel(hl));
        tv_save(fig, fullfile(outDir, sprintf('fig_alternatives_%s_%s.png', g.name, lang{1})));
    end
    hvOf = containers.Map(); for i = 1:size(rrow, 1), hvOf(rrow{i, 1}) = rrow{i, 18}; end
    okSeeds = cellfun(@(a, b) isKey(hvOf, a) && isKey(hvOf, b), SEEDS(:, 2), SEEDS(:, 3));
    if sum(okSeeds) >= 2
        fig = figure('Visible', 'off', 'Units', 'centimeters', 'Position', [2 2 11 7.5]); ax = axes(fig); hold(ax, 'on'); tv_axes(ax, C);
        for s = find(okSeeds)'
            a = hvOf(SEEDS{s, 2}); b = hvOf(SEEDS{s, 3});
            plot(ax, [s - .08 s + .08], [a b], '-', 'Color', C.light, 'LineWidth', 1.2);
            h1 = plot(ax, s - .08, a, 'o', 'MarkerFaceColor', C.green, 'MarkerEdgeColor', C.green, 'MarkerSize', 6);
            h2 = plot(ax, s + .08, b, 'o', 'MarkerFaceColor', 'w', 'MarkerEdgeColor', C.green, 'MarkerSize', 6, 'LineWidth', 1.2);
        end
        set(ax, 'XTick', 1:size(SEEDS, 1), 'XTickLabel', arrayfun(@(s) sprintf('%s %d', t.seed, SEEDS{s, 1}), 1:size(SEEDS, 1), 'UniformOutput', false), 'XLim', [0.5 size(SEEDS, 1) + 0.5]);
        ylabel(ax, t.hv, 'FontName', C.font, 'FontSize', C.fs); legend(ax, [h1 h2], {t.cons, t.fav}, 'Box', 'off', 'FontName', C.font, 'FontSize', C.fss);
        tv_save(fig, fullfile(outDir, ['fig_seeds_' lang{1} '.png']));
    end
end
fprintf('written %s\n', outDir);
end

function [pids, mm] = rows_of(layers)
% [permanent ids, thickness mm] from composition rows {material_identity.permanent_object_id, registered_thickness_mm}
c = tv_cells(layers); pids = cell(1, numel(c)); mm = nan(1, numel(c));
for i = 1:numel(c), pids{i} = tv_get(c{i}, 'material_identity.permanent_object_id', ''); mm(i) = tv_num(tv_get(c{i}, 'registered_thickness_mm')); end
end

function h = front_line(ax, P, mask, ls, col, lw)
% Pareto front of the rows of P selected by mask, drawn cost (x) against GWP (y).
h = plot(ax, NaN, NaN, ls, 'Color', col, 'LineWidth', lw);
ix = find(mask); if isempty(ix), return, end
f = ix(tv_pareto(P(ix, :))); Q = sortrows([P(f, 2), P(f, 1)]);
set(h, 'XData', Q(:, 1), 'YData', Q(:, 2));
end

function [xl, yl] = pad_limits(P)
% shared axis limits (cost on x, GWP on y) with 5 % padding
if isempty(P), xl = [0 1]; yl = [0 1]; return, end
lo = min(P, [], 1); hi = max(P, [], 1); pad = max(0.05 * (hi - lo), 1);
xl = [lo(2) - pad(2), hi(2) + pad(2)]; yl = [lo(1) - pad(1), hi(1) + pad(1)];
end

function x = first_of(v)
x = v(1);
end

function s = num2str_plan(v)
if ischar(v), s = v; else, s = num2str(v); end
end

function x = min_or_nan(P, k)
if isempty(P), x = NaN; else, x = min(P(:, k)); end
end

function x = max_or_nan(v)
if isempty(v), x = NaN; else, x = max(v); end
end

function z = ifelse(c, a, b)
if c, z = a; else, z = b; end
end

function ok = same_objectives(a, b)
ka = sort(keys(a)); kb = sort(keys(b));
ok = isequal(ka, kb) && all(cellfun(@(k) isequal(a(k), b(k)), ka));
end

function k = scen_key(s)
% text key of a value scenario
k = 'cons'; if strcmp(s, 'favourable'), k = 'fav'; elseif strcmp(s, 'original_only'), k = 'orig'; end
end
