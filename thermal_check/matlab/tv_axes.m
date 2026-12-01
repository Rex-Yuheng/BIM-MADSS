function tv_axes(ax, C)
%TV_AXES  Journal axis style on a white background: thin outward ticks, no box, light major grid only.
%   MATLAB R2025a and later follow the desktop theme, so the figure is switched to the light theme first.
fig = ancestor(ax, 'figure');
if ~exist('OCTAVE_VERSION', 'builtin')
    try, theme(fig, 'light'); catch, end
end
set(fig, 'Color', 'w');
set(ax, 'Color', 'w', 'FontName', C.font, 'FontSize', C.fs, 'XColor', C.ink, 'YColor', C.ink, 'LineWidth', 0.6, ...
    'Box', 'off', 'TickDir', 'out', 'TickLength', [0.008 0.008], 'XGrid', 'on', 'YGrid', 'on', ...
    'GridColor', C.grid, 'GridAlpha', 1, 'GridLineStyle', '-', 'Layer', 'bottom');
end
