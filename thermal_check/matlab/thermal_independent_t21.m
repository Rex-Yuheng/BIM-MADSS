function S = thermal_independent_t21(catalogueFile, t21File, outDir, captureDir)
%THERMAL_INDEPENDENT_T21  Independent U-value verification of the 288 components of the full-building run t21.
%   Own implementation of DIN 4108-4:2017-03 / DIN EN ISO 6946 and the GEG limits; only the lambda / Ug catalogue
%   (data) and the t21 compositions are shared with MAS. Scenarios test whether the verdict is stable, a Monte Carlo
%   run shows how wide U is, and a design-space count shows how many external-wall / foundation combinations meet
%   the limit under each value scenario.
%   captureDir (optional): thermal\tests\results\analysis; when the MAS captures A1 / A2 / A9 are there, MAS U is
%   compared with the independent U for the conservative end, the favourable end and original values only.
%   Writes component_scenarios.csv, summary.json and fig_thermal_{components,scenarios,design_space}_{zh,en}.png.
if nargin < 4, captureDir = ''; end
if ~exist(outDir, 'dir'), mkdir(outDir); end
CAT = tv_catalogue(catalogueFile);
view = jsondecode(fileread(t21File));
DIRS = {'external_wall', 'internal_wall', 'window', 'roof', 'floor', 'foundation'};
DEFB = struct('external_wall', 'exterior_air', 'internal_wall', 'heated_space', 'window', 'exterior_air', ...
              'roof', 'exterior_air', 'floor', 'heated_space', 'foundation', 'ground');

% ---------------------------------------------------------------- components of t21
comps = struct('id', {}, 'name', {}, 'category', {}, 'area', {}, 'pids', {}, 'mm', {});
for c = tv_cells(view.component_instances)
    row = c{1};
    if ~strcmp(tv_get(row, 'display_state', ''), 'saved') || isempty(tv_get(row, 'slots')) || ~any(strcmp(tv_get(row, 'display_group', ''), DIRS)), continue, end
    slots = tv_cells(row.slots); pids = cell(1, numel(slots)); mm = nan(1, numel(slots));
    for j = 1:numel(slots)
        s = slots{j};
        pid = tv_get(s, 'option_identity.permanent_object_id', ''); if isempty(pid), pid = tv_get(s, 'material_id', ''); end
        lex = tv_get(s, 'thickness.value_lexeme', ''); if isempty(lex), lex = tv_get(s, 'thickness_check.actual_native_width.lexeme', ''); end
        pids{j} = pid; mm(j) = tv_num(lex) * 1000;
    end
    comps(end + 1) = struct('id', row.instance_id, 'name', row.display_name, 'category', row.display_group, ...
        'area', tv_num(tv_get(row, 'component_reference_area.value_lexeme')), 'pids', {pids}, 'mm', mm); %#ok<AGROW>
end
n = numel(comps);
fprintf('t21 components: %d\n', n);

% ---------------------------------------------------------------- scenarios
SC = {
 'S0',  'MAS baseline: original first, supplemented at conservative end', struct('mode', 'conservative')
 'S1',  'Supplemented values at favourable end', struct('mode', 'favourable')
 'S9',  'Original values only (supplemented values not used, such layers not counted)', struct('mode', 'original_only')
 'S2a', 'DIN 4108-4 table only (sources ignored), conservative end', struct('mode', 'din_only_conservative')
 'S2b', 'DIN 4108-4 table only (sources ignored), favourable end', struct('mode', 'din_only_favourable')
 'S3a', 'Insulation source values read as lambda_D, DIN 4108-4:2017-03 Tab.2 factors', struct('mode', 'original_as_lambda_D', 'factor', 'din2017')
 'S3b', 'Insulation source values x1.2 (upper-bound stress)', struct('mode', 'original_as_lambda_D', 'factor', 1.2)
 'S4a', 'Insulation thickness -5 % (execution tolerance)', struct('mode', 'conservative', 'thickness_factor', 0.95)
 'S4b', 'Layers outside a ventilated cavity counted, Rse 0.04', struct('mode', 'conservative', 'count_vent', true)
 'S5a', 'Internal walls and floors against unheated space', struct('mode', 'conservative', 'bmap', struct('internal_wall', 'unheated_space', 'floor', 'unheated_space'))
 'S5b', 'Foundation against outside air instead of ground', struct('mode', 'conservative', 'bmap', struct('foundation', 'exterior_air'))
 'S6',  'GEG Anlage 1 reference building limits instead of Anlage 7', struct('mode', 'conservative', 'preset', 'geg_anlage_1_reference')
 'S7a', 'Glazing correction dUg +0.1 (sensitivity)', struct('mode', 'conservative', 'dUg', 0.1)
 'S7b', 'Glazing correction dUg +0.2 (sensitivity)', struct('mode', 'conservative', 'dUg', 0.2)
 'S8',  'Combined stress: S3b + S4a + dUg +0.1', struct('mode', 'original_as_lambda_D', 'factor', 1.2, 'thickness_factor', 0.95, 'dUg', 0.1)};
