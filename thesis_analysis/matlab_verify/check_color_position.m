function check_color_position()
%CHECK_COLOR_POSITION  Block: GWP colour position of the components (thesis 3.4.11 eq. 3.13c/d, A.5, 5.3.3,
%   figure 16/19). For every assessed component of the residential baseline and of the multi-material
%   variant it takes the saved 50-year GWP per m2 BE and the saved reference bounds L, H and recomputes
%       p = (GWP - L) / (H - L)                                                   (3.13c)
%       colour = green + 2p (yellow - green) for p <= 1/2, yellow + (2p - 1)(red - yellow) otherwise (3.13d)
%   per RGB channel, rounded half up, base colours #8fbd51 / #f2e529 / #c95750. Compares p with the system's
%   exact position fraction and the colour with the saved colour, and checks the positions quoted in 5.3.3.
addpath(fullfile(fileparts(mfilename('fullpath')), 'common'));
P = mv_paths();
PAL = [hex2rgb('#8fbd51'); hex2rgb('#f2e529'); hex2rgb('#c95750')];
R = []; out = struct();
for v = {'baseline', P.res_baseline; 'variant', P.res_variant}'
    tag = v{1}; A = jsondecode(fileread(v{2}));
    C = A.component_instances; if isstruct(C), C = num2cell(C); end
    rows = struct('name', {}, 'cat', {}, 'p', {}, 'psys', {}, 'col', {}, 'colsys', {}, 'state', {});
    for i = 1:numel(C)
        c = C{i};
        if ~isfield(c, 'metrics') || ~isstruct(c.metrics) || ~isfield(c.metrics, 'ENV') || ~isfield(c.metrics.ENV, 'range'), continue, end
        rg = c.metrics.ENV.range;
        if ~isstruct(rg) || ~isfield(rg, 'lower_lexeme') || isempty(rg.lower_lexeme), continue, end
        x = mv_num(c.metrics.ENV.intensity.value_lexeme); L = mv_num(rg.lower_lexeme); H = mv_num(rg.upper_lexeme);
        if H > L
            p = (x - L) / (H - L); st = 'mapped';
        elseif H == L
            p = NaN; st = 'equal_range';
        else
            p = NaN; st = 'reversed';
        end
        psys = NaN;
        if isfield(rg, 'marker') && isstruct(rg.marker) && isfield(rg.marker, 'position_ratio') && isstruct(rg.marker.position_ratio)
            psys = mv_num(rg.marker.position_ratio.numerator) / mv_num(rg.marker.position_ratio.denominator);
        end
        col = ''; if ~isnan(p) && p >= 0 && p <= 1, col = colour(p, PAL); end
        rows(end + 1) = struct('name', c.display_name, 'cat', c.display_group, 'p', p, 'psys', psys, ...
            'col', col, 'colsys', lower(rg.color), 'state', st); %#ok<AGROW>
    end
    p = [rows.p]; psys = [rows.psys]; cats = {rows.cat};
    R = mv_row(R, [tag ': components with a colour position'], 288, numel(rows), 0);
    R = mv_row(R, [tag ': max |p (3.13c) - system position|'], 0, max(abs(p - psys)), 10);
    R = mv_row(R, [tag ': components whose colour (3.13d) differs from the saved colour'], 0, ...
        sum(~strcmp({rows.col}, {rows.colsys})), 0);
    R = mv_row(R, [tag ': positions outside [0, 1] or undefined'], 0, sum(isnan(p) | p < -1e-12 | p > 1 + 1e-12), 0);
    if strcmp(tag, 'variant')
        ew = sort(p(strcmp(cats, 'external_wall')));
        tw = [0 0.24 0.73 0.98];
        for k = 1:4, R = mv_row(R, sprintf('variant external wall position %d', k), tw(k), ew(k), 2); end
        iw = p(strcmp(cats, 'internal_wall'));
        R = mv_row(R, 'variant internal walls: lowest position', 0.01, min(iw), 2);
        R = mv_row(R, 'variant internal walls: highest position', 0.59, max(iw), 2);
        ch = ~strcmp(cats, 'window');
        R = mv_row(R, 'variant changed components (non-window): lowest position', 0, min(p(ch)), 2);
        R = mv_row(R, 'variant changed components (non-window): highest position', 0.98, max(p(ch)), 2);
    else
        w1 = p(strcmp({rows.name}, 'External wall 01'));
        R = mv_row(R, 'baseline External wall 01 position', NaN, w1, 4);
    end
    out.(tag) = rows;
end
mv_write(R, 'check_color_position', out);
end

function c = colour(p, PAL)
if p <= 0.5, a = PAL(1, :); b = PAL(2, :); l = 2 * p; else, a = PAL(2, :); b = PAL(3, :); l = 2 * p - 1; end
v = floor(a + (b - a) * l + 0.5);
c = lower(sprintf('#%02x%02x%02x', v));
end

function v = hex2rgb(h)
v = [hex2dec(h(2:3)) hex2dec(h(4:5)) hex2dec(h(6:7))];
end
