function [rho, rhoOrdinal] = mv_spearman(x, y)
%MV_SPEARMAN  Spearman rank correlation with average ranks for ties (standard definition), and, for
%   comparison, the value with ordinal ranks (ties broken by order), as some earlier scripts used.
x = x(:); y = y(:);
rho = pearson(avgrank(x), avgrank(y));
[~, ix] = sort(x); rx = zeros(size(x)); rx(ix) = 1:numel(x);
[~, iy] = sort(y); ry = zeros(size(y)); ry(iy) = 1:numel(y);
rhoOrdinal = pearson(rx, ry);
end

function r = avgrank(v)
[s, i] = sort(v); n = numel(v); r = zeros(n, 1); k = 1;
while k <= n
    j = k;
    while j < n && s(j + 1) == s(k), j = j + 1; end
    r(i(k:j)) = (k + j) / 2;
    k = j + 1;
end
end

function r = pearson(a, b)
a = a - mean(a); b = b - mean(b);
r = sum(a .* b) / sqrt(sum(a .^ 2) * sum(b .^ 2));
end
