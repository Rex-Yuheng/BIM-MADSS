function S = thermal_wall01_geg(varargin)
%THERMAL_WALL01_GEG  U values of the existing construction and the non-dominated candidates of the external wall 01
%   combination search (limit 150, thesis section 5.2.5), checked against the requirements for NEW residential buildings.
%
%   Requirements (Gebaeudemodernisierungsgesetz GModG, formerly GEG, as on gesetze-im-internet.de, 26.11.2026):
%     - Section 16: the specific transmission heat loss H'T of a new residential building must not exceed 1.0 times
%       that of the reference building of Section 15(1). The reference building is built as in Annex 1, row 1.1:
%       external wall U = 0.28 W/(m2 K). A new building has no component maximum of its own; a wall at or below
%       0.28 does not raise H'T above the reference building's for its area. This is the comparison value here.
%     - Section 11: minimum thermal protection to DIN 4108-2:2013-02, external wall R >= 1.2 m2 K/W
%       (components with an area mass of at least 100 kg/m2; 1.75 for lighter ones).
%     - Annex 7 (to Section 36, row 1a: 0.24) applies to changes to EXISTING buildings only and is shown for
%       comparison, not as a requirement.
%   U = 1 / (Rsi + sum(d / lambda) + Rse), Rsi 0.13, Rse 0.04 (DIN EN ISO 6946), lambda from the MAS built-in catalogue
%   (source value first, else the DIN 4108-4 table value at its unfavourable end, the MAS default).
%
%   Run:  matlab -batch "cd('thermal_check\matlab'); thermal_wall01_geg"
%   Options: 'progress' (run record, read only), 'catalogue', 'out'. Writes wall01_geg_{zh,en}.csv,
%   wall01_geg_summary.json and fig_wall01_geg_{zh,en} (PNG 600 dpi, PDF in MATLAB). Nothing else is written.
o = struct('progress', 'evidence\progress_final.json', ...
    'catalogue', '..\..\thermal_extension\payload\mas\thermal_r1\catalogue.json', ...
    'out', 'out\wall01_geg');
for i = 1:2:numel(varargin)
    if ~isfield(o, varargin{i}), error('thermal_wall01_geg:option', 'Unknown option %s', varargin{i}); end
    o.(varargin{i}) = varargin{i + 1};
end
addpath(fileparts(mfilename('fullpath')));
if ~exist(o.out, 'dir'), mkdir(o.out); end
U_REF = 0.28; R_MIN = 1.2; U_A7 = 0.24; RSI = 0.13; RSE = 0.04;

CAT = tv_catalogue(o.catalogue);
P = jsondecode(fileread(o.progress));
pts = tv_cells(P.points); n = numel(pts);
keys = cellfun(@(p) p.candidate_key, pts, 'UniformOutput', false);
O = nan(n, 2); for i = 1:n, O(i, :) = reshape(double(pts{i}.objectives_per_m2_be), 1, 2); end

% non-dominated set, re-checked pairwise over all usable candidates, compared with the saved frontier
nd = false(n, 1);
for i = 1:n
    nd(i) = ~any(all(O <= O(i, :), 2) & any(O < O(i, :), 2));
