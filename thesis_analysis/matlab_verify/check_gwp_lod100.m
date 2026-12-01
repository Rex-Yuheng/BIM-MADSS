function check_gwp_lod100()
%CHECK_GWP_LOD100  Block: GWP of the four walls of the LOD 100 wall model (thesis 3.4.3-3.4.4 eq. 3.1-3.4,
%   5.2.1, table 22, table 23, 5.2.4, A.9 table 43). Independent of the MAS calculation:
%       G_j = q_j * (A1-A3 + selected C3/C4) * (1 + N_j),  N_j = max(0, ceil(T / L_j) - 1), T = 50 years
%   q_j = Revit native layer quantity (volume for m3 factors, area for m2 factors) read by the model capture,
%   factors and BBSR service life from the material library (a service life given as 'at least 50' gives
%   N = 0). Module D is not included. Compares each wall and the sum with the system result, the wall-04
%   sub-component breakdown per m2 BE (table 23) and the local update of wall 01 (EW-INTF-008 -> EW-INTF-072
%   on the unchanged 15 mm layer volume, 5.2.4).
addpath(fullfile(fileparts(mfilename('fullpath')), 'common'));
P = mv_paths();
lib = jsondecode(fileread(P.lod100_library)); lib = lib.records; if isstruct(lib), lib = num2cell(lib); end
L = containers.Map();
for i = 1:numel(lib), L(lib{i}.permanent_id) = lib{i}; end
det = jsondecode(fileread(P.lod100_details));
ass = jsondecode(fileread(P.lod100_assessment));
ci = ass.component_instances; if isstruct(ci), ci = num2cell(ci); end
R = []; walls = struct('name', {}, 'gwp', {}, 'sys', {}, 'area', {}, 'layers', {});
ids = fieldnames(det);
thesisWall = containers.Map({'External wall 01', 'External wall 02', 'External wall 03', 'External wall 04'}, ...
    {6791.32, 11038.06, 27980.58, 25875.62});
for k = 1:numel(ci)
    c = ci{k};
    if ~strcmp(c.display_group, 'external_wall'), continue, end
    key = ids{strcmp(ids, matlab.lang.makeValidName(c.instance_id))};
    ls = {}; ls = collect(det.(key), ls);
    seen = containers.Map(); lay = struct('pid', {}, 'q', {}, 'unit', {}, 'f', {}, 'n', {}, 'g', {});
    for j = 1:numel(ls)
        l = ls{j}; kk = jsonencode(l.native_layer_indices);
        src = l; if isfield(l, 'material'), src = l.material; end
        tok = regexp(jsonencode(src), '[A-Z]{2}-[A-Z]{4}-\d{3}', 'match', 'once');
        if isempty(tok) || ~isKey(L, tok) || isKey(seen, kk), continue, end
        seen(kk) = true;
        r = L(tok); ref = r.environment.reference.unit;
        if strcmp(ref, 'm3'), q = mv_num(l.volume.si.lexeme); else, q = mv_num(l.area.si.lexeme); end
        [f, n] = factors(r);
        lay(end + 1) = struct('pid', tok, 'q', q, 'unit', ref, 'f', f, 'n', n, 'g', q * f * (1 + n)); %#ok<AGROW>
    end
    gw = sum([lay.g]); sys = mv_num(c.metrics.ENV.known_subtotal.value_lexeme);
    A = NaN; if isfield(c, 'component_reference_area'), A = mv_num(c.component_reference_area.value_lexeme); end
    walls(end + 1) = struct('name', c.display_name, 'gwp', gw, 'sys', sys, 'area', A, 'layers', lay); %#ok<AGROW>
end
[~, o] = sort({walls.name}); walls = walls(o);
for w = walls
    R = mv_row(R, ['table 22 ' w.name ' independent GWP'], thesisWall(w.name), w.gwp, 2, 'kg CO2-eq');
    R = mv_row(R, ['table 43 ' w.name ' |independent - BIM-MADSS| < 1E-10 (1 = yes)'], 1, double(abs(w.gwp - w.sys) < 1e-10), 0, '', ...
        sprintf('difference %.2e kg', w.gwp - w.sys));
