function C = tv_style(lang)
%TV_STYLE  Figure style for the thesis (journal layout): KIT Green as the single accent on greyscale, 8 pt text,
%   thin axes. lang 'zh' | 'en'.
C.green = [0 150 130] / 255; C.green2 = [178 222 214] / 255;    % accent and its light tint
C.ink = [34 34 34] / 255; C.mid = [110 110 110] / 255; C.soft = [160 160 160] / 255;
C.light = [205 205 205] / 255; C.grid = [235 235 235] / 255; C.zone = [244 244 244] / 255;
C.fs = 8; C.fss = 7;                                                % text and small text, pt
if strcmp(lang, 'zh'), C.font = 'Microsoft YaHei'; else, C.font = 'Arial'; end
if exist('OCTAVE_VERSION', 'builtin')
    if strcmp(lang, 'zh'), C.font = 'WenQuanYi Zen Hei'; else, C.font = 'DejaVu Sans'; end
end
end
