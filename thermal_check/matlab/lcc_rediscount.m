function R = lcc_rediscount(varargin)
%LCC_REDISCOUNT Independent MATLAB re-discounting of the life-cycle cost of the full building (t21).
%   Reads the saved cash flows of the baseline run (cost item, year, amount at year-0 prices, component
%   category) and recomputes the known LCC for any growth rate g and discount rate d with thesis eq. 3.6:
%       PV = sum( K0 * ((1+g)/(1+d))^t )
%   It does not start MAS and only writes to the output folder. Checks, each to the cent:
%     1. the five scenarios (baseline, BNB 2015, low rate, high rate, no growth) against the expected
%        values and against the MAS runs (t21/t40 baseline, t22-t26 scenario runs);
%     2. the cost items and life-cycle phases of the baseline;
%     3. the g/d grid (g 0-4 %, d 1-5 %, step 0.5 percentage points): minimum, maximum, g = d cells.
%   Usage:  matlab -batch "cd('C:\BIM-MAS\lcc_check\matlab'); lcc_rediscount"
%   Options: 'cashflows', <path to lcc_cashflows.json>, 'out', <output folder>, 'figure', true/false

p = inputParser;
p.addParameter('cashflows', 'C:\BIM-MAS\thesis_evidence\t21\lcc_cashflows.json');
p.addParameter('out', fullfile(fileparts(mfilename('fullpath')), 'out'));
p.addParameter('figure', true);
p.parse(varargin{:});
o = p.Results;
if ~exist(o.out, 'dir'), mkdir(o.out); end

% ---- cash flows ---------------------------------------------------------------------------------------
raw = jsondecode(fileread(o.cashflows));
n = numel(raw);
item = strings(n, 1); year = zeros(n, 1); k0 = zeros(n, 1); cat = strings(n, 1);
for i = 1:n
    r = raw{i};
    item(i) = string(r{1}); year(i) = double(r{2}); k0(i) = str2double(r{3}); cat(i) = string(r{4});
end
fprintf('Cash flows: %d rows, %d cost items, years %d-%d, %d component categories\n', n, ...
    numel(unique(item)), min(year), max(year), numel(unique(cat)));

items = ["initial_installation", "replacement_installation", "maintenance", "scaffolding", ...
         "combined_demolition_disposal"];
% Life-cycle phases: construction = year 0, end of life = year 50, maintenance = maintenance item,
% replacement = every other flow between the two (replacement, its scaffolding and removal).
phase = strings(n, 1);
phase(year == 0) = "construction";
phase(year == max(year)) = "end_of_life";
phase(item == "maintenance") = "maintenance";
phase(phase == "") = "replacement";
phases = ["construction", "replacement", "maintenance", "end_of_life"];

pv = @(g, d) k0 .* ((1 + g) ./ (1 + d)) .^ year;
cent = @(x) round(x * 100) / 100;

% ---- 1. scenarios ---------------------------------------------------------------------------------------
S = struct('name', {'Baseline (current)', 'BNB 2015', 'Low rate', 'High rate', 'No growth'}, ...
           'g', {0.03, 0.02, 0.02, 0.02, 0.00}, 'd', {0.03, 0.015, 0.01, 0.04, 0.03}, ...
           'expected', {1693476.70, 1985419.39, 2357889.47, 1029125.14, 862007.08}, ...
           'mas', {1693476.6993119171, 1985419.3917742265, 2357889.4707418205, 1029125.1441474616, ...
                   862007.07769567008}, ...
           'mas_run', {'t21/t40 baseline', 't26 (s1_bnb_2_1.5)', 't23 (s2_low_2_1)', 't24 (s3_high_2_4)', ...
                       't25 (s4_nogrowth_0_3)'});
ok = true;
fprintf('\n%-20s %6s %6s %16s %16s %16s  %s\n', 'Scenario', 'g', 'd', 'MATLAB', 'expected', 'MAS run', 'match');
for s = 1:numel(S)
    v = sum(pv(S(s).g, S(s).d));
    S(s).matlab = v;
    S(s).match = cent(v) == cent(S(s).expected) && cent(v) == cent(S(s).mas);
    ok = ok && S(s).match;
    fprintf('%-20s %5.1f%% %5.1f%% %16.2f %16.2f %16.2f  %s\n', S(s).name, 100 * S(s).g, 100 * S(s).d, v, ...
        S(s).expected, S(s).mas, string(S(s).match));
end