ns = size(SC, 1);
U = nan(n, ns); LIM = nan(n, ns); V = cell(n, ns);
for k = 1:ns
    o = SC{k, 3};
    opt = struct(); if isfield(o, 'factor'), opt.factor = o.factor; end
    if isfield(o, 'thickness_factor'), opt.thickness_factor = o.thickness_factor; end
    cv = isfield(o, 'count_vent') && o.count_vent; dug = 0; if isfield(o, 'dUg'), dug = o.dUg; end
    preset = 'geg_anlage_7'; if isfield(o, 'preset'), preset = o.preset; end
    for i = 1:n
        c = comps(i); b = DEFB.(c.category);
        if isfield(o, 'bmap') && isfield(o.bmap, c.category), b = o.bmap.(c.category); end
        L = tv_layers(CAT, c.pids, c.mm, o.mode, opt);
        U(i, k) = tv_u(c.category, L, b, cv, dug);
        LIM(i, k) = tv_limit(preset, '', c.category, b, L);
        V{i, k} = tv_verdict(U(i, k), LIM(i, k));
    end
end

% ---------------------------------------------------------------- MAS captures (what MAS computed inside the app)
S.mas_cross_check = struct();
for pair = {'A1', 1; 'A2', 2; 'A9', 3}'
    f = fullfile(captureDir, [pair{1} '.json']);
    if isempty(captureDir) || ~exist(f, 'file'), continue, end
    cap = jsondecode(fileread(f)); res = containers.Map();
    for r = tv_cells(cap.results), res(r{1}.id) = r{1}; end
    md = 0; mism = {};
    for i = 1:n
        if ~isKey(res, comps(i).id), mism{end + 1} = [comps(i).name ': missing']; continue, end %#ok<AGROW>
        r = res(comps(i).id);
        if strcmp(r.status, 'available')
            mu = tv_num(r.result.U); md = max(md, abs(mu - U(i, pair{2})));
            lim = tv_num(tv_get(r, 'limit.u_max_W_m2K'));
            if isnan(lim), mv = 'no_requirement'; elseif r.limit.passes, mv = 'meets'; else, mv = 'above'; end
        else
            mv = 'not_computable';
        end
        if ~strcmp(mv, V{i, pair{2}}), mism{end + 1} = sprintf('%s: MAS %s, independent %s', comps(i).name, mv, V{i, pair{2}}); end %#ok<AGROW>
    end
    S.mas_cross_check.(pair{1}) = struct('scenario', SC{pair{2}, 1}, 'max_abs_dU', md, 'verdict_mismatches', {mism});
    fprintf('MAS capture %s vs %s: max |dU| %.3g, verdict mismatches %d\n', pair{1}, SC{pair{2}, 1}, md, numel(mism));
end

% ---------------------------------------------------------------- Monte Carlo (supplemented ranges, optional source +0..20 %)
NMC = 20000; rng(20261126, 'twister');
INS = {'expanded_polystyrene', 'extruded_polystyrene', 'mineral_wool', 'polyurethane_foam', 'wood_fibre_insulation', 'cellular_glass_gravel'};
used = unique([comps.pids]); used = used(~cellfun(@isempty, used));
rangedK = {}; rlo = []; rhi = []; origK = {}; origV = [];
for j = 1:numel(used)
    k = tv_key(used{j}); if ~isKey(CAT, k), continue, end
    e = CAT(k);
    if strcmp(e.status, 'supplemented') && e.fav ~= e.value, rangedK{end + 1} = k; rlo(end + 1) = e.fav; rhi(end + 1) = e.value; end %#ok<AGROW>
    if strcmp(e.status, 'original') && any(strcmp(e.cls, INS)), origK{end + 1} = k; origV(end + 1) = e.value; end %#ok<AGROW>
