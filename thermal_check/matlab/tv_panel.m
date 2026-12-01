function ax = tv_panel(fig, n, j, bottom)
%TV_PANEL  Axis j of n side by side with a fixed layout, leaving the lower band (height bottom, normalised) for a
%   shared legend, so that all panels keep the same size. Margins are fixed in centimetres.
if nargin < 4, bottom = 0.30; end
u = get(fig, 'Units'); set(fig, 'Units', 'centimeters'); p = get(fig, 'Position'); set(fig, 'Units', u); W = p(3);
left = 1.9 / W; right = 0.4 / W; gap = 1.3 / W; w = (1 - left - right - gap * (n - 1)) / n;
ax = axes('Parent', fig, 'Units', 'normalized', 'Position', [left + (j - 1) * (w + gap), bottom, w, 0.88 - bottom]);
end
