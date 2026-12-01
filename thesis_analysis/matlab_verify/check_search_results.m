function check_search_results()
%CHECK_SEARCH_RESULTS  Block: alternative search, final results per seed (thesis 4.4, 5.4, table 29-31, A.7).
%   Recomputes from the saved usable candidates of NSGA-II and same-budget random sampling, seeds 42/5/123/579:
%     - objectives per m2 BE = saved totals / formal reference area (checked against the saved per-m2 values)
%     - non-dominated set by the pairwise rule of 3.5.3 (checked against the saved frontier keys)
%     - hypervolume (2-D, both minimised) with the fixed point (204.47, 699.93) and with the existing
%       construction as reference point; the fixed point itself is rebuilt as 1.1 x worst usable value of the
%       preliminary robustness series (thesis 4.4)
%     - distinct combinations, outside-thickness and missing-data counts from the run-store export, cut at
%       the generation the thesis uses (seed 42: all 9 checkpoint cycles, 570 distinct; others: 10)
%     - lowest GWP / cost, usable ratio, HV gains, cost gap, share below 60, Spearman, front span, union front
%     - table 30: GWP/cost change of the seed-42 front against the existing construction
%   Thesis values are those of Master-Thesis-zh.docx s505 (three seeds); seed 579 has none yet ('new').
addpath(fullfile(fileparts(mfilename('fullpath')), 'common'));
P = mv_paths();
seeds = P.seeds; ns = numel(seeds);
REFW = [204.47 699.93];
cut = [Inf 10 10 10];   % checkpoint cycles used per seed (seed 42 stopped by HV after gen 8, part of 9 asked)
R = [];

% ---- reference point from the preliminary (robustness) series ----------------------------------------
runs = dir(fullfile(P.robustness, '*_seed*'));
W = [-Inf -Inf]; used = {};
for k = 1:numel(runs)
    f = fullfile(runs(k).folder, runs(k).name, 'progress_final.json');
    if ~exist(f, 'file'), continue, end
    S = mv_load_search(f); W = max(W, max(S.O, [], 1)); used{end + 1} = runs(k).name; %#ok<AGROW>
end
refRebuilt = 1.1 * W;
R = mv_row(R, 'HV reference point GWP (1.1 x worst usable, preliminary series)', 204.47, refRebuilt(1), 2, 'kg/m2 BE', strjoin(used, ' '));
R = mv_row(R, 'HV reference point cost (1.1 x worst usable, preliminary series)', 699.93, refRebuilt(2), 2, 'EUR/m2 BE');

% ---- thesis values (s505), columns = seeds 42 5 123 579 ----------------------------------------------
N = struct('stop', [8 10 10 NaN], 'distinct', [570 631 636 NaN], 'thick', [239 299 271 NaN], 'thickp', [41.93 47.39 42.61 NaN], ...
    'miss', [11 9 10 NaN], 'usable', [320 323 355 NaN], 'gwp', [51.60 51.60 51.21 NaN], 'cost', [134.80 133.10 153.40 NaN], ...
    'nd', [6 5 6 NaN], 'hvw', [86385 86631 83747 NaN], 'hve', [6900 6967 6048 NaN]);
Q = struct('distinct', [570 631 636 NaN], 'thick', [434 485 503 NaN], 'thickp', [76.14 76.86 79.09 NaN], ...
    'miss', [13 18 13 NaN], 'usable', [123 128 120 NaN], 'gwp', [51.19 51.05 54.90 NaN], 'cost', [149.70 147.30 167.90 NaN], ...
    'nd', [4 3 3 NaN], 'hvw', [84130 84344 79373 NaN], 'hve', [6037 5937 4749 NaN]);
X = struct('ratio', [2.60 2.52 2.96 NaN], 'gw', [2.68 2.71 5.51 NaN], 'ge', [14.30 17.35 27.35 NaN], ...
    'union', [7 5 6 NaN], 'unionN', [6 4 6 NaN], 'randDom', [NaN 2 3 NaN], 'gap', [NaN 14.20 NaN NaN]);