end
front = tv_cells(P.frontier_candidate_keys);
same = isequal(sort(keys(nd)), sort(front(:)'));
fprintf('usable candidates %d, non-dominated (pairwise) %d, saved frontier %d, identical %d\n', n, sum(nd), numel(front), same);

ib = find(strcmp(keys, P.baseline_candidate_key));
idx = find(nd); [~, s] = sort(O(idx, 1)); idx = idx(s);         % candidates by GWP, lowest first
rowsI = [ib; idx];
m = numel(rowsI);
R = struct('no', {}, 'is_base', {}, 'layers', {}, 'total_mm', {}, 'gwp', {}, 'cost', {}, 'RT', {}, 'R', {}, 'U', {}, 'Ufav', {}, 'supp', {});
for q = 1:m
    i = rowsI(q); comp = tv_cells(pts{i}.composition_by_functional_slot);
    pids = cellfun(@(c) c.material_identity.permanent_object_id, comp, 'UniformOutput', false);
    mm = cellfun(@(c) tv_num(c.registered_thickness_mm), comp);
    slot = cellfun(@(c) c.canonical_slot_id, comp, 'UniformOutput', false);
    ord = cellfun(@(x) find(strcmp(x, {'external_wall_exterior_finish', 'external_wall_insulation', ...
        'external_wall_core_structure', 'external_wall_interior_finish'})), slot);
    [~, so] = sort(ord); pids = pids(so); mm = mm(so);
    L = tv_layers(CAT, pids, mm, 'conservative'); [U, RT] = tv_u('external_wall', L, 'exterior_air');
    Lf = tv_layers(CAT, pids, mm, 'favourable'); Uf = tv_u('external_wall', Lf, 'exterior_air');
    st = {L.status};
    R(q) = struct('no', i, 'is_base', i == ib, 'layers', {cellfun(@(p, d) sprintf('%s %g', p, d), pids, num2cell(mm), 'UniformOutput', false)}, ...
        'total_mm', sum(mm), 'gwp', O(i, 1), 'cost', O(i, 2), 'RT', RT, 'R', RT - RSI - RSE, 'U', U, 'Ufav', Uf, ...
        'supp', strjoin(pids(strcmp(st, 'supplemented')), ', '));
end

T.zh = struct('base', '现有构造', 'cand', '候选 %d', 'u', 'U 值 [W/(m²·K)]；行按 50 年 GWP [kg CO₂e/m²] 由低到高排列', ...
    'ref', 'GModG 附件 1 参照建筑外墙 0.28（新建住宅比较值）', 'a7', 'GModG 附件 7 既有建筑改造 0.24（仅作对照）', ...
    'pt', '非支配候选', 'row', '%s（GWP %.2f）', ...
    'head', {{'方案', '外饰面', '保温层', '主体结构', '内饰面', '总厚度 [mm]', '50 年 GWP [kg CO₂e/m²]', '初始安装费用 [€/m²]', ...
        '热阻 R [m²·K/W]', 'U [W/(m²·K)]', 'U / 0.28', '满足附件 1 参照值 0.28', '满足最低热阻 1.2', '附件 7 值 0.24（仅对照）', '使用补入值的层'}}, ...
    'yes', '是', 'no', '否');
T.en = struct('base', 'Existing construction', 'cand', 'Candidate %d', 'u', 'U value [W/(m²·K)]; rows ordered by 50-year GWP [kg CO₂e/m²], lowest first', ...
    'ref', 'GModG Annex 1 reference building, external wall 0.28 (new residential comparison value)', ...
    'a7', 'GModG Annex 7, changes to existing buildings 0.24 (comparison only)', 'pt', 'Non-dominated candidates', 'row', '%s (GWP %.2f)', ...
    'head', {{'Option', 'Exterior finish', 'Insulation', 'Core structure', 'Interior finish', 'Total thickness [mm]', '50-year GWP [kg CO₂e/m²]', ...
        'Initial installation [€/m²]', 'Thermal resistance R [m²·K/W]', 'U [W/(m²·K)]', 'U / 0.28', 'Meets Annex 1 reference 0.28', ...
        'Meets minimum R 1.2', 'Annex 7 value 0.24 (comparison only)', 'Layers with supplemented lambda'}}, 'yes', 'yes', 'no', 'no');

for lang = {'zh', 'en'}
    t = T.(lang{1}); C = tv_style(lang{1});
    yn = @(b) ternary(b, t.yes, t.no);
    rows = cell(m, numel(t.head));
    for q = 1:m
        r = R(q); nm = sprintf(t.cand, r.no); if r.is_base, nm = t.base; end
        rows(q, :) = [{nm}, r.layers, {sprintf('%g', r.total_mm), sprintf('%.2f', r.gwp), sprintf('%.2f', r.cost), sprintf('%.3f', r.R), ...
            sprintf('%.3f', r.U), sprintf('%.2f', r.U / U_REF), yn(r.U <= U_REF), yn(r.R >= R_MIN), yn(r.U <= U_A7), r.supp}];
    end
    tv_csv(fullfile(o.out, ['wall01_geg_' lang{1} '.csv']), t.head, rows);

    % figure: one row per option, ordered by 50-year GWP (lowest at the top), U on the horizontal axis
    fig = figure('Visible', 'off', 'Units', 'centimeters', 'Position', [2 2 15 10.5]);
    x0 = 0.30; if strcmp(lang{1}, 'en'), x0 = 0.36; end
    ax = axes('Parent', fig, 'Units', 'normalized', 'Position', [x0 0.36 0.90 - x0 0.58]); hold(ax, 'on'); tv_axes(ax, C);
    [~, og] = sort([R.gwp]); xl = [0 0.32]; lab = cell(1, m);
    for j = 1:m
        q = og(j); r = R(q); y = m - j + 1;
        nm = sprintf(t.cand, r.no); if r.is_base, nm = t.base; end
        lab{y} = sprintf(t.row, nm, r.gwp);
        patch(ax, [U_REF xl(2) xl(2) U_REF], [y - .4 y - .4 y + .4 y + .4], C.zone, 'EdgeColor', 'none');
        plot(ax, [0 r.U], [y y], '-', 'Color', C.light, 'LineWidth', 1.4);
        if r.is_base
            hb = plot(ax, r.U, y, 's', 'MarkerFaceColor', 'w', 'MarkerEdgeColor', C.ink, 'MarkerSize', 7, 'LineWidth', 1.1);
        else
            hc = plot(ax, r.U, y, 'o', 'MarkerFaceColor', C.green, 'MarkerEdgeColor', 'w', 'MarkerSize', 7.5, 'LineWidth', 0.6);
        end
        text(ax, r.U + 0.006, y + 0.28, sprintf('%.3f', r.U), 'FontName', C.font, 'FontSize', C.fss, 'Color', C.ink, 'VerticalAlignment', 'middle');
    end
    h1 = plot(ax, [U_REF U_REF], [0.4 m + 0.6], '-', 'Color', C.ink, 'LineWidth', 1.2);
    h2 = plot(ax, [U_A7 U_A7], [0.4 m + 0.6], '--', 'Color', C.soft, 'LineWidth', 0.9);
    xt = 0:0.04:0.32;
    set(ax, 'XLim', xl, 'YLim', [0.4 m + 0.6], 'YTick', 1:m, 'YTickLabel', lab, 'YGrid', 'off', 'TickLength', [0 0], ...
        'XTick', xt, 'XTickLabel', arrayfun(@(v) sprintf('%.2f', v), xt, 'UniformOutput', false));
    xlabel(ax, t.u, 'FontName', C.font, 'FontSize', C.fs);
    tv_legend_below([hc hb h1 h2], {t.pt, t.base, t.ref, t.a7}, C, 4);
    tv_save(fig, fullfile(o.out, ['fig_wall01_geg_' lang{1} '.png']));
end

S = struct('progress', o.progress, 'usable_candidates', n, 'non_dominated_pairwise', sum(nd), 'saved_frontier', numel(front), ...
    'frontier_identical', same, 'U_reference_annex1_W_m2K', U_REF, 'R_min_m2K_W', R_MIN, 'U_annex7_comparison_W_m2K', U_A7, ...
    'options', R, 'all_meet_annex1_reference', all([R.U] <= U_REF), 'all_meet_R_min', all([R.R] >= R_MIN), ...
    'lower_gwp_than_existing_meet_reference', all([R(~[R.is_base] & [R.gwp] < R([R.is_base]).gwp).U] <= U_REF));
fid = fopen(fullfile(o.out, 'wall01_geg_summary.json'), 'w', 'n', 'UTF-8'); fprintf(fid, '%s', jsonencode(S)); fclose(fid);
for q = 1:m
    fprintf('%-6s %3d  GWP %7.2f  cost %7.2f  R %6.3f  U %.4f (favourable %.4f)  <=0.28 %d  <=0.24 %d\n', ...
        ternary(R(q).is_base, 'base', 'cand'), R(q).no, R(q).gwp, R(q).cost, R(q).R, R(q).U, R(q).Ufav, R(q).U <= U_REF, R(q).U <= U_A7);
end
fprintf('written %s\n', o.out);
end

function v = ternary(c, a, b)
if c, v = a; else, v = b; end
end
