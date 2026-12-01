function nd = mv_nd(O)
%MV_ND  Logical mask of the non-dominated rows of O (n x 2, both minimised), checked pairwise.
%   Row i is dominated if some row is <= in both objectives and < in at least one (thesis 3.5.3).
n = size(O, 1); nd = true(n, 1);
for i = 1:n
    nd(i) = ~any(all(O <= O(i, :), 2) & any(O < O(i, :), 2));
end
end
