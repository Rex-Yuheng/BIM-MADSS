function R = mv_store_run(seed, algorithm, maxGen)
%MV_STORE_RUN  One search run as rebuilt from the run store export (data\search_store_t*.json):
%   per checkpoint cycle the combinations asked, and for every distinct combination its objectives and the
%   reason it was not evaluated. maxGen cuts the run after that many cycles (Inf = all).
%   R.gen(g): distinct, usable, thickness, missing, O (usable objectives per m2 BE, cumulative to cycle g)
AREA = 62.74035000000142;   % formal component reference area of External wall 01 (m2 BE)
P = mv_paths();
R = [];
for f = P.search_store
    D = jsondecode(fileread(f{1}));
    runs = D.runs; if isstruct(runs), runs = num2cell(runs); end
    for k = 1:numel(runs)
        r = runs{k};
        if double(r.seed) == seed && strcmp(r.algorithm, algorithm)
            R = r; break
        end
    end
    if ~isempty(R), break, end
end
if isempty(R), error('mv_store_run:missing', 'seed %d %s not in the store exports', seed, algorithm); end
E = R.entries; if isstruct(E), E = num2cell(E); end
ne = numel(E);
obj = nan(ne, 2); thick = false(ne, 1); keys = cell(ne, 1);
for i = 1:ne
    keys{i} = E{i}.candidate_key;
    if ~isempty(E{i}.objectives), obj(i, :) = double(E{i}.objectives(:))' / AREA; end
    rs = E{i}.reasons; if ischar(rs), rs = {rs}; end
    if isempty(rs), rs = {}; end
    thick(i) = any(startsWith(cellstr(rs), 'COMPONENT_TOTAL_THICKNESS_OUTSIDE_BOUNDS'));
end
C = R.cycles; if ~iscell(C), C = num2cell(C, 2); end
nc = min(numel(C), maxGen);
seen = false(ne, 1);
G = struct('distinct', {}, 'usable', {}, 'thickness', {}, 'missing', {}, 'O', {}, 'keys', {}, 'newUsable', {});
for g = 1:nc
    idx = double(C{g}(:)) + 1;            % exported indices are 0-based, -1 = not in archive
    idx = idx(idx >= 1);
    before = seen;
    seen(idx) = true;
    u = seen & ~isnan(obj(:, 1));
    G(g).distinct = sum(seen);
    G(g).usable = sum(u);
    G(g).thickness = sum(seen & thick);
    G(g).missing = sum(seen & ~thick & isnan(obj(:, 1)));
    G(g).O = obj(u, :);
    G(g).keys = keys(u);
    G(g).newUsable = sum(seen & ~before & ~isnan(obj(:, 1)));
end
R.gen = G;
R.ncycles = numel(C);
end