end
mcNames = {'MC_A', 'MC_B'}; Q = nan(n, 5, 2); PM = nan(n, 2);
for m = 1:2
    draws = containers.Map();
    R = rand(NMC, numel(rangedK));
    for j = 1:numel(rangedK), draws(rangedK{j}) = rlo(j) + (rhi(j) - rlo(j)) * R(:, j); end
    if m == 2
        R2 = rand(NMC, numel(origK));
        for j = 1:numel(origK), draws(origK{j}) = origV(j) * (1 + 0.2 * R2(:, j)); end
    end
    for i = 1:n
        c = comps(i); L = tv_layers(CAT, c.pids, c.mm, 'conservative');
        if isnan(U(i, 1)), continue, end
        kk = cellfun(@tv_key, c.pids, 'UniformOutput', false);
        if strcmp(c.category, 'window')
            g = find(strcmp({L.status}, 'original') | strcmp({L.status}, 'supplemented'));
            if isKey(draws, kk{g}), u = draws(kk{g}); else, u = repmat(L(g).lam, NMC, 1); end
        else
            [~, ~, rsi, rse] = tv_u(c.category, L, DEFB.(c.category));
            r = repmat(rsi + rse, NMC, 1);
            for j = 1:numel(L)
                if ~any(strcmp(L(j).status, {'original', 'supplemented'})), continue, end
                if isKey(draws, kk{j}), r = r + L(j).d ./ draws(kk{j}); else, r = r + L(j).d / L(j).lam; end
            end
            u = 1 ./ r;
        end
        Q(i, :, m) = arrayfun(@(p) tv_pct(u, p), [.05 .25 .5 .75 .95]);
        if ~isnan(LIM(i, 1)), PM(i, m) = mean(u <= LIM(i, 1)); end
    end
end

% ---------------------------------------------------------------- outputs
head = {'component', 'category', 'reference_area_m2', 'limit_S0_W_m2K'};
for k = 1:ns, head = [head, {['U_' SC{k, 1}], ['verdict_' SC{k, 1}]}]; end %#ok<AGROW>
for m = 1:2, head = [head, {[mcNames{m} '_P5'], [mcNames{m} '_P50'], [mcNames{m} '_P95'], [mcNames{m} '_P_meets']}]; end %#ok<AGROW>
rows = cell(n, numel(head));
for i = 1:n
    r = {comps(i).name, comps(i).category, comps(i).area, LIM(i, 1)};
    for k = 1:ns, r = [r, {U(i, k), V{i, k}}]; end %#ok<AGROW>
    for m = 1:2, r = [r, {Q(i, 1, m), Q(i, 3, m), Q(i, 5, m), PM(i, m)}]; end %#ok<AGROW>
    rows(i, :) = r;
end
tv_csv(fullfile(outDir, 'component_scenarios.csv'), head, rows);
S.components = n;
S.scenarios = struct();
for k = 1:ns
    vs = V(:, k); cnt = struct('meets', sum(strcmp(vs, 'meets')), 'above', sum(strcmp(vs, 'above')), ...
        'no_requirement', sum(strcmp(vs, 'no_requirement')), 'not_computable', sum(strcmp(vs, 'not_computable')));
    flips = {};
    for i = 1:n
        a = V{i, 1}; b = vs{i};
        if ~strcmp(a, b) && ~any(strcmp('no_requirement', {a, b})), flips{end + 1} = sprintf('%s: %s -> %s', comps(i).name, a, b); end %#ok<AGROW>
    end
    ok = ~isnan(U(:, k)) & ~isnan(U(:, 1)); rel = U(ok, k) ./ U(ok, 1) - 1;
    S.scenarios.(SC{k, 1}) = struct('label', SC{k, 2}, 'counts', cnt, 'flips_vs_S0', {flips}, ...
        'U_rel_change_vs_S0_min', min(rel), 'U_rel_change_vs_S0_max', max(rel), 'U_rel_change_vs_S0_mean', mean(rel));
end
for m = 1:2
    lm = ~isnan(PM(:, m));
    S.monte_carlo.(mcNames{m}) = struct('draws', NMC, 'seed', 20261126, 'ranged_supplemented_materials', numel(rangedK), ...
        'source_insulation_materials_perturbed', (m == 2) * numel(origK), 'components_meet_in_all_draws', sum(PM(lm, m) == 1), ...
        'components_above_in_all_draws', sum(PM(lm, m) == 0), 'components_with_uncertain_verdict', sum(PM(lm, m) > 0 & PM(lm, m) < 1));
