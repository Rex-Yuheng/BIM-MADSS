function hv = tv_hv(P, ideal, nadir)
%TV_HV  Normalised 2-D hypervolume of the points P = [gwp cost] (reference point 1.1, 1.1 after scaling to the
%   ideal / nadir of all runs).
if isempty(P), hv = NaN; return, end
sp = nadir - ideal; sp(sp == 0) = 1;
N = unique((P - ideal) ./ sp, 'rows');
hv = 0; best = 1.1;
for i = 1:size(N, 1)
    if N(i, 1) < 1.1 && N(i, 2) < best
        hv = hv + (1.1 - N(i, 1)) * (best - N(i, 2)); best = N(i, 2);
    end
end
hv = hv / 1.21;
end
