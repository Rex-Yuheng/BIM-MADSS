function check_lcc_discounting()
%CHECK_LCC_DISCOUNTING  Block: LCC present values and economic scenarios (thesis 3.4.5 eq. 3.6/3.7, table 13,
%   table 18, table 28, figure 20, A.10). From the saved cash flows of the baseline assessment (cost item,
%   payment year, year-0 amount, component category; 29,967 rows) it recomputes
%       PV_s = K_s0 * (1+g)^t_s / (1+d)^t_s,   C_LCC = sum PV_s
%   for the baseline (DGNB ECO1.1: g = d = 3 %) and the four scenarios of table 18, per cost item (table 28)
%   and per life-cycle phase (eq. 3.7a: construction = year 0, end of life = year 50, maintenance item,
%   replacement = the rest), the g/d grid of figure 20 (g 0-4 %, d 1-5 %, step 0.5 points), the end-of-life
%   shares quoted in 5.3.4 and, as a cross-check, the known LCC saved by the separate MAS scenario runs.
addpath(fullfile(fileparts(mfilename('fullpath')), 'common'));
P = mv_paths();
raw = jsondecode(fileread(P.cashflows));
n = numel(raw); item = strings(n, 1); t = zeros(n, 1); k0 = zeros(n, 1);
for i = 1:n
    r = raw{i}; item(i) = string(r{1}); t(i) = double(r{2}); k0(i) = str2double(r{3});
end
phase = strings(n, 1);
phase(t == 0) = "construction"; phase(t == 50) = "end_of_life"; phase(item == "maintenance") = "maintenance";
phase(phase == "") = "replacement";
pv = @(g, d) k0 .* (1 + g) .^ t ./ (1 + d) .^ t;
items = ["initial_installation", "replacement_installation", "maintenance", "scaffolding", "combined_demolition_disposal"];
phases = ["construction", "replacement", "maintenance", "end_of_life"];
S = struct('name', {'baseline', 'BNB', 'low rate', 'high rate', 'no growth'}, ...
    'g', {0.03, 0.02, 0.02, 0.02, 0}, 'd', {0.03, 0.015, 0.01, 0.04, 0.03}, ...
    'items', {[563597.07 110165.72 28644.67 17964.10 973105.15], [563597.07 128082.46 32550.34 20109.28 1241080.25], ...
              [563597.07 149174.51 37199.21 22800.10 1585118.58], [563597.07 61284.90 18151.69 12913.83 373177.66], ...
              [563597.07 45350.09 14740.41 11588.35 226731.15]}, ...
    'total', {1693476.70, 1985419.39, 2357889.47, 1029125.14, 862007.08}, 'rel', {0, 17.24, 39.23, -39.23, -49.10}, ...
    'run', {'', 's1_bnb_2_1.5', 's2_low_2_1', 's3_high_2_4', 's4_nogrowth_0_3'});
R = [];
R = mv_row(R, 'cash flows rows', 29967, n, 0);
base = sum(pv(0.03, 0.03));
for s = 1:numel(S)
    v = pv(S(s).g, S(s).d); tot = sum(v);
    for k = 1:numel(items)
        R = mv_row(R, sprintf('table 28 %s %s', S(s).name, items(k)), S(s).items(k), sum(v(item == items(k))), 2, 'EUR');
    end
    R = mv_row(R, sprintf('table 28 %s known LCC', S(s).name), S(s).total, tot, 2, 'EUR');
    R = mv_row(R, sprintf('table 28 %s relative to baseline', S(s).name), S(s).rel(1), 100 * (tot / base - 1), 2, '%');
    if ~isempty(S(s).run)
        f = fullfile(P.scenario_runs, S(s).run, 't_assessment.json');
        if exist(f, 'file')
            try
                a = jsondecode(fileread(f));
                sys = mv_num(a.building.lifecycle_eco.known_subtotal_lexeme);
                R = mv_row(R, sprintf('%s: MATLAB minus separate MAS scenario run', S(s).name), 0, tot - sys, 2, 'EUR', S(s).run);
            catch err
                fprintf('scenario run %s not read: %s\n', S(s).run, err.message);
            end
        end
    end
    if s == 1
        ph = [572893.31 148900.63 28644.67 943038.10];
        for k = 1:4
            R = mv_row(R, sprintf('A.10 baseline phase %s', phases(k)), ph(k), sum(v(phase == phases(k))), 2, 'EUR');
        end
        R = mv_row(R, 'A.10 replacement-phase demolition and disposal', 30067.05, sum(v(phase == "replacement" & item == "combined_demolition_disposal")), 2, 'EUR');
        R = mv_row(R, 'baseline end-of-life share of known LCC', 55.69, 100 * sum(v(phase == "end_of_life")) / tot, 2, '%');
        R = mv_row(R, 'sum of the four phase values as displayed', 1693476.71, sum(round(arrayfun(@(p) sum(v(phase == p)), phases), 2)), 2, 'EUR');
    end
    if s == 2
        R = mv_row(R, 'BNB end-of-life share of known LCC', 60.73, 100 * sum(v(phase == "end_of_life")) / tot, 2, '%');
    end
end
gs = 0:0.005:0.04; ds = 0.01:0.005:0.05; G = zeros(numel(gs), numel(ds));
for a = 1:numel(gs), for b = 1:numel(ds), G(a, b) = sum(pv(gs(a), ds(b))); end, end
[mn, i1] = min(G(:)); [mx, i2] = max(G(:)); [a1, b1] = ind2sub(size(G), i1); [a2, b2] = ind2sub(size(G), i2);
R = mv_row(R, 'figure 20 grid minimum', 698798.88, mn, 2, 'EUR', sprintf('g %.1f %%, d %.1f %%', 100 * gs(a1), 100 * ds(b1)));
R = mv_row(R, 'figure 20 grid maximum', 5101973.73, mx, 2, 'EUR', sprintf('g %.1f %%, d %.1f %%', 100 * gs(a2), 100 * ds(b2)));
dev = 0;
for a = 1:numel(gs)
    b = find(abs(ds - gs(a)) < 1e-12);
    if ~isempty(b), dev = max(dev, abs(G(a, b) - base)); end
end
R = mv_row(R, 'figure 20 all g = d cells equal the baseline (max deviation)', 0, dev, 2, 'EUR');
P2 = mv_paths(); d = fullfile(P2.out, 'check_lcc_discounting'); if ~exist(d, 'dir'), mkdir(d); end
T = array2table(round(G, 2), 'VariableNames', compose('d_%.1f', 100 * ds), 'RowNames', compose('g_%.1f', 100 * gs));
writetable(T, fullfile(d, 'lcc_grid.csv'), 'WriteRowNames', true);
mv_write(R, 'check_lcc_discounting', struct('grid_g', gs, 'grid_d', ds, 'grid', round(G, 2)));
end
