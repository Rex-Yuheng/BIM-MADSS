function c = tv_cells(x)
%TV_CELLS  JSON array (struct array, cell array or empty) as a 1xN cell array.
if isempty(x)
    c = {};
elseif iscell(x)
    c = reshape(x, 1, []);
elseif isstruct(x)
    c = num2cell(reshape(x, 1, []));
else
    c = num2cell(reshape(x, 1, []));
end
end
