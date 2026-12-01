function x = tv_num(v)
%TV_NUM  Number from a JSON value (decimal text, number or null); NaN when missing.
if isempty(v)
    x = NaN;
elseif ischar(v)
    x = str2double(v);
elseif isnumeric(v) || islogical(v)
    x = double(v(1));
else
    x = NaN;
end
end
