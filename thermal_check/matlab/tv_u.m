function [U, RT, Rsi, Rse] = tv_u(category, L, boundary, countVent, dUg)
%TV_U  U value by DIN 4108-4:2017-03 / DIN EN ISO 6946: U = 1/(Rsi + sum(d/lambda) + Rse). NaN = not computable.
%   Window: Ug,BW = Ug + dUg (glazing only). Rsi 0.10 up / 0.13 horizontal / 0.17 down; Rse 0.04 outside air,
%   0 ground, Rse = Rsi against an indoor space or behind a ventilated layer. Layers 'negligible', 'not_counted'
%   and those outside a ventilated layer add nothing (unless countVent).
if nargin < 4, countVent = false; end
if nargin < 5, dUg = 0; end
RT = NaN; Rsi = NaN; Rse = NaN; U = NaN;
st = {L.status};
if strcmp(category, 'window')
    g = find(strcmp(st, 'original') | strcmp(st, 'supplemented'));
    if numel(g) == 1 && ~isnan(L(g).lam), U = L(g).lam + dUg; end
    return
end
switch category
    case {'roof'}, Rsi = 0.10;
    case {'floor', 'foundation'}, Rsi = 0.17;
    otherwise, Rsi = 0.13;
end
vent = any(strcmp(st, 'outside_thermal_layer')) && ~countVent;
if strcmp(boundary, 'ground')
    Rse = 0;
elseif any(strcmp(boundary, {'heated_space', 'unheated_space'})) || vent
    Rse = Rsi;
else
    Rse = 0.04;
end
RT = Rsi + Rse;
for i = 1:numel(L)
    s = L(i).status;
    if any(strcmp(s, {'negligible', 'not_counted'})), continue, end
    if strcmp(s, 'outside_thermal_layer')
        if countVent && L(i).lam > 0 && ~isnan(L(i).d), RT = RT + L(i).d / L(i).lam; end
        continue
    end
    if strcmp(s, 'unavailable') || isnan(L(i).d) || isnan(L(i).lam), RT = NaN; return, end
    RT = RT + L(i).d / L(i).lam;
end
U = 1 / RT;
end
