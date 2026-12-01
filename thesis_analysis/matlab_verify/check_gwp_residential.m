function check_gwp_residential()
%CHECK_GWP_RESIDENTIAL  Block: GWP of the residential model, 288 components (thesis 3.4.3-3.4.4 eq. 3.1-3.4,
%   5.3.1, 5.3.3 table 27, 5.5 table 33, A.9 table 43). For the baseline and the multi-material variant it
%   recomputes every sub-component position independently of the MAS calculation:
%       initial  A1-A3 = q * F_A                      (q = native Revit quantity in the factor's unit)
%       B4       = N * q * (F_A + F_C)                (each replacement: new batch A1-A3 + removed batch C)
%       end      C3, C4 = q * F_C3, q * F_C4          (batch in place at year 50)
%       N = max(0, ceil(50 / L) - 1) for an exact BBSR life L, N = 0 for 'at least 50 years'
%   F_A, F_C3, F_C4 per unit from the material package V2.2 (declared module values / reference amount; for
%   a fixed reinforced-concrete recipe the sum of constituent quantity x constituent factor). Declared C3/C4
%   are included, module D is not. Then sums per component, per category and for the building and compares
%   with the system and with the thesis; the variant is compared component by component with the baseline.
addpath(fullfile(fileparts(mfilename('fullpath')), 'common'));
P = mv_paths();
LIB = library(P.materials);
R = []; res = struct();
B = recompute(P.res_slots_baseline, P.res_baseline, LIB, {'EW-EXTF-016', 'EW-INSL-023', 'EW-CORE-030', 'EW-INTF-008'});
V = recompute(P.res_slots_variant, P.res_variant, LIB, {});
cats = {'floor', 'roof', 'external_wall', 'foundation', 'internal_wall', 'window'};
% ---- per-position and per-component agreement with the system -------------------------------------
for X = {'baseline', B; 'variant', V}'
    tag = X{1}; S = X{2};
    R = mv_row(R, [tag ': components recomputed'], 288, numel(S.comp), 0);
    R = mv_row(R, [tag ': sub-component positions recomputed'], 573, numel(S.slot), 0);
    R = mv_row(R, [tag ': max |position GWP - system| (kg)'], 0, max(abs([S.slot.g] - [S.slot.sys])), 6, 'kg CO2-eq');
    R = mv_row(R, [tag ': max |component GWP - system component result| (kg)'], 0, max(abs([S.comp.g] - [S.comp.sys])), 6, 'kg CO2-eq');
    R = mv_row(R, [tag ': positions with an undetermined service life (lower bound below 50 years)'], 0, sum(isnan([S.slot.n])), 0);
    R = mv_row(R, [tag ': positions whose replacement count differs from the system schedule'], 0, sum([S.slot.n] ~= [S.slot.nsys]), 0);
    R = mv_row(R, [tag ': building = sum of 288 components, |difference|'], 0, abs(sum([S.comp.g]) - S.building), 6, 'kg CO2-eq');
end
% ---- baseline totals (5.3.1, tables 27, 33) ------------------------------------------------------------
G = sum([B.comp.g]);
R = mv_row(R, 'building 50-year GWP, baseline', 326150.43, G, 2, 'kg CO2-eq');
mods = sum(reshape([B.slot.mod], 4, []), 2);
tm = [244635.38 32744.93 45055.05 3715.07]; mn = {'A1-A3', 'B4', 'C3', 'C4'};
for k = 1:4, R = mv_row(R, ['baseline module ' mn{k}], tm(k), mods(k), 2, 'kg CO2-eq'); end
t27b = [99913.44 59971.22 57186.24 50427.27 35629.19 23023.06];
t27v = [87451.04 69208.30 82738.13 44461.64 56036.80 23023.06];
t27c = [-12.47 15.40 44.68 -11.83 57.28 0.00];
t33A = [690.4 363.5 556.3 383.2 920.6 286.7]; t33i = [144.72 164.97 102.80 131.61 38.70 80.31];
t33y = [1.74 1.04 0.99 0.88 0.62 0.40]; t33s = [30.63 18.39 17.53 15.46 10.92 7.06];
GFA = 1149.5; Atot = 0;
for k = 1:6
    inB = strcmp({B.comp.cat}, cats{k}); inV = strcmp({V.comp.cat}, cats{k});
    gb = sum([B.comp(inB).g]); gv = sum([V.comp(inV).g]); A = sum([B.comp(inB).area]); Atot = Atot + A;
    R = mv_row(R, ['table 27/33 baseline ' cats{k}], t27b(k), gb, 2, 'kg CO2-eq');
    R = mv_row(R, ['table 27 variant ' cats{k}], t27v(k), gv, 2, 'kg CO2-eq');
    R = mv_row(R, ['table 27 change ' cats{k}], t27c(k), 100 * (gv / gb - 1), 2, '%');
    R = mv_row(R, ['table 33 reference area ' cats{k}], t33A(k), A, 1, 'm2 BE');
    R = mv_row(R, ['table 33 GWP per m2 BE ' cats{k}], t33i(k), gb / A, 2, 'kg CO2-eq/m2 BE');
    R = mv_row(R, ['table 33 annual GWP per m2 GFA ' cats{k}], t33y(k), gb / GFA / 50, 2, 'kg CO2-eq/(m2 a)');
    R = mv_row(R, ['table 33 share of building ' cats{k}], t33s(k), 100 * gb / G, 2, '%');
    res.(cats{k}) = [gb gv A];
end
R = mv_row(R, 'table 33 reference area total', 3200.7, Atot, 1, 'm2 BE');
R = mv_row(R, 'table 33 annual GWP total', 5.67, G / GFA / 50, 2, 'kg CO2-eq/(m2 a)');
R = mv_row(R, 'internal wall per-m2 GWP / roof per-m2 GWP', 23.46, 100 * (res.internal_wall(1) / res.internal_wall(3)) / (res.roof(1) / res.roof(3)), 2, '%');
% ---- variant (5.3.3) ------------------------------------------------------------------------------------
Gv = sum([V.comp.g]);
R = mv_row(R, 'building 50-year GWP, variant', 362918.97, Gv, 2, 'kg CO2-eq');
R = mv_row(R, 'variant minus baseline', 36768.54, Gv - G, 2, 'kg CO2-eq');
R = mv_row(R, 'variant change', 11.27, 100 * (Gv / G - 1), 2, '%');
[tf, j] = ismember({V.comp.id}, {B.comp.id});
R = mv_row(R, 'variant components found in the baseline', 288, sum(tf), 0);
dg = abs([V.comp(tf).g] - [B.comp(j(tf)).g]);
changed = dg > 1e-9;
R = mv_row(R, 'components whose GWP changed', 136, sum(changed), 0);
win = strcmp({V.comp(tf).cat}, 'window');
R = mv_row(R, 'window glazings unchanged (equal to the baseline)', 152, sum(win & ~changed), 0);
R = mv_row(R, 'changed components that are windows', 0, sum(win & changed), 0);
mv_write(R, 'check_gwp_residential', struct('categories', res, 'baseline_modules', mods'));
end

% =========================================================================================================
function LIB = library(file)
d = jsondecode(fileread(file)); r = d.records; if isstruct(r), r = num2cell(r); end
LIB = containers.Map();
for i = 1:numel(r)
    x = r{i}; e = x.data.profile.ENV_candidate;
    F = [0 0 0];                                   % A1-A3, C3, C4 per reference unit
    if isfield(e, 'modules') && isstruct(e.modules)
        ref = mv_num(e.native_reference_amount_literal); if isnan(ref), ref = 1; end
        F = modvals(e.modules) / ref;
    elseif isfield(e, 'component_references') && ~isempty(e.component_references)
        cr = e.component_references; if isstruct(cr), cr = num2cell(cr); end
        for k = 1:numel(cr)
            c = cr{k}; ref = mv_num(c.native_reference_amount_literal); if isnan(ref), ref = 1; end
            F = F + mv_num(c.contribution_quantity.value_literal) * modvals(c.modules) / ref;
        end
    end
    u = x.data.Uses; if isstruct(u), u = num2cell(u); end
    life = struct('exact', NaN, 'min', NaN, 'comp', '');
    for k = 1:numel(u)
        sl = u{k}.service_life;
        cp = field(u{k}, 'component'); if isempty(cp), cp = ''; end
        ex = mv_num(field(sl, 'exact_years')); mn = mv_num(field(sl, 'minimum_years'));
        if isnan(ex) && isnan(mn) && isfield(sl, 'own_function_boundary')   % BBSR row stored with its own boundary
            b = sl.own_function_boundary;
            ex = mv_num(field(b, 'exact_service_life_years')); mn = mv_num(field(b, 'lower_bound_inclusive_years'));
        end
        life(k) = struct('exact', ex, 'min', mn, 'comp', cp);
    end
    LIB(x.permanent_id) = struct('F', F, 'life', life);
end
end

function v = field(s, f)
if isfield(s, f), v = s.(f); else, v = []; end
end

function F = modvals(m)
% declared value of A1-A3, C3, C4 (any state carrying a number; 'not_declared' / 'excluded' count 0)
names = {'A1_A3', 'C3', 'C4'}; F = [0 0 0];
for k = 1:3
    if ~isfield(m, names{k}), continue, end
    x = m.(names{k});
    if isfield(x, 'state') && any(strcmp(x.state, {'not_declared', 'excluded'})), continue, end
    v = NaN;
    if isfield(x, 'value_literal'), v = mv_num(x.value_literal); end
    if isnan(v) && isfield(x, 'values') && ~isempty(x.values)
        vv = x.values; if iscell(vv), vv = vv{1}; else, vv = vv(1); end
        v = mv_num(vv.value_literal);
    end
    if ~isnan(v), F(k) = v; end
end
end

function S = recompute(slotFile, assessFile, LIB, wall01)
D = jsondecode(fileread(slotFile)); rows = D.rows; if isstruct(rows), rows = num2cell(rows); end
A = jsondecode(fileread(assessFile)); ci = A.component_instances; if isstruct(ci), ci = num2cell(ci); end
area = containers.Map(); sysc = containers.Map(); cat = containers.Map();
for i = 1:numel(ci)
    c = ci{i};
    if isfield(c, 'component_reference_area') && isstruct(c.component_reference_area)
        area(c.instance_id) = mv_num(c.component_reference_area.value_lexeme);
    end
end
% group rows by job; for a component with several jobs (wall 01 also has search evaluations) keep the job
% whose materials are the model's (wall01 list), all jobs of one component must otherwise agree
jobs = cellfun(@(r) r.job, rows, 'UniformOutput', false);
comps = cellfun(@(r) r.component, rows, 'UniformOutput', false);
uc = unique(comps);
keep = false(numel(rows), 1);
for i = 1:numel(uc)
    idx = find(strcmp(comps, uc{i})); uj = unique(jobs(idx), 'stable');
    if numel(uj) > 1
        pick = '';
        for j = 1:numel(uj)
            pids = cellfun(@(r) r.permanent_id, rows(idx(strcmp(jobs(idx), uj{j}))), 'UniformOutput', false);
            pids = pids(~cellfun(@isempty, pids));
            if ~isempty(wall01) && isequal(sort(pids(:)), sort(wall01(:))), pick = uj{j}; break, end
        end
        keep(idx(strcmp(jobs(idx), pick))) = true;
    else
        keep(idx) = true;
    end
end
rows = rows(keep);
slot = struct('comp', {}, 'pid', {}, 'g', {}, 'sys', {}, 'n', {}, 'nsys', {}, 'mod', {});
for i = 1:numel(rows)
    r = rows{i};
    if isempty(r.permanent_id), continue, end
    m = LIB(r.permanent_id);
    q = r.converted_qty / r.declared_flow;
    life = m.life(1);
    for k = 1:numel(m.life), if strcmp(m.life(k).comp, r.category), life = m.life(k); end, end
    % eq. 3.1 / EN 15978: N = ceil(T/L) - 1 for an exact life; a lower bound >= 50 years gives no
    % replacement; a lower bound below 50 years leaves the schedule undetermined (NaN, reported as missing)
    if ~isnan(life.exact), n = max(0, ceil(50 / life.exact) - 1);
    elseif ~isnan(life.min) && life.min >= 50, n = 0;
    else, n = NaN; end
    FA = m.F(1); FC = m.F(2) + m.F(3);
    md = [q * FA, n * q * (FA + FC), q * m.F(2), q * m.F(3)];
    ev = r.events; if iscell(ev), ev = [ev{:}]; end
    slot(end + 1) = struct('comp', r.component, 'pid', r.permanent_id, 'g', sum(md), 'sys', mv_num(r.slot_total), ...
        'n', n, 'nsys', numel(ev), 'mod', md); %#ok<AGROW>
    sysc(r.component) = mv_num(r.component_total); cat(r.component) = r.category;
end
ids = unique({slot.comp});
comp = struct('id', {}, 'cat', {}, 'g', {}, 'sys', {}, 'area', {});
for i = 1:numel(ids)
    s = strcmp({slot.comp}, ids{i}); a = NaN; if isKey(area, ids{i}), a = area(ids{i}); end
    comp(end + 1) = struct('id', ids{i}, 'cat', cat(ids{i}), 'g', sum([slot(s).g]), 'sys', sysc(ids{i}), 'area', a); %#ok<AGROW>
end
S.slot = slot; S.comp = comp;
S.building = mv_num(A.building.metrics.ENV.value_lexeme);
end
