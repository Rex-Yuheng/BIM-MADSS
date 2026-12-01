function R = mv_row(R, item, thesis, value, decimals, unit, note)
%MV_ROW  Append one comparison row: thesis value (as printed, NaN = not in the thesis) against the MATLAB
%   value. Status: 'match' when the MATLAB value rounded to the printed decimals equals the thesis value,
%   'DIFF' otherwise, 'new' when the thesis has no value for it (for example seed 579).
if nargin < 6, unit = ''; end
if nargin < 7, note = ''; end
if isnan(thesis)
    st = 'new'; d = NaN;
else
    r = round(value * 10 ^ decimals) / 10 ^ decimals;
    d = value - thesis;
    if abs(r - thesis) <= 10 ^ (-decimals) * 1e-6 || (isnan(value) && isnan(thesis))
        st = 'match';
    else
        st = 'DIFF';
    end
end
row = struct('item', item, 'thesis', thesis, 'matlab', value, 'decimals', decimals, 'diff', d, ...
    'status', st, 'unit', unit, 'note', note);
if isempty(R), R = row; else, R(end + 1) = row; end
end
