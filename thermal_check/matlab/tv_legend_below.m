function lg = tv_legend_below(hl, names, C, rows)
%TV_LEGEND_BELOW  Shared legend in the lower band of the figure, drawn by hand from the plotted objects so that it looks
%   the same in MATLAB and Octave: given number of rows, columns sized by their measured text, centred.
fig = ancestor(hl(1), 'figure'); u = get(fig, 'Units'); set(fig, 'Units', 'centimeters'); P = get(fig, 'Position'); set(fig, 'Units', u);
n = numel(hl); nc = ceil(n / rows); W = 0.94 * P(3);                   % legend band width, cm
tok = 0.65 / W; gap = 0.20 / W; sep = 0.50 / W;                       % sample, sample-to-text gap, column gap (fractions of the band)
lg = axes('Parent', fig, 'Units', 'normalized', 'Position', [0.03 0.012 0.94 0.058 * rows], 'XLim', [0 1], 'YLim', [0 rows], ...
    'XLimMode', 'manual', 'YLimMode', 'manual'); hold(lg, 'on');
tx = zeros(1, n); len = zeros(1, n);
for k = 1:n
    tx(k) = text(lg, 0, 0, names{k}, 'FontName', C.font, 'FontSize', C.fss, 'Color', C.ink, 'VerticalAlignment', 'middle', 'Interpreter', 'none');
    e = get(tx(k), 'Extent'); len(k) = e(3);
    if exist('OCTAVE_VERSION', 'builtin'), len(k) = max(len(k), text_em(names{k}) * C.fss * 2.54 / 72 / W); end   % Octave under-measures
end
while true                                                            % add rows until the columns fit the band
    nc = ceil(n / rows); cw = zeros(1, nc);
    for c = 1:nc, cw(c) = tok + gap + max(len(c:nc:n)); end
    tot = sum(cw) + sep * (nc - 1);
    if tot > 1 && sep > 0.2 / W, sep = max(0.2 / W, sep - (tot - 1) / max(nc - 1, 1)); tot = sum(cw) + sep * (nc - 1); end
    if tot <= 1 || nc == 1, break, end
    rows = rows + 1;
end
set(lg, 'Position', [0.03 0.012 0.94 0.058 * rows], 'YLim', [0 rows]);
x = max(0, (1 - tot) / 2) + [0 cumsum(cw(1:end - 1) + sep)];
for k = 1:n
    c = mod(k - 1, nc) + 1; r = ceil(k / nc); y = rows - r + 0.5; x0 = x(c); h = hl(k);
    set(tx(k), 'Position', [x0 + tok + gap, y, 0]);
    ty = get(h, 'Type');
    if strcmp(ty, 'patch')
        patch(lg, x0 + [0 tok tok 0], y + [-0.28 -0.28 0.28 0.28], get(h, 'FaceColor'), 'EdgeColor', 'none');
    elseif strcmp(ty, 'scatter')
        cd = get(h, 'CData'); if isempty(cd) || size(cd, 2) ~= 3, cd = C.mid; end, cd = cd(1, :);
        fc = get(h, 'MarkerFaceColor'); if ischar(fc) && strcmp(fc, 'flat'), fc = cd; end
        ec = get(h, 'MarkerEdgeColor'); if ischar(ec) && strcmp(ec, 'flat'), ec = cd; end
        plot(lg, x0 + tok / 2, y, 'LineStyle', 'none', 'Marker', get(h, 'Marker'), 'MarkerFaceColor', fc, 'MarkerEdgeColor', ec, ...
            'MarkerSize', max(3.5, sqrt(max(get(h, 'SizeData')))), 'LineWidth', get(h, 'LineWidth'));
    else
        ls = get(h, 'LineStyle');
        if ~strcmp(ls, 'none'), plot(lg, x0 + [0 tok], [y y], 'LineStyle', ls, 'Color', get(h, 'Color'), 'LineWidth', get(h, 'LineWidth')); end
        mk = get(h, 'Marker');
        if ~strcmp(mk, 'none')
            plot(lg, x0 + tok / 2, y, 'LineStyle', 'none', 'Marker', mk, 'MarkerFaceColor', get(h, 'MarkerFaceColor'), ...
                'MarkerEdgeColor', get(h, 'MarkerEdgeColor'), 'MarkerSize', get(h, 'MarkerSize'), 'LineWidth', get(h, 'LineWidth'));
        end
    end
end
set(lg, 'XLim', [0 1], 'YLim', [0 rows], 'Visible', 'off');
end

function e = text_em(s)
% approximate text width in em: CJK one em, Latin 0.6 em (MATLAB code points, Octave UTF-8 bytes)
v = double(s);
if exist('OCTAVE_VERSION', 'builtin')
    e = sum(v >= 224) * 1.0 + sum(v < 128 | (v >= 192 & v < 224)) * 0.6;
else
    e = sum(v >= 11904) * 1.0 + sum(v < 11904) * 0.6;
end
end
