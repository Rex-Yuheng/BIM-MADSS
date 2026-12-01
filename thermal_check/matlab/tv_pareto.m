function f = tv_pareto(P)
%TV_PARETO  Logical mask of the non-dominated rows of P = [gwp cost] (both minimised).
n = size(P, 1); f = true(n, 1);
for i = 1:n
    d = all(P <= P(i, :), 2) & any(P < P(i, :), 2);
    f(i) = ~any(d);
end
end
