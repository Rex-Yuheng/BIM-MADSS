function h = mv_hv(P, ref)
%MV_HV  Two-objective hypervolume (both minimised) of point set P (n x 2) with reference point ref (1 x 2).
%   Only points strictly better than ref in both objectives count. Dominated points add nothing.
if isempty(P), h = 0; return, end
P = P(P(:, 1) < ref(1) & P(:, 2) < ref(2), :);
if isempty(P), h = 0; return, end
P = sortrows(P, [1 2]);
h = 0; ybest = ref(2);
for i = 1:size(P, 1)
    if P(i, 2) < ybest
        h = h + (ref(1) - P(i, 1)) * (ybest - P(i, 2));
        ybest = P(i, 2);
    end
end
end
