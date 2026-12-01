function v = tv_get(s, path, default)
%TV_GET  Nested field of a decoded JSON value; DEFAULT when a field is missing or empty.
%   v = tv_get(s, 'a.b.c', []) ; field names are the names jsondecode produced.
if nargin < 3, default = []; end
v = s;
parts = strsplit(path, '.');
for k = 1:numel(parts)
    if ~isstruct(v) || numel(v) ~= 1 || ~isfield(v, parts{k}) || isempty(v.(parts{k}))
        v = default; return
    end
    v = v.(parts{k});
end
end
