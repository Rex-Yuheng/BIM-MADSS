function L = tv_layers(CAT, pids, mm, scenario, opt)
%TV_LAYERS  Layers of one component under a value scenario (independent of MAS, data from the catalogue only).
%   pids: cell of permanent ids, mm: thickness in mm (NaN = missing).
%   scenario: 'conservative' (MAS default) | 'favourable' | 'original_only' (no supplemented value: such a layer is
%   not counted, a window without its own Ug has no U) | 'din_only_conservative' | 'din_only_favourable' |
%   'original_as_lambda_D' (insulation source value read as declared lambda_D; opt.factor 'din2017' or a number).
%   opt.thickness_factor scales insulation thickness. Returns struct array: status, d [m], lam, quantity, cls.
if nargin < 5, opt = struct(); end
if ~isfield(opt, 'factor'), opt.factor = []; end
if ~isfield(opt, 'thickness_factor'), opt.thickness_factor = 1; end
INS = {'expanded_polystyrene', 'extruded_polystyrene', 'mineral_wool', 'polyurethane_foam', 'wood_fibre_insulation', 'cellular_glass_gravel'};
L = struct('status', {}, 'd', {}, 'lam', {}, 'quantity', {}, 'cls', {});
for i = 1:numel(pids)
    k = tv_key(pids{i});
    d = mm(i) / 1000;
    if ~isKey(CAT, k)
        L(end + 1) = struct('status', 'unavailable', 'd', NaN, 'lam', NaN, 'quantity', '', 'cls', ''); %#ok<AGROW>
        continue
    end
    e = CAT(k); st = e.status; lam = e.value;
    if any(strcmp(e.cls, INS)), d = d * opt.thickness_factor; end
    switch st
        case {'negligible', 'outside_thermal_layer'}
            % kept with its value for the ventilated-layer stress case
        otherwise
            switch scenario
                case 'conservative'
                case 'favourable'
                    if strcmp(st, 'supplemented'), lam = e.fav; end
                case 'original_only'
                    if strcmp(st, 'supplemented')
                        if strcmp(e.quantity, 'Ug_W_m2K'), st = 'unavailable'; else, st = 'not_counted'; end
                        lam = NaN;
                    end
                case 'din_only_conservative'
                    if strcmp(st, 'original') && ~isnan(e.sup_value), lam = e.sup_value; end
                    st = 'supplemented';
                case 'din_only_favourable'
                    if strcmp(st, 'original') && ~isnan(e.sup_fav), lam = e.sup_fav; else, lam = e.fav; end
                    st = 'supplemented';
                case 'original_as_lambda_D'
                    if strcmp(st, 'original') && any(strcmp(e.cls, INS)) && strcmp(e.quantity, 'lambda_W_mK')
                        if ischar(opt.factor)          % DIN 4108-4:2017-03 Tab.2 factors, at least +0.001
                            f = 1.03; if strcmp(e.cls, 'wood_fibre_insulation'), f = 1.05; end
                            lam = max(lam * f, lam + 0.001);
                        else
                            lam = lam * opt.factor;
                        end
                    end
                otherwise
                    error('unknown scenario %s', scenario);
            end
    end
    L(end + 1) = struct('status', st, 'd', d, 'lam', lam, 'quantity', e.quantity, 'cls', e.cls); %#ok<AGROW>
end
end
