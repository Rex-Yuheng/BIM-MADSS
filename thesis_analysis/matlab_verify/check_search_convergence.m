function check_search_convergence()
%CHECK_SEARCH_CONVERGENCE  Block: alternative search, convergence per generation (thesis 4.4, 5.4.1, 5.4.3, A.7).
%   Rebuilds every NSGA-II generation from the run-store export (combinations asked per checkpoint cycle and
%   their saved objectives), then per generation: distinct combinations, usable candidates and hypervolume of
%   the usable set with the fixed reference point (204.47, 699.93). Applies the stop rule of 4.4 (10
%   generations, or HV change below 1 % over the last 5 generations: (HV_g - HV_g-5) / HV_g-5 < 1 %) and
%   checks the generation-wise statements of the text. Seeds 42/5/123/579.
addpath(fullfile(fileparts(mfilename('fullpath')), 'common'));
P = mv_paths();
REFW = [204.47 699.93];
seeds = P.seeds;
cut = [Inf 10 10 10];
randFinal = zeros(1, 4);
for s = 1:4
    B = mv_load_search(P.rand{s}); randFinal(s) = mv_hv(B.O(mv_nd(B.O), :), REFW);
end
R = []; tab = struct();
for s = 1:4
    sd = seeds(s); tag = sprintf('seed %d', sd);
    r = mv_store_run(sd, 'nsga2', cut(s));
    ng = numel(r.gen);
    hv = zeros(1, ng); us = zeros(1, ng); di = zeros(1, ng);
    for g = 1:ng
        hv(g) = mv_hv(r.gen(g).O, REFW); us(g) = r.gen(g).usable; di(g) = r.gen(g).distinct;
    end
    % stop rule
    stopAt = NaN;
    for g = 6:ng
        if (hv(g) - hv(g - 5)) / hv(g - 5) < 0.01, stopAt = g; break, end
    end
    % compare with the saved per-generation extract of the system (hv_by_generation)
    if sd == 42
        H = jsondecode(fileread(fullfile(P.ev, 'convergence_seed42', 'nsga2_hv_by_generation.json')));
    else
        H = jsondecode(fileread(fullfile(P.ev, 'convergence_5seeds_10gen', sprintf('seed%d', sd), 'nsga2_hv_by_generation.json')));
    end
    mx = 0;
    for g = 1:min(ng, numel(H))
        mx = max([mx, abs(H(g).hv - hv(g)), abs(H(g).usable - us(g)), abs(H(g).distinct - di(g))]);
    end
    R = mv_row(R, [tag ' max |rebuilt - saved| over generations (HV, usable, distinct)'], 0, mx, 1);
    t1 = [9 9 11 NaN]; tStop = [8 NaN NaN NaN];
    R = mv_row(R, [tag ' first generation: usable of 64'], t1(s), us(1), 0);
    R = mv_row(R, [tag ' generation at which the stop rule is met (NaN = not met)'], tStop(s), stopAt, 0);
    if s == 1
        R = mv_row(R, 'seed 42 HV generation 1', 65518, hv(1), 0);
        R = mv_row(R, 'seed 42 HV generation 3', 85566, hv(3), 0);
        R = mv_row(R, 'seed 42 HV generation 3 share of final', 99, 100 * hv(3) / hv(end), 0, '%');
        R = mv_row(R, 'seed 42 HV generation 8', 86385, hv(8), 0);
        R = mv_row(R, 'seed 42 HV change generation 3 -> 8', 0.96, 100 * (hv(8) / hv(3) - 1), 2, '%');
        R = mv_row(R, 'seed 42 distinct after the stop (all asked)', 570, di(end), 0);
        R = mv_row(R, 'seed 42 generation 4 usable', 125, us(4), 0);
        R = mv_row(R, 'seed 42 generation 4 HV', 85570, hv(4), 0);
    end
    if s == 2
        R = mv_row(R, 'seed 5 HV change generation 5 -> 10', 1.09, 100 * (hv(10) / hv(5) - 1), 2, '%');
        R = mv_row(R, 'seed 5 HV generation 4 share of final', 98.9, 100 * hv(4) / hv(10), 1, '%');
    end
    if s == 3
        R = mv_row(R, 'seed 123 HV change generation 5 -> 10', 1.51, 100 * (hv(10) / hv(5) - 1), 2, '%');
    end
    if s == 4
        R = mv_row(R, 'seed 579 HV change generation 5 -> 10', NaN, 100 * (hv(10) / hv(5) - 1), 2, '%');
    end
    % first generation whose HV exceeds the final HV of same-budget random sampling
    gx = find(hv > randFinal(s), 1);
    thesisGen = [4 4 3 NaN]; thesisUs = [125 111 89 NaN];
    if isempty(gx), gx = NaN; ux = NaN; else, ux = us(gx); end
    R = mv_row(R, [tag ' first generation with HV above random final HV'], thesisGen(s), gx, 0, '', ...
        sprintf('random final HV %.1f', randFinal(s)));
    R = mv_row(R, [tag ' usable candidates at that generation'], thesisUs(s), ux, 0);
    tab(s).seed = sd; tab(s).hv = hv; tab(s).usable = us; tab(s).distinct = di; tab(s).stop = stopAt;
    tab(s).randFinalHV = randFinal(s);
    fprintf('%s per generation HV: %s\n', tag, sprintf('%.1f ', hv));
    fprintf('%s per generation usable: %s | distinct: %s\n', tag, sprintf('%d ', us), sprintf('%d ', di));
end
mv_write(R, 'check_search_convergence', struct('per_seed', tab));
end