end
S.design_space = design_space(CAT);
col = @(key) find(strcmp(SC(:, 1), key)); wg = find(strcmp({comps.category}, 'window'));
if ~isempty(wg)
    % window glazing: Ug taken from the product data (+ dUg in S7/S8), own GEG limit; reported in text, not in Figure 1
    S.glazing = struct('components', numel(wg), 'Ug_S0', U(wg(1), 1), 'limit', LIM(wg(1), 1), 'Ug_S9_original_only', U(wg(1), col('S9')), ...
        'Ug_S7a_dUg_0_1', U(wg(1), col('S7a')), 'Ug_S7b_dUg_0_2', U(wg(1), col('S7b')), 'Ug_S8', U(wg(1), col('S8')), ...
        'Ug_S2a_DIN_conservative', U(wg(1), col('S2a')), 'Ug_S2b_DIN_favourable', U(wg(1), col('S2b')), ...
        'MC_B_P5', Q(wg(1), 1, 2), 'MC_B_P95', Q(wg(1), 5, 2), 'same_Ug_in_all_glazing_components', all(abs(U(wg, 1) - U(wg(1), 1)) < 1e-12));
end

% ---------------------------------------------------------------- figures (separate zh / en)
T.zh = struct('u', 'U 值 [W/(m²·K)]', 'base', 'MAS 基准（保守补入值）', 'mc', '蒙特卡洛 MC-B，P5–P95', 'stress', '组合压力场景 S8', ...
    'orig', '仅原值（补入值不用，U 为上限）', 'lim', 'GEG 附件 7 限值', 'f2x', '超过限值的构件数', 'f3x', 'U 不超过 0.24 的组合占比 [%]', 'win', '窗玻璃（Ug）');
T.zh.names = {'External wall', '外墙'; 'Roof', '屋顶'; 'Floor', '楼板'; 'Foundation', '基础'};
T.zh.sc = {'S0', 'S0 基准（保守端）'; 'S1', 'S1 补入值取有利端'; 'S9', 'S9 仅原值'; 'S2a', 'S2a 仅用 DIN 表值，保守端'; 'S2b', 'S2b 仅用 DIN 表值，有利端'; ...
    'S3a', 'S3a 保温原始值视为 λD，按 DIN 4108-4 换算'; 'S3b', 'S3b 保温原始值 ×1.2（上限压力）'; 'S4a', 'S4a 保温层厚度 -5 %'; 'S4b', 'S4b 通风层外侧计入'; ...
    'S5b', 'S5b 基础改为接触室外空气'; 'S7a', 'S7a 玻璃修正 ΔUg +0.1'; 'S7b', 'S7b 玻璃修正 ΔUg +0.2'; 'S8', 'S8 组合压力（S3b + S4a + ΔUg +0.1）'};
T.zh.ds = {'保守补入值（MAS 默认）', '补入值取有利端', '仅原值', '保温原始值 ×1.2（上限压力）', '仅用 DIN 表值'};
T.en = struct('u', 'U value [W/(m²·K)]', 'base', 'MAS baseline (conservative supplements)', 'mc', 'Monte Carlo MC-B, P5–P95', 'stress', 'Combined stress scenario S8', ...
    'orig', 'Original values only (upper bound)', 'lim', 'GEG Annex 7 limit', 'f2x', 'Components above the limit', 'f3x', 'Combinations with U not above 0.24 [%]', 'win', 'Window glazing (Ug)');
T.en.names = {'External wall', 'External wall'; 'Roof', 'Roof'; 'Floor', 'Floor'; 'Foundation', 'Foundation'};
T.en.sc = {'S0', 'S0 baseline (conservative end)'; 'S1', 'S1 supplements at favourable end'; 'S9', 'S9 original values only'; 'S2a', 'S2a DIN table only, conservative end'; ...
    'S2b', 'S2b DIN table only, favourable end'; 'S3a', 'S3a insulation source value as λD, DIN 4108-4 factors'; 'S3b', 'S3b insulation source value ×1.2 (stress)'; ...
    'S4a', 'S4a insulation thickness −5 %'; 'S4b', 'S4b layers beyond ventilated cavity counted'; 'S5b', 'S5b foundation against outside air'; ...
    'S7a', 'S7a glazing correction ΔUg +0.1'; 'S7b', 'S7b glazing correction ΔUg +0.2'; 'S8', 'S8 combined stress (S3b + S4a + ΔUg +0.1)'};
