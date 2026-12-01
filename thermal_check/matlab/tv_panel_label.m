function tv_panel_label(ax, letter, text_, C)
%TV_PANEL_LABEL  Panel heading "(a) text" left-aligned above the axis, letter in bold, as in journal multi-panel figures.
%   Two plain text objects (no TeX), so the spacing is the same in MATLAB and Octave.
h = text(ax, 0, 1.03, ['(' letter ')'], 'Units', 'normalized', 'FontName', C.font, 'FontSize', C.fs, 'FontWeight', 'bold', ...
    'Color', C.ink, 'HorizontalAlignment', 'left', 'VerticalAlignment', 'bottom', 'Interpreter', 'none', 'Clipping', 'off');
if nargin > 2 && ~isempty(text_)
    e = get(h, 'Extent'); u = get(ax, 'Units'); set(ax, 'Units', 'centimeters'); p = get(ax, 'Position'); set(ax, 'Units', u);
    w = max(e(3), 3 * 0.62 * C.fs * 2.54 / 72 / p(3));              % never below an estimate of "(a)" in bold
    text(ax, e(1) + w + 0.012, 1.03, text_, 'Units', 'normalized', 'FontName', C.font, 'FontSize', C.fs, 'Color', C.ink, ...
        'HorizontalAlignment', 'left', 'VerticalAlignment', 'bottom', 'Interpreter', 'none', 'Clipping', 'off');
end
end
