function x = mv_num(v)
%MV_NUM  Number from a JSON value (decimal string, number, empty/null); NaN when missing.
if isempty(v)
    x = NaN;
elseif ischar(v) || isstring(v)
    x = str2double(strrep(char(v), ',', ''));
elseif isnumeric(v) || islogical(v)
    x = double(v(1));
else
    x = NaN;
end
end