T.en.ds = {'Conservative supplements (MAS default)', 'Supplements at favourable end', 'Original values only', 'Insulation source value ×1.2 (stress)', 'DIN table only'};
col = @(key) find(strcmp(SC(:, 1), key));
for lang = {'zh', 'en'}
    t = T.(lang{1}); C = tv_style(lang{1});
    % Figure 1: envelope components: baseline, Monte Carlo band, original values only, stress scenario, limit
    order = {'external_wall', 'roof', 'floor', 'foundation'}; idx = [];
    for o = order, ii = find(strcmp({comps.category}, o{1})); [~, s] = sort({comps(ii).name}); idx = [idx, ii(s)]; end %#ok<AGROW>
    w = find(strcmp({comps.category}, 'window'), 1); idx = [idx, w];
    X = extra_text(lang{1});
    % ---- Figure 1: opaque components on a fine U axis (window glazing is reported in summary.json, not drawn)
    labels = cell(1, numel(idx));
    for p = 1:numel(idx)
        i = idx(p); nm = comps(i).name;
        for r = 1:size(t.names, 1), if strncmp(nm, t.names{r, 1}, numel(t.names{r, 1})), nm = [t.names{r, 2} nm(numel(t.names{r, 1}) + 1:end)]; end, end
        labels{p} = nm;
    end
    isop = true(size(idx)); if ~isempty(w), isop = idx ~= w; end
    op = idx(isop); m = numel(op); oplab = labels(isop);
    vals = [U(op, 1); U(op, col('S8')); U(op, col('S9')); reshape(Q(op, [1 5], 2), [], 1); LIM(op, 1)]; vals = vals(~isnan(vals));
    lo = floor((min(vals) - 0.005) / 0.04) * 0.04; hi = ceil((max(vals) + 0.005) / 0.04) * 0.04;
    fig = figure('Visible', 'off', 'Units', 'centimeters', 'Position', [2 2 17 11.5]);
    x0 = 0.13; if strcmp(lang{1}, 'en'), x0 = 0.18; end
    ax = axes('Parent', fig, 'Units', 'normalized', 'Position', [x0 0.25 0.82 - x0 0.70]); hold(ax, 'on'); tv_axes(ax, C);
    H = struct('hb', [], 'hs', [], 'ho', [], 'hg', [], 'hl', [], 'hz', []);
    cats = {comps(op).category};
    for p = 1:m
        y = m - p + 1;
        if p > 1 && ~strcmp(cats{p}, cats{p - 1}), plot(ax, [lo hi], [y + 0.5 y + 0.5], '-', 'Color', C.light, 'LineWidth', 0.5); end
        H = component_row(ax, op(p), y, U, Q, LIM, col, C, H, hi);
    end
    xt = round((lo:0.02:hi) * 100) / 100; xtl = arrayfun(@(v) sprintf('%.2f', v), xt, 'UniformOutput', false); xtl(2:2:end) = {''};
    set(ax, 'YTick', 1:m, 'YTickLabel', fliplr(oplab), 'YGrid', 'off', 'XLim', [lo hi], 'YLim', [0.45 m + 0.55], 'XTick', xt, 'XTickLabel', xtl, ...
        'TickLength', [0 0]);
    if ~exist('OCTAVE_VERSION', 'builtin'), set(ax, 'XTickLabelRotation', 0); end
    xlabel(ax, t.u, 'FontName', C.font, 'FontSize', C.fs);
    text(ax, hi + 0.012 * (hi - lo), m + 0.55, X.hdr, 'Color', C.mid, 'FontName', C.font, 'FontSize', C.fss, 'VerticalAlignment', 'bottom', 'Clipping', 'off');
    for p = 1:m
        i = op(p); over = ~isnan(LIM(i, 1)) && U(i, 1) > LIM(i, 1); fw = 'normal'; cc = C.green; if over, fw = 'bold'; cc = C.ink; end
        text(ax, hi + 0.012 * (hi - lo), m - p + 1, sprintf('%.3f', U(i, 1)), 'Color', cc, 'FontWeight', fw, 'FontName', C.font, ...
            'FontSize', C.fss, 'VerticalAlignment', 'middle', 'Clipping', 'off');
    end
    hh = [H.hg H.hb H.ho H.hs H.hl H.hz]; nn = {t.base, t.mc, t.orig, t.stress, t.lim, X.zone}; keep = ~cellfun(@isempty, {H.hg H.hb H.ho H.hs H.hl H.hz});
    tv_legend_below(hh, nn(keep), C, 2);
    tv_save(fig, fullfile(outDir, ['fig_thermal_components_' lang{1} '.png']));

    % ---- Figure 2: components above the limit per scenario, lollipop chart grouped by what the scenario changes
    groups = {X.g{1}, {'S0'}; X.g{2}, {'S1', 'S9', 'S2a', 'S2b'}; X.g{3}, {'S3a', 'S3b', 'S4a'}; X.g{4}, {'S4b', 'S5b'}; X.g{5}, {'S7a', 'S7b'}; X.g{6}, {'S8'}};
    rows = {}; ys = []; hy = []; y = 0;
    for g = size(groups, 1):-1:1
        it = groups{g, 2};
        for j = numel(it):-1:1, y = y + 1; rows{end + 1} = it{j}; ys(end + 1) = y; end %#ok<AGROW>
        y = y + 1; hy(end + 1, :) = [g y]; y = y + 0.35; %#ok<AGROW>
    end
    vals = cellfun(@(k) S.scenarios.(k).counts.above, rows);
    ntot = S.scenarios.S0.counts.meets + S.scenarios.S0.counts.above;
    fig = figure('Visible', 'off', 'Units', 'centimeters', 'Position', [2 2 17 11]);
    x0 = 0.38; if strcmp(lang{1}, 'en'), x0 = 0.50; end
    ax = axes('Parent', fig, 'Units', 'normalized', 'Position', [x0 0.13 0.94 - x0 0.84]); hold(ax, 'on'); tv_axes(ax, C);
    xm = ceil(max(ntot, max(vals)) / 20) * 20;
    for j = 1:numel(rows)
        cc = C.mid; if strcmp(rows{j}, 'S0'), cc = C.green; end
        plot(ax, [0 vals(j)], [ys(j) ys(j)], '-', 'Color', C.light, 'LineWidth', 1.4);
        plot(ax, vals(j), ys(j), 'o', 'MarkerFaceColor', cc, 'MarkerEdgeColor', 'w', 'MarkerSize', 6.5, 'LineWidth', 0.6);
        text(ax, vals(j) + 0.02 * xm, ys(j), num2str(vals(j)), 'Color', C.ink, 'FontName', C.font, 'FontSize', C.fss, 'VerticalAlignment', 'middle');
    end
    for g = 1:size(hy, 1)
        text(ax, -0.045 * xm, hy(g, 2), groups{hy(g, 1), 1}, 'Color', C.ink, 'FontName', C.font, 'FontSize', C.fs, 'FontWeight', 'bold', ...
            'HorizontalAlignment', 'right', 'VerticalAlignment', 'middle', 'Clipping', 'off');
    end
    lab = cellfun(@(k) t.sc{strcmp(t.sc(:, 1), k), 2}, rows, 'UniformOutput', false);
    set(ax, 'YTick', ys, 'YTickLabel', lab, 'YGrid', 'off', 'XLim', [-0.03 * xm xm], 'YLim', [0.3 y], 'YColor', C.ink, 'TickLength', [0 0]);
    set(ax, 'XTick', 0:20:xm);
    xlabel(ax, sprintf(X.f2x, ntot), 'FontName', C.font, 'FontSize', C.fs);
    tv_save(fig, fullfile(outDir, ['fig_thermal_scenarios_' lang{1} '.png']));

    % ---- Figure 3: design space, share of combinations meeting the GEG Annex 7 limit and the Annex 1 reference (panels stacked)
    fig = figure('Visible', 'off', 'Units', 'centimeters', 'Position', [2 2 17 12]);
    x0 = 0.30; if strcmp(lang{1}, 'en'), x0 = 0.36; end
    PN = {'external_wall', 'meets_share_024', 'meets_share_028', X.pa; 'foundation', 'meets_share_030', 'meets_share_035', X.pb};
    for k = 1:2
        D = S.design_space.(PN{k, 1}); a1 = D.(PN{k, 2}) * 100; a2 = D.(PN{k, 3}) * 100; n = numel(a1);
        ax = axes('Parent', fig, 'Units', 'normalized', 'Position', [x0 0.60 - (k - 1) * 0.43 0.93 - x0 0.33]); hold(ax, 'on'); tv_axes(ax, C);
        lo3 = max(0, floor((min([a1 a2]) - 9) / 10) * 10); hi3 = min(100, ceil((max([a1 a2]) + 9) / 10) * 10); dx = 0.025 * (hi3 - lo3);
        for j = 1:n
            yy = n - j + 1; cc = C.mid; if j == 1, cc = C.green; end
            plot(ax, [a1(j) a2(j)], [yy yy], '-', 'Color', C.light, 'LineWidth', 2.2);
            h1 = plot(ax, a1(j), yy, 'o', 'MarkerFaceColor', cc, 'MarkerEdgeColor', 'w', 'MarkerSize', 6.5);
            h2 = plot(ax, a2(j), yy, 'o', 'MarkerFaceColor', 'w', 'MarkerEdgeColor', cc, 'MarkerSize', 5.5, 'LineWidth', 1);
            text(ax, a1(j) - dx, yy, sprintf('%.2f', a1(j)), 'Color', C.ink, 'FontName', C.font, 'FontSize', C.fss, ...
                'HorizontalAlignment', 'right', 'VerticalAlignment', 'middle');
            text(ax, a2(j) + dx, yy, sprintf('%.2f', a2(j)), 'Color', C.mid, 'FontName', C.font, 'FontSize', C.fss, ...
                'HorizontalAlignment', 'left', 'VerticalAlignment', 'middle');
        end
        set(ax, 'YTick', 1:n, 'YTickLabel', fliplr(t.ds), 'YGrid', 'off', 'XLim', [lo3 hi3], 'XTick', lo3:10:hi3, 'YLim', [0.4 n + 0.6], 'TickLength', [0 0]);
        if k == 2, xlabel(ax, X.f3x, 'FontName', C.font, 'FontSize', C.fs); end
        tv_panel_label(ax, char('a' + k - 1), sprintf(PN{k, 4}, thousands(D.combinations)), C);
    end
    tv_legend_below([h1 h2], {X.l1, X.l2}, C, 1);
    tv_save(fig, fullfile(outDir, ['fig_thermal_design_space_' lang{1} '.png']));