stat = struct();
for s = 1:ns
    sd = seeds(s); tag = sprintf('seed %d', sd);
    A = mv_load_search(P.nsga{s}); B = mv_load_search(P.rand{s});
    % saved per-m2 values equal total / area
    for M = {A, B}
        m = M{1};
        if any(~isnan(m.Osaved(:)))
            R = mv_row(R, sprintf('%s max |per-m2 recomputed - saved| (%d candidates)', tag, size(m.O, 1)), 0, ...
                max(abs(m.O(:) - m.Osaved(:))), 9, 'kg or EUR/m2 BE');
        end
    end
    % counts from the run-store export
    sn = mv_store_run(sd, 'nsga2', cut(s)); sr = mv_store_run(sd, 'random', Inf);
    gn = sn.gen(end); gr = sr.gen(end);
    R = mv_row(R, [tag ' NSGA-II usable candidates: store rebuild = saved file'], size(A.O, 1), gn.usable, 0);
    R = mv_row(R, [tag ' random usable candidates: store rebuild = saved file'], size(B.O, 1), gr.usable, 0);
    R = mv_row(R, [tag ' NSGA-II distinct combinations'], N.distinct(s), gn.distinct, 0);
    R = mv_row(R, [tag ' NSGA-II outside thickness'], N.thick(s), gn.thickness, 0);
    R = mv_row(R, [tag ' NSGA-II outside thickness share'], N.thickp(s), 100 * gn.thickness / gn.distinct, 2, '%');
    R = mv_row(R, [tag ' NSGA-II missing comparable data'], N.miss(s), gn.missing, 0);
    R = mv_row(R, [tag ' NSGA-II usable'], N.usable(s), size(A.O, 1), 0);
    R = mv_row(R, [tag ' random distinct combinations'], Q.distinct(s), gr.distinct, 0);
    R = mv_row(R, [tag ' random outside thickness'], Q.thick(s), gr.thickness, 0);
    R = mv_row(R, [tag ' random outside thickness share'], Q.thickp(s), 100 * gr.thickness / gr.distinct, 2, '%');
    R = mv_row(R, [tag ' random missing comparable data'], Q.miss(s), gr.missing, 0);
    R = mv_row(R, [tag ' random usable'], Q.usable(s), size(B.O, 1), 0);
    % fronts and objectives
    fa = mv_nd(A.O); fb = mv_nd(B.O);
    if ~isempty(A.front)
        R = mv_row(R, [tag ' NSGA-II pairwise front = saved frontier keys (1 = yes)'], 1, double(isequal(sort(A.keys(fa)), sort(A.front(:)))), 0);
    end
    R = mv_row(R, [tag ' random pairwise front = saved frontier keys (1 = yes)'], 1, double(isequal(sort(B.keys(fb)), sort(B.front(:)))), 0);
    base = B.base;
    R = mv_row(R, [tag ' NSGA-II lowest GWP'], N.gwp(s), min(A.O(:, 1)), 2, 'kg/m2 BE');
    R = mv_row(R, [tag ' NSGA-II lowest initial installation cost'], N.cost(s), min(A.O(:, 2)), 2, 'EUR/m2 BE');
    R = mv_row(R, [tag ' NSGA-II non-dominated candidates'], N.nd(s), sum(fa), 0);
    R = mv_row(R, [tag ' NSGA-II HV fixed reference'], N.hvw(s), mv_hv(A.O(fa, :), REFW), 0);
    R = mv_row(R, [tag ' NSGA-II HV existing-construction reference'], N.hve(s), mv_hv(A.O(fa, :), base), 0);
    R = mv_row(R, [tag ' random lowest GWP'], Q.gwp(s), min(B.O(:, 1)), 2, 'kg/m2 BE');
    R = mv_row(R, [tag ' random lowest initial installation cost'], Q.cost(s), min(B.O(:, 2)), 2, 'EUR/m2 BE');
    R = mv_row(R, [tag ' random non-dominated candidates'], Q.nd(s), sum(fb), 0);
    R = mv_row(R, [tag ' random HV fixed reference'], Q.hvw(s), mv_hv(B.O(fb, :), REFW), 0);
    R = mv_row(R, [tag ' random HV existing-construction reference'], Q.hve(s), mv_hv(B.O(fb, :), base), 0);
    hwA = mv_hv(A.O(fa, :), REFW); hwB = mv_hv(B.O(fb, :), REFW); heA = mv_hv(A.O(fa, :), base); heB = mv_hv(B.O(fb, :), base);
    R = mv_row(R, [tag ' usable ratio NSGA-II / random'], X.ratio(s), size(A.O, 1) / size(B.O, 1), 2);
    R = mv_row(R, [tag ' HV gain NSGA-II over random, fixed reference'], X.gw(s), 100 * (hwA / hwB - 1), 2, '%');
    R = mv_row(R, [tag ' HV gain NSGA-II over random, existing reference'], X.ge(s), 100 * (heA / heB - 1), 2, '%');
    gap = min(B.O(:, 2)) - min(A.O(:, 2));
    R = mv_row(R, [tag ' lowest cost: random minus NSGA-II'], X.gap(s), gap, 2, 'EUR/m2 BE');
    U = [A.O; B.O]; fu = mv_nd(U); nA = size(A.O, 1);
    R = mv_row(R, [tag ' union front size'], X.union(s), sum(fu), 0);
    R = mv_row(R, [tag ' union front points from NSGA-II'], X.unionN(s), sum(fu(1:nA)), 0);
    Fb = B.O(fb, :); Fa = A.O(fa, :); dom = 0;
    for i = 1:size(Fb, 1), dom = dom + any(all(Fa <= Fb(i, :), 2) & any(Fa < Fb(i, :), 2)); end
    R = mv_row(R, [tag ' random front points dominated by NSGA-II front'], X.randDom(s), dom, 0);
    [rhoB, rhoBo] = mv_spearman(B.O(:, 1), B.O(:, 2)); [rhoA, rhoAo] = mv_spearman(A.O(:, 1), A.O(:, 2));
    stat(s).seed = sd; stat(s).share60N = 100 * mean(A.O(:, 1) < 60); stat(s).share60R = 100 * mean(B.O(:, 1) < 60);
    stat(s).spearR = rhoB; stat(s).spearRordinal = rhoBo; stat(s).spearN = rhoA; stat(s).spearNordinal = rhoAo;
    stat(s).spanN = max(Fa(:, 1)) - min(Fa(:, 1)); stat(s).spanNrounded = max(round(Fa(:, 1), 2)) - min(round(Fa(:, 1), 2));
    stat(s).gap = gap; stat(s).ratio = size(A.O, 1) / size(B.O, 1); stat(s).thickN = 100 * gn.thickness / gn.distinct;
    stat(s).thickR = 100 * gr.thickness / gr.distinct; stat(s).hvgainW = 100 * (hwA / hwB - 1); stat(s).hvgainE = 100 * (heA / heB - 1);
    stat(s).frontN = sortrows(Fa); stat(s).frontR = sortrows(Fb);
    if s == 1
        % seed 42 random: the lowest-GWP and the lowest-cost candidates (5.4.2)
        [~, i1] = min(B.O(:, 1)); [~, i2] = min(B.O(:, 2));
        R = mv_row(R, 'seed 42 random lowest-GWP candidate: its cost', 205.40, B.O(i1, 2), 2, 'EUR/m2 BE');
        R = mv_row(R, 'seed 42 random lowest-cost candidate: its GWP', 58.25, B.O(i2, 1), 2, 'kg/m2 BE');
        % existing construction and tables 29/30
        R = mv_row(R, 'existing construction GWP (HV reference point)', 99.60, base(1), 2, 'kg/m2 BE');
        R = mv_row(R, 'existing construction initial installation cost', 278.70, base(2), 2, 'EUR/m2 BE');
        T30 = [51.60 -48.19 157.00 -43.67; 51.63 -48.16 145.20 -47.90; 51.97 -47.82 142.30 -48.94; ...
               52.29 -47.50 141.60 -49.19; 52.35 -47.44 135.30 -51.45; 52.93 -46.86 134.80 -51.63];
        T29 = {'EW-EXTF-016 (5)', 'EW-INSL-001 (120)', 'EW-CORE-004 (365)', 'EW-INTF-064 (15)'; ...
               'EW-EXTF-016 (5)', 'EW-INSL-002 (130)', 'EW-CORE-004 (365)', 'EW-INTF-004 (5)'; ...
               'EW-EXTF-016 (5)', 'EW-INSL-001 (120)', 'EW-CORE-004 (365)', 'EW-INTF-011 (15)'; ...
               'EW-EXTF-001 (15)', 'EW-INSL-001 (120)', 'EW-CORE-004 (365)', 'EW-INTF-004 (5)'; ...
               'EW-EXTF-001 (15)', 'EW-INSL-002 (130)', 'EW-CORE-004 (365)', 'EW-INTF-013 (3)'; ...
               'EW-EXTF-009 (15)', 'EW-INSL-002 (130)', 'EW-CORE-004 (365)', 'EW-INTF-013 (3)'};
        names = {'86', '1', '307', '314', '268', '226'};
        idx = find(fa); [~, o] = sort(A.O(idx, 1)); idx = idx(o);
        for q = 1:numel(idx)
            i = idx(q);
            R = mv_row(R, ['table 30 candidate ' names{q} ' GWP'], T30(q, 1), A.O(i, 1), 2, 'kg/m2 BE');
            R = mv_row(R, ['table 30 candidate ' names{q} ' GWP change'], T30(q, 2), 100 * (A.O(i, 1) / base(1) - 1), 2, '%');
            R = mv_row(R, ['table 30 candidate ' names{q} ' cost'], T30(q, 3), A.O(i, 2), 2, 'EUR/m2 BE');
            R = mv_row(R, ['table 30 candidate ' names{q} ' cost change'], T30(q, 4), 100 * (A.O(i, 2) / base(2) - 1), 2, '%');
            R = mv_row(R, ['table 29 candidate ' names{q} ' composition as saved (1 = same)'], 1, double(isequal(A.comp{i}, T29(q, :))), 0, '', strjoin(A.comp{i}, ' | '));
            T29mm = [505 505 505 505 513 513];
            R = mv_row(R, ['table 29 candidate ' names{q} ' total thickness'], T29mm(q), A.thick(i), 1, 'mm');
        end
        R = mv_row(R, '6 candidates: GWP reduction, smallest', 46.86, -100 * (max(A.O(idx, 1)) / base(1) - 1), 2, '%');
        R = mv_row(R, '6 candidates: GWP reduction, largest', 48.19, -100 * (min(A.O(idx, 1)) / base(1) - 1), 2, '%');
        R = mv_row(R, '6 candidates: thickness reduction, smallest', 87, 600 - max(A.thick(idx)), 0, 'mm');
        R = mv_row(R, '6 candidates: thickness reduction, largest', 95, 600 - min(A.thick(idx)), 0, 'mm');
        R = mv_row(R, 'NSGA-II seed 42 proposals before duplicate removal', 725, mv_num(A.raw.counts.proposals), 0);
    end
    if s == 2
        [~, i1] = min(B.O(:, 1));
        R = mv_row(R, 'seed 5 random lowest-GWP candidate GWP', 51.05, B.O(i1, 1), 2, 'kg/m2 BE');
        R = mv_row(R, 'seed 5 random lowest-GWP candidate cost', 200.40, B.O(i1, 2), 2, 'EUR/m2 BE');
        idx = find(fa); [~, j] = min(A.O(idx, 1)); i = idx(j);
        R = mv_row(R, 'seed 5 candidate 45 (lowest-GWP front point) GWP', 51.60, A.O(i, 1), 2, 'kg/m2 BE');
        R = mv_row(R, 'seed 5 candidate 45 cost', 206.80, A.O(i, 2), 2, 'EUR/m2 BE');
        R = mv_row(R, 'seed 5 candidate 45 GWP change', -48.19, 100 * (A.O(i, 1) / base(1) - 1), 2, '%');
        R = mv_row(R, 'seed 5 candidate 45 cost change', -25.80, 100 * (A.O(i, 2) / base(2) - 1), 2, '%');
        R = mv_row(R, 'seed 5 candidate 45 total thickness', 515, A.thick(i), 1, 'mm', strjoin(A.comp{i}, ' | '));
        R = mv_row(R, 'candidate 45 minus candidate 86 cost', 49.80, A.O(i, 2) - 157.00, 2, 'EUR/m2 BE');
        R = mv_row(R, 'seed 5 vs seed 42 HV difference', 0.28, 100 * (hwA / stat(1).hvA - 1), 2, '%');
    end
    if s == 3
        idx = find(fa); [~, j] = min(A.O(idx, 1)); i = idx(j);
        R = mv_row(R, 'seed 123 candidate 234 (lowest-GWP front point) GWP', 51.21, A.O(i, 1), 2, 'kg/m2 BE');
        R = mv_row(R, 'seed 123 candidate 234 cost', 162.20, A.O(i, 2), 2, 'EUR/m2 BE');
        R = mv_row(R, 'seed 123 candidate 234 GWP change', -48.58, 100 * (A.O(i, 1) / base(1) - 1), 2, '%');
        R = mv_row(R, 'seed 123 candidate 234 cost change', -41.80, 100 * (A.O(i, 2) / base(2) - 1), 2, '%');
        R = mv_row(R, 'seed 123 candidate 234 total thickness', 503, A.thick(i), 1, 'mm', strjoin(A.comp{i}, ' | '));
        R = mv_row(R, 'seed 123 HV below seed 42', -3.06, 100 * (hwA / stat(1).hvA - 1), 2, '%');
        R = mv_row(R, 'seed 123 HV below seed 5', -3.33, 100 * (hwA / stat(2).hvA - 1), 2, '%');
        th = A.thick(fa);
        R = mv_row(R, 'seed 123 front total thickness, smallest', 502.5, min(th), 1, 'mm');
        R = mv_row(R, 'seed 123 front total thickness, largest', 525, max(th), 1, 'mm');
    end
    stat(s).hvA = hwA; stat(s).hvB = hwB; stat(s).heA = heA; stat(s).heB = heB;
