function lim = tv_limit(preset, custom, category, boundary, L)
%TV_LIMIT  Maximum U [W/(m2K)] by GEG Anlage 7 (change to existing buildings), GEG Anlage 1 reference building or a
%   custom value. NaN = no requirement.
lim = NaN;
switch preset
    case 'custom'
        lim = tv_num(custom);
    case 'geg_anlage_7'
        if strcmp(category, 'window'), lim = 1.1; return, end                    % Nr. 2c, glazing only
        if any(strcmp(boundary, {'ground', 'unheated_space'}))
            if strcmp(category, 'roof'), lim = 0.24; else, lim = 0.30; end         % 5a / 6a
            return
        end
        if strcmp(boundary, 'heated_space'), return, end
        if strcmp(category, 'external_wall'), lim = 0.24; return, end            % 1a
        if strcmp(category, 'roof')                                               % 5a ventilated / 5c
            if any(strcmp({L.status}, 'outside_thermal_layer')), lim = 0.24; else, lim = 0.20; end
            return
        end
        if any(strcmp(category, {'floor', 'foundation'})), lim = 0.24; end        % 6d
    case 'geg_anlage_1_reference'
        if strcmp(category, 'window') || strcmp(boundary, 'heated_space'), return, end
        if any(strcmp(boundary, {'ground', 'unheated_space'})) || any(strcmp(category, {'floor', 'foundation'}))
            lim = 0.35;
        elseif strcmp(category, 'roof')
            lim = 0.20;
        else
            lim = 0.28;
        end
    otherwise
        error('unknown preset %s', preset);
end
end