end
R = mv_row(R, 'table 22 four walls total', 71685.57, sum([walls.gwp]), 2, 'kg CO2-eq');
% table 23: wall 04 per m2 BE (reference area = the wall's m2 layer quantity if no saved area)
w4 = walls(strcmp({walls.name}, 'External wall 04'));
A4 = w4.area; if isnan(A4), A4 = w4.layers(strcmp({w4.layers.unit}, 'm2')).q; A4 = A4(1); end
t23 = containers.Map({'EW-INTF-064', 'EW-CORE-049', 'EW-INSL-052', 'EW-EXTF-016'}, {1.71, 54.21, 8.72, 3.85});
for l = w4.layers
    R = mv_row(R, sprintf('table 23 wall 04 %s per m2 BE', l.pid), t23(l.pid), l.g / A4, 2, 'kg CO2-eq/m2 BE');
end
core = w4.layers(startsWith({w4.layers.pid}, 'EW-CORE')).g;
R = mv_row(R, 'wall 04 core structure share', 79.15, 100 * core / w4.gwp, 2, '%');
% local update of wall 01
w1 = walls(strcmp({walls.name}, 'External wall 01'));
A1 = w1.area; if isnan(A1), A1 = w1.gwp / 77.91822696483167; end
old = w1.layers(strcmp({w1.layers.pid}, 'EW-INTF-008'));
[f72, n72] = factors(L('EW-INTF-072'));
new = old.q * f72 * (1 + n72);
after = w1.gwp - old.g + new;
R = mv_row(R, '5.2.4 wall 01 before, per m2 BE', 77.92, w1.gwp / A1, 2, 'kg CO2-eq/m2 BE');
R = mv_row(R, '5.2.4 wall 01 after (EW-INTF-072 on the 15 mm layer), per m2 BE', 102.58, after / A1, 2, 'kg CO2-eq/m2 BE');
R = mv_row(R, 'wall 01 interior finish EW-INTF-072 per m2 BE (run record 30.44)', NaN, new / A1, 2, 'kg CO2-eq/m2 BE');
upd = jsondecode(fileread(fullfile(P.lod100_update, 'numbers_after.json')));
R = mv_row(R, 'wall 01 after: |independent - system run t41|', 0, abs(after - mv_num(upd.walls(1).gwp_kg)), 6, 'kg CO2-eq');
R = mv_row(R, 'model total after update', NaN, sum([walls.gwp]) - w1.gwp + after, 2, 'kg CO2-eq', 'run record 73,834.67');
mv_write(R, 'check_gwp_lod100', struct('walls', walls));
end

function out = collect(o, out)
% all layer records (structs carrying native_layer_indices and a volume or area) anywhere in o
if isstruct(o)
    for e = 1:numel(o)
        s = o(e);
        if isfield(s, 'native_layer_indices') && (isfield(s, 'volume') || isfield(s, 'area')), out{end + 1} = s; end %#ok<AGROW>
        fn = fieldnames(s);
        for i = 1:numel(fn), out = collect(s.(fn{i}), out); end
    end
elseif iscell(o)
    for i = 1:numel(o), out = collect(o{i}, out); end
end
end

function [f, n] = factors(r)
m = r.environment.modules; f = 0;
for k = {'A1_A3', 'C3', 'C4'}
    if isfield(m, k{1}) && strcmp(m.(k{1}).state, 'declared'), f = f + mv_num(m.(k{1}).value); end
end
c = r.service_life.cases; if iscell(c), c = c{1}; else, c = c(1); end
if strcmp(c.years_type, 'at_least') && c.years >= 50, n = 0; else, n = max(0, ceil(50 / c.years) - 1); end
end