end
fid = fopen(fullfile(outDir, 'summary.json'), 'w', 'n', 'UTF-8'); fprintf(fid, '%s', jsonencode(S)); fclose(fid);
for k = 1:ns, c = S.scenarios.(SC{k, 1}).counts; fprintf('%-4s meets %3d above %3d none %3d n/c %3d\n', SC{k, 1}, c.meets, c.above, c.no_requirement, c.not_computable); end
end

function D = design_space(CAT)
% Every combination of registered options of the slots (each at its registered nominal thickness; options without
% one are left out; negligible layers count with R = 0), for the value scenarios of Figure 3.
SP = {'external_wall', {'external_wall_core_structure', 'external_wall_insulation', 'external_wall_exterior_finish', 'external_wall_interior_finish'}, 0.13, 'exterior_air', [0.24 0.28]
      'foundation', {'foundation_loadbearing_structure', 'foundation_insulation'}, 0.17, 'ground', [0.30 0.35]};
INS = {'expanded_polystyrene', 'extruded_polystyrene', 'mineral_wool', 'polyurethane_foam', 'wood_fibre_insulation', 'cellular_glass_gravel'};
kk = keys(CAT);
for s = 1:size(SP, 1)
    R = {0, 0, 0, 0, 0}; vent = false; counts = zeros(1, numel(SP{s, 2}));
    for q = 1:numel(SP{s, 2})
        rr = []; vv = [];
        for j = 1:numel(kk)
            e = CAT(kk{j}); if ~strcmp(e.slot, SP{s, 2}{q}), continue, end
            if any(strcmp(e.status, {'negligible', 'outside_thermal_layer'}))
                rr(end + 1, :) = [0 0 0 0 0]; vv(end + 1) = strcmp(e.status, 'outside_thermal_layer'); continue %#ok<AGROW>
            end
            if isnan(e.nominal_mm), continue, end
            d = e.nominal_mm / 1000; cons = e.value; fav = cons; if strcmp(e.status, 'supplemented'), fav = e.fav; end
            orig = d / cons; if strcmp(e.status, 'supplemented'), orig = 0; end
            lamd = cons; if strcmp(e.status, 'original') && any(strcmp(e.cls, INS)), lamd = cons * 1.2; end
            din = cons; if strcmp(e.status, 'original') && ~isnan(e.sup_value), din = e.sup_value; end
            rr(end + 1, :) = [d / cons, d / fav, orig, d / lamd, d / din]; vv(end + 1) = false; %#ok<AGROW>
        end
        counts(q) = size(rr, 1);
        for k = 1:5, R{k} = reshape(R{k}(:) + rr(:, k)', [], 1); end
        vent = reshape(vent(:) | logical(vv), [], 1);
    end
    rsi = SP{s, 3};
    if strcmp(SP{s, 4}, 'exterior_air'), rse = 0.04 * ones(size(vent)); rse(vent) = rsi; else, rse = zeros(size(vent)); end
    Uk = cellfun(@(r) 1 ./ (rsi + rse + r), R, 'UniformOutput', false);
    lims = SP{s, 5};
    x = struct('combinations', numel(Uk{1}), 'options_per_slot', counts, 'scenarios', {{'conservative', 'favourable', 'original_only', 'source_as_lambda_D_x1.2', 'din_table_only'}});
    for L = lims
        nm = sprintf('meets_share_%03d', round(L * 100));
        x.(nm) = cellfun(@(u) mean(u <= L), Uk);
        x.(['differs_from_conservative_' nm(13:end)]) = cellfun(@(u) mean((u <= L) ~= (Uk{1} <= L)), Uk);
    end
    D.(SP{s, 1}) = x;
end
end

function H = component_row(ax, i, y, U, Q, LIM, col, C, H, hi)
% one component: zone above the limit, limit, Monte Carlo band, original-values-only (below), stress S8 (above), baseline
if ~isnan(LIM(i, 1))
    H.hz = patch(ax, [LIM(i, 1) hi hi LIM(i, 1)], [y - .42 y - .42 y + .42 y + .42], C.zone, 'EdgeColor', 'none');
    H.hl = plot(ax, [LIM(i, 1) LIM(i, 1)], [y - .42 y + .42], '-', 'Color', C.ink, 'LineWidth', 1.3);
end
H.hb = plot(ax, [Q(i, 1, 2) Q(i, 5, 2)], [y y], '-', 'Color', C.green2, 'LineWidth', 5);
if ~isnan(U(i, col('S9'))), H.ho = plot(ax, U(i, col('S9')), y - 0.25, '^', 'MarkerFaceColor', 'w', 'MarkerEdgeColor', C.mid, 'MarkerSize', 4.5, 'LineWidth', 0.9); end
H.hs = plot(ax, U(i, col('S8')), y + 0.25, 'd', 'MarkerFaceColor', 'w', 'MarkerEdgeColor', C.ink, 'MarkerSize', 4.5, 'LineWidth', 0.9);
H.hg = plot(ax, U(i, 1), y, 'o', 'MarkerFaceColor', C.green, 'MarkerEdgeColor', 'w', 'MarkerSize', 6.5, 'LineWidth', 0.6);
end

function s = thousands(n)
% integer with thousands separators, e.g. 1,741,464
s = sprintf('%d', round(n)); k = numel(s) - 3;
while k > 0, s = [s(1:k) ',' s(k + 1:end)]; k = k - 3; end
end

function X = extra_text(lang)
% labels used only by the journal-style figures
if strcmp(lang, 'zh')
    X = struct('hdr', '基准 U', 'zone', '超出限值的区域', 'f2x', '超过限值的构件数（有限值要求的构件共 %d 个）', ...
        'f3x', '满足要求的组合占比 [%]', 'pa', '外墙，%s 种组合', 'pb', '基础，%s 种组合', ...
        'l1', 'GEG 附件 7 限值（外墙 0.24，基础 0.30）', 'l2', 'GEG 附件 1 参考值（外墙 0.28，基础 0.35）', 'l3', 'MAS 默认，附件 7 限值');
    X.g = {'基准', '取值来源', '保温层', '构造与边界', '窗玻璃修正', '组合'};
else
    X = struct('hdr', 'Baseline U', 'zone', 'Above the limit', 'f2x', 'Components above the limit (%d components with a requirement)', ...
        'f3x', 'Share of combinations meeting the value [%]', 'pa', 'External wall, %s combinations', 'pb', 'Foundation, %s combinations', ...
        'l1', 'GEG Annex 7 limit (wall 0.24, foundation 0.30)', 'l2', 'GEG Annex 1 reference (wall 0.28, foundation 0.35)', 'l3', 'MAS default, Annex 7 limit');
    X.g = {'Baseline', 'Value source', 'Insulation', 'Build-up and boundary', 'Glazing correction', 'Combined'};
end
end
