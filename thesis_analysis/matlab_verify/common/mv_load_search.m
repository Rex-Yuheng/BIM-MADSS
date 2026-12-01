function S = mv_load_search(file)
%MV_LOAD_SEARCH  Usable candidates of one saved search run (progress_final / progress_replay / store_extract).
%   S.O      n x 2 objectives per m2 BE, computed here as total / formal reference area of External wall 01
%   S.Osaved n x 2 per-m2 values as saved by the system (NaN if absent), for a consistency check
%   S.keys   candidate keys, S.front saved frontier keys ({} if absent), S.base existing construction per m2
%   S.comp   for each candidate a 1x4 cell of 'ID (mm)' strings (exterior, insulation, core, interior) if saved
%   S.thick  registered total thickness (mm) if saved, S.raw the decoded file
AREA_FALLBACK = 62.74035000000142;   % formal component reference area of External wall 01 (m2 BE)
d = jsondecode(fileread(file));
S.raw = d;
A = AREA_FALLBACK;
if isfield(d, 'display_reference_area'), A = mv_num(d.display_reference_area.value_lexeme); end
S.area = A;
pts = d.points; if isstruct(pts), pts = num2cell(pts); end
n = numel(pts);
S.O = nan(n, 2); S.Osaved = nan(n, 2); S.keys = cell(n, 1); S.comp = cell(n, 1); S.thick = nan(n, 1);
order = {'external_wall_exterior_finish', 'external_wall_insulation', 'external_wall_core_structure', 'external_wall_interior_finish'};
for i = 1:n
    p = pts{i};
    o = double(p.objectives(:))';
    S.O(i, :) = o / A;
    if isfield(p, 'objectives_per_m2_be'), S.Osaved(i, :) = double(p.objectives_per_m2_be(:))'; end
    S.keys{i} = p.candidate_key;
    if isfield(p, 'registered_total_thickness_mm'), S.thick(i) = mv_num(p.registered_total_thickness_mm); end
    if isfield(p, 'composition_by_functional_slot')
        c = p.composition_by_functional_slot; if isstruct(c), c = num2cell(c); end
        s = cell(1, 4);
        for k = 1:numel(c)
            j = find(strcmp(order, c{k}.canonical_slot_id));
            s{j} = sprintf('%s (%g)', c{k}.material_identity.permanent_object_id, mv_num(c{k}.registered_thickness_mm));
        end
        S.comp{i} = s;
    end
end
S.front = {};
if isfield(d, 'frontier_candidate_keys'), S.front = cellstr(d.frontier_candidate_keys); end
S.base = [NaN NaN];
if isfield(d, 'accepted_baseline_per_m2_be'), S.base = double(d.accepted_baseline_per_m2_be(:))'; end
S.baseKey = '';
if isfield(d, 'baseline_candidate_key'), S.baseKey = d.baseline_candidate_key; end
end
