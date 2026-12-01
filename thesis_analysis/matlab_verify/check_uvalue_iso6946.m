function check_uvalue_iso6946()
%CHECK_UVALUE_ISO6946  Block: U values of the external-wall search candidates (thesis 3.5.1 eq. 3.15, table 15,
%   table 30, A.5, A.7). Independent of the MAS thermal module:
%       R_j = d_j / lambda_j,  R_tot = R_si + sum R_j + R_se,  U = 1 / R_tot   (ISO 6946:2017, 6.7 and 6.8)
%   External wall: R_si 0.13 (horizontal), R_se 0.04 (outside air) (ISO 6946:2017 table 7); behind a well
%   ventilated layer that layer and everything outside it are not counted and R_se = R_si (ISO 6946:2017 6.9,
%   thesis table 15). Paints: thermal resistance negligible.
%   lambda: source value first, else the DIN 4108-4 table value at its unfavourable end (A.5), read from the
%   lambda catalogue (data file). Layer thickness = registered thickness of the candidate's material options.
%   Checks: existing construction and the 6 seed-42 front candidates (table 30: U, layer resistance), seed-5
%   candidate 45 and seed-123 candidate 234 (A.7: 0.17), U <= 0.28 (GModG annex 1 reference building), and
%   layer resistance >= 1.2 / 1.75 m2K/W (DIN 4108-2 minimum, heavy / light).
addpath(fullfile(fileparts(mfilename('fullpath')), 'common'));
P = mv_paths();
RSI = 0.13; RSE = 0.04; U_REF = 0.28;
cat = jsondecode(fileread(P.lambda_catalogue)); cat = cat.entries;
R = [];
% candidates: [name, file index, selector]
A = mv_load_search(P.nsga{1});
fa = find(mv_nd(A.O)); [~, o] = sort(A.O(fa, 1)); fa = fa(o);
ib = find(strcmp(A.keys, A.baseKey));
rows = [{'existing construction', A.comp{ib}, 0.103, 9.52}; ...
        {'candidate 86', A.comp{fa(1)}, 0.190, 5.09}; {'candidate 1', A.comp{fa(2)}, 0.183, 5.29}; ...
        {'candidate 307', A.comp{fa(3)}, 0.192, 5.05}; {'candidate 314', A.comp{fa(4)}, 0.192, 5.05}; ...
        {'candidate 268', A.comp{fa(5)}, 0.183, 5.30}; {'candidate 226', A.comp{fa(6)}, 0.183, 5.30}];
B = mv_load_search(P.nsga{2}); f = find(mv_nd(B.O)); [~, j] = min(B.O(f, 1));
rows(end + 1, :) = {'seed 5 candidate 45', B.comp{f(j)}, 0.17, NaN};
C = mv_load_search(P.nsga{3}); f = find(mv_nd(C.O)); [~, j] = min(C.O(f, 1));
rows(end + 1, :) = {'seed 123 candidate 234', C.comp{f(j)}, 0.17, NaN};
out = struct('name', {}, 'layers', {}, 'U', {}, 'Rlayers', {}, 'Ufav', {}, 'lambda', {}, 'status', {});
for k = 1:size(rows, 1)
    comp = rows{k, 2};                                   % exterior, insulation, core, interior
    [U, Rl, lam, st] = uvalue(cat, comp, 'conservative', RSI, RSE);
    Uf = uvalue(cat, comp, 'favourable', RSI, RSE);
    out(k) = struct('name', rows{k, 1}, 'layers', strjoin(comp, ' | '), 'U', U, 'Rlayers', Rl, 'Ufav', Uf, 'lambda', lam, 'status', {st});
    R = mv_row(R, [rows{k, 1} ' U'], rows{k, 3}, U, 3 - (k > 7), 'W/(m2K)', strjoin(comp, ' | '));
    if ~isnan(rows{k, 4})
        R = mv_row(R, [rows{k, 1} ' layer thermal resistance'], rows{k, 4}, Rl, 2, 'm2K/W');
    end
    R = mv_row(R, [rows{k, 1} ' U with favourable lambda end (sensitivity)'], NaN, Uf, 4, 'W/(m2K)');
    Ud = uvalue(cat, comp, 'lambdaD_tab2', RSI, RSE);
    R = mv_row(R, [rows{k, 1} ' U if insulation value is lambda_D (DIN 4108-4 tab. 2, sensitivity)'], NaN, Ud, 4, 'W/(m2K)');
    R = mv_row(R, [rows{k, 1} ' U <= 0.28 also in that case (1 = yes)'], 1, double(Ud <= U_REF), 0);
    R = mv_row(R, [rows{k, 1} ' U <= 0.28 (1 = yes)'], 1, double(U <= U_REF), 0);
    R = mv_row(R, [rows{k, 1} ' layer resistance >= 1.75 (1 = yes)'], 1, double(Rl >= 1.75), 0);
end
mv_write(R, 'check_uvalue_iso6946', struct('options', out, 'Rsi', RSI, 'Rse', RSE, 'catalogue', P.lambda_catalogue));
end

function [U, Rl, lam, st] = uvalue(cat, comp, scenario, RSI, RSE)
n = numel(comp); lam = nan(1, n); st = cell(1, n); d = nan(1, n);
for i = 1:n
    t = regexp(comp{i}, '^(\S+) \(([\d.]+)\)$', 'tokens', 'once');
    pid = t{1}; d(i) = str2double(t{2}) / 1000;
    e = cat.(matlab.lang.makeValidName(pid));
    st{i} = e.status; lam(i) = mv_num(e.value);
    if strcmp(scenario, 'favourable') && strcmp(e.status, 'supplemented') && isfield(e, 'favourable_value')
        lam(i) = mv_num(e.favourable_value);
    end
    % sensitivity: insulation source value read as the nominal value lambda_D of a product to a harmonised
    % European standard (MW EN 13162, EPS EN 13163, XPS EN 13164, PU EN 13165); design value per
    % DIN 4108-4:2020-11 table 2, footnote a: lambda_B = lambda_D x 1.03, at least + 0.001 W/(m K)
    if strcmp(scenario, 'lambdaD_tab2') && strcmp(e.status, 'original') && isfield(e, 'material_class_id') && ...
            any(strcmp(e.material_class_id, {'expanded_polystyrene', 'extruded_polystyrene', 'mineral_wool', ...
            'polyurethane_foam'}))
        lam(i) = max(1.03 * lam(i), lam(i) + 0.001);
    end
end
% order: exterior (1) ... interior (4); a ventilated layer drops itself and everything outside it
vent = find(strcmp(st, 'outside_thermal_layer'), 1, 'last');
use = true(1, n); rse = RSE;
if ~isempty(vent), use(1:vent) = false; rse = RSI; end
use(strcmp(st, 'negligible') | strcmp(st, 'not_counted')) = false;
Rl = sum(d(use) ./ lam(use));
U = 1 / (RSI + Rl + rse);
end