% ---- 2. baseline cost items and phases ------------------------------------------------------------------
v0 = pv(0.03, 0.03);
expItems = [563597.07, 110165.72, 28644.67, 17964.10, 973105.15];
expPhases = [572893.31, 148900.63, 28644.67, 943038.10];
fprintf('\nBaseline cost items (g = d = 3 %%):\n');
for k = 1:numel(items)
    x = sum(v0(item == items(k))); m = cent(x) == expItems(k); ok = ok && m;
    fprintf('  %-30s %14.2f  expected %14.2f  %s\n', items(k), x, expItems(k), string(m));
end
fprintf('Baseline life-cycle phases:\n');
for k = 1:numel(phases)
    x = sum(v0(phase == phases(k))); m = cent(x) == expPhases(k); ok = ok && m;
    fprintf('  %-30s %14.2f  expected %14.2f  %s\n', phases(k), x, expPhases(k), string(m));
end

% ---- 3. g/d grid ------------------------------------------------------------------------------------------
gs = 0:0.005:0.04; ds = 0.01:0.005:0.05;
G = zeros(numel(gs), numel(ds));
for a = 1:numel(gs)
    for b = 1:numel(ds)
        G(a, b) = sum(pv(gs(a), ds(b)));
    end
end
[mn, imn] = min(G(:)); [mx, imx] = max(G(:));
[a1, b1] = ind2sub(size(G), imn); [a2, b2] = ind2sub(size(G), imx);
diagOk = true;
for a = 1:numel(gs)
    b = find(abs(ds - gs(a)) < 1e-12);
    if ~isempty(b), diagOk = diagOk && cent(G(a, b)) == 1693476.70; end
end
gridOk = cent(mn) == 698798.88 && cent(mx) == 5101973.73 && diagOk;
ok = ok && gridOk;
fprintf('\nGrid 9 x 9: min %.2f (g %.1f %%, d %.1f %%), max %.2f (g %.1f %%, d %.1f %%), all g = d cells 1,693,476.70: %s\n', ...
    mn, 100 * gs(a1), 100 * ds(b1), mx, 100 * gs(a2), 100 * ds(b2), string(diagOk));

% ---- outputs ------------------------------------------------------------------------------------------------
T = array2table(round(G, 2), 'VariableNames', compose('d_%.1f', 100 * ds), 'RowNames', compose('g_%.1f', 100 * gs));
writetable(T, fullfile(o.out, 'lcc_grid.csv'), 'WriteRowNames', true);
R = struct('matlab_version', version, 'rows', n, 'scenarios', S, 'grid_g', gs, 'grid_d', ds, 'grid', round(G, 2), ...
           'grid_min', round(mn, 2), 'grid_max', round(mx, 2), 'all_match', ok);
fid = fopen(fullfile(o.out, 'lcc_rediscount_result.json'), 'w', 'n', 'UTF-8');
fwrite(fid, jsonencode(R, 'PrettyPrint', true), 'char'); fclose(fid);
if o.figure, lcc_grid_figure(G, gs, ds, o.out); end
fprintf('\nMATLAB %s | all values match to the cent: %s\nOutputs in %s\n', version, string(ok), o.out);
end

function lcc_grid_figure(G, gs, ds, out)
% Black-and-white grid figure (as thesis figure 21), English and Chinese.
labels = struct('en', {{'Discount rate d (%)', 'Price growth rate g (%)', 'Known LCC (million EUR)'}}, ...
                'zh', {{'计算利率 d（%）', '价格增长率 g（%）', '已知LCC（百万EUR）'}});
for lang = ["en", "zh"]
    L = labels.(lang);
    f = figure('Visible', 'off', 'Color', 'w', 'Position', [100 100 760 620]);
    imagesc(100 * ds, 100 * gs, G / 1e6); axis xy; colormap(flipud(gray(256))); cb = colorbar; cb.Label.String = L{3};
    for a = 1:numel(gs)
        for b = 1:numel(ds)
            c = 'k'; if G(a, b) / 1e6 > mean(G(:)) / 1e6 * 1.2, c = 'w'; end
            text(100 * ds(b), 100 * gs(a), sprintf('%.2f', G(a, b) / 1e6), 'HorizontalAlignment', 'center', ...
                'FontSize', 8, 'Color', c);
        end
    end
    xlabel(L{1}); ylabel(L{2}); set(gca, 'XTick', 100 * ds, 'YTick', 100 * gs, 'FontSize', 10, 'TickDir', 'out', ...
        'XColor', 'k', 'YColor', 'k', 'Color', 'w'); cb.Color = 'k'; cb.Label.Color = 'k';
    if lang == "zh", set(findall(f, '-property', 'FontName'), 'FontName', 'Microsoft YaHei'); end
    exportgraphics(f, fullfile(out, "lcc_grid_" + lang + ".png"), 'Resolution', 300);
    exportgraphics(f, fullfile(out, "lcc_grid_" + lang + ".pdf"), 'ContentType', 'vector');
    close(f);
end
end
