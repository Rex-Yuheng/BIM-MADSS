function check_lcc_scaffold()
%CHECK_LCC_SCAFFOLD  Block: scaffolding work packages of the residential model (thesis 3.4.7 eq. 3.10a-c,
%   4.2.3, table 26). Recomputes from the unit net prices of the scaffold kit in your own scaffolding package (no prices are shipped here)
%   V2.2 (setup 1.001.0.05.080, rental 1.001.0.05.170, dismantling 1.001.0.05.110) and the unrounded,
%   de-duplicated facade area of the four facades saved with the assessment:
%       K_k = A_k * (p_setup + w_k * p_rent + p_remove),  PV_k = K_k * ((1+g)/(1+d))^t_k
%   Events: construction, year 0, 4 weeks; exterior-finish replacement, year 45, 2 weeks; g = d = 3 %.
%   Also compares each line with the system's saved cash flow.
addpath(fullfile(fileparts(mfilename('fullpath')), 'common'));
P = mv_paths();
kit = jsondecode(fileread(P.scaffold)); kit = kit.records;
if isstruct(kit), kit = num2cell(kit); end
k = find(cellfun(@(r) strcmp(r.data.kit_id, 'LK4-W09'), kit)); r = kit{k}.data.rates;
ps = mv_num(r.setup.amount_lexeme); pr = mv_num(r.rental.amount_lexeme); pd = mv_num(r.dismantling.amount_lexeme);
D = jsondecode(fileread(P.building_detail));
f = D.aggregate.shared_work_package_contributions.contributions;
if iscell(f), f = f{1}; end
f = f(1).original_saved_result.result.facts;
A = mv_num(f.quantity.area_lexeme);
cf = f.cashflow_result.cashflows; if isstruct(cf), cf = num2cell(cf); end
sc = cf(cellfun(@(c) strcmp(c.category, 'scaffolding'), cf));
g = 0.03; d = 0.03;
ev = struct('name', {'construction', 'exterior finish replacement'}, 'year', {0, 45}, 'weeks', {4, 2}, ...
    'thesis', {[NaN NaN NaN NaN], [NaN NaN NaN NaN]});  % thesis amounts not shipped (they would reveal unit prices)
R = [];
R = mv_row(R, 'de-duplicated facade area', 924.08, A, 2, 'm2');
R = mv_row(R, 'unit price setup (from your scaffolding package)', NaN, ps, 2, 'EUR/m2');
R = mv_row(R, 'unit price rental (from your scaffolding package)', NaN, pr, 2, 'EUR/(m2 week)');
R = mv_row(R, 'unit price dismantling (from your scaffolding package)', NaN, pd, 2, 'EUR/m2');
tot = 0; maxSys = 0;
for e = ev
    parts = A * [ps, e.weeks * pr, pd];
    K = sum(parts); pv = K * ((1 + g) / (1 + d)) ^ e.year; tot = tot + pv;
    lab = {'setup', 'rental', 'dismantling'};
    for j = 1:3
        R = mv_row(R, sprintf('table 26 %s %s', e.name, lab{j}), e.thesis(j), parts(j), 2, 'EUR');
        ops = {'scaffold_setup', 'scaffold_rental', 'scaffold_dismantling'};
        m = sc(cellfun(@(c) mv_num(c.event_year) == e.year && any(strcmp(c.coverage(1).operations, ops{j})), sc));
        if ~isempty(m), maxSys = max(maxSys, abs(mv_num(m{1}.base_amount) - parts(j))); end
    end
    R = mv_row(R, sprintf('table 26 %s present value', e.name), e.thesis(4), pv, 2, 'EUR');
end
R = mv_row(R, 'table 26 total present value', NaN, tot, 2, 'EUR');
R = mv_row(R, 'difference of the two events (2 rental weeks)', NaN, 2 * A * pr, 2, 'EUR');
R = mv_row(R, 'max |MATLAB line - saved system cash flow|', 0, maxSys, 6, 'EUR');
mv_write(R, 'check_lcc_scaffold', struct('area_m2', A, 'rates', [ps pr pd]));
end
