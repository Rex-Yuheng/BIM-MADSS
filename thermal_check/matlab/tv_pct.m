function q = tv_pct(v, p)
%TV_PCT  Percentile with linear interpolation between order statistics (same rule as the Python check).
s = sort(v(:)); k = (numel(s) - 1) * p; lo = floor(k); hi = ceil(k);
q = s(lo + 1) + (s(hi + 1) - s(lo + 1)) * (k - lo);
end