end

% ---- ranges quoted in the text (three seeds as printed; four-seed range reported as 'new') -------------
three = 1:3;
rng = @(v) [min(v) max(v)];
pairs = {'random outside-thickness share', [76.14 79.09], [stat.thickR]; ...
         'NSGA-II outside-thickness share', [41.93 47.39], [stat.thickN]; ...
         'usable ratio NSGA-II / random', [2.52 2.96], [stat.ratio]; ...
         'lowest cost gap random - NSGA-II', [14.20 14.90], [stat.gap]; ...
         'NSGA-II share of usable with GWP < 60', [46.20 50.63], [stat.share60N]; ...
         'random share of usable with GWP < 60', [3.13 5.00], [stat.share60R]; ...
         'Spearman GWP-cost, random usable (average ranks)', [0.34 0.42], [stat.spearR]; ...
         'NSGA-II front GWP span', [0.63 3.37], [stat.spanN]};
for k = 1:size(pairs, 1)
    v = pairs{k, 3}; r3 = rng(v(three)); r4 = rng(v);
    R = mv_row(R, [pairs{k, 1} ', 3 seeds, min'], pairs{k, 2}(1), r3(1), 2);
    R = mv_row(R, [pairs{k, 1} ', 3 seeds, max'], pairs{k, 2}(2), r3(2), 2);
    R = mv_row(R, [pairs{k, 1} ', 4 seeds, min'], NaN, r4(1), 2);
    R = mv_row(R, [pairs{k, 1} ', 4 seeds, max'], NaN, r4(2), 2);
end
for s = 1:ns
    R = mv_row(R, sprintf('seed %d front GWP span from rounded end values', seeds(s)), NaN, stat(s).spanNrounded, 2);
    R = mv_row(R, sprintf('seed %d Spearman random, ordinal ranks (earlier script)', seeds(s)), NaN, stat(s).spearRordinal, 2);
    R = mv_row(R, sprintf('seed %d Spearman NSGA-II usable (average ranks)', seeds(s)), NaN, stat(s).spearN, 2);
end
mv_write(R, 'check_search_results', struct('reference_point_rebuilt', refRebuilt, 'per_seed', stat));
end
