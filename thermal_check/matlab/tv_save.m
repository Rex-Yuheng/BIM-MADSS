function tv_save(fig, file)
%TV_SAVE  PNG at 600 dpi and, in MATLAB, a vector PDF next to it (for print), both on a white background.
set(fig, 'PaperPositionMode', 'auto', 'InvertHardcopy', 'off', 'Color', 'w');
print(fig, file, '-dpng', '-r600');
if ~exist('OCTAVE_VERSION', 'builtin') && exist('exportgraphics', 'file')
    [d, n] = fileparts(file);
    try, exportgraphics(fig, fullfile(d, [n '.pdf']), 'ContentType', 'vector', 'BackgroundColor', 'white'); catch, end
end
close(fig);
end
