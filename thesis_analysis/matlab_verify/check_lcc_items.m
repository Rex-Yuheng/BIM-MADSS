function check_lcc_items()
%CHECK_LCC_ITEMS  Block: individual LCC cost items of the residential baseline (thesis 3.4.6, 3.4.8 eq. 3.11,
%   5.3.2, table 25). Recomputes
%     - annual maintenance: B0 = C_I + C_G,con (year-0 initial installation plus construction scaffolding),
%       K_M,t = alpha * B0 for t = 1..50 with alpha = 0.1 %, discounted with eq. 3.6 (g = d = 3 %)
%     - terminal (year 50) demolition and disposal: every line = rule unit price x Revit-measured quantity,
%       the price checked against the removal package V2.2; reinforced-concrete positions of table 25,
%       their volume, amount and share, and the remainder
%     - window glazing demolition: fixed and opening panes with a price, and the known amount
addpath(fullfile(fileparts(mfilename('fullpath')), 'common'));
P = mv_paths();
R = [];
% ---- maintenance ---------------------------------------------------------------------------------------
raw = jsondecode(fileread(P.cashflows)); n = numel(raw);
item = strings(n, 1); t = zeros(n, 1); k0 = zeros(n, 1);
for i = 1:n, r = raw{i}; item(i) = string(r{1}); t(i) = double(r{2}); k0(i) = str2double(r{3}); end
CI = sum(k0(item == "initial_installation" & t == 0)); CGcon = sum(k0(item == "scaffolding" & t == 0));
B0 = CI + CGcon; alpha = 0.001; g = 0.03; d = 0.03;
CM = sum(alpha * B0 * ((1 + g) / (1 + d)) .^ (1:50));
R = mv_row(R, 'maintenance base B0 = C_I + C_G,con', 572893.31, B0, 2, 'EUR');
R = mv_row(R, 'maintenance present value (alpha 0.1 %, 50 years)', 28644.67, CM, 2, 'EUR');
R = mv_row(R, 'maintenance: MATLAB minus saved cash flows', 0, CM - sum(k0(item == "maintenance")), 6, 'EUR');
% ---- terminal demolition and disposal ----------------------------------------------------------------
T = jsondecode(fileread(P.terminal_rows)); if isstruct(T), T = num2cell(T); end
rules = jsondecode(fileread(P.removal));
price = containers.Map();
rr = rules.rules; if isstruct(rr), rr = num2cell(rr); end
for i = 1:numel(rr)
    s = jsonencode(rr{i});
    tok = regexp(s, '"(1\.384\.0\.\d\d\.\d{3})"', 'tokens');
    pr = regexp(s, '"amount_lexeme":"([\d.]+)"', 'tokens', 'once');
    if ~isempty(tok) && ~isempty(pr), price(tok{1}{1}) = str2double(pr{1}); end
end
nt = numel(T); amt = zeros(nt, 1); calc = zeros(nt, 1); qty = zeros(nt, 1); pos = strings(nt, 1); yr = zeros(nt, 1);
comp = strings(nt, 1); inst = strings(nt, 1); pdev = 0;
for i = 1:nt
    x = T{i}; amt(i) = mv_num(x.amount); qty(i) = mv_num(x.quantity); pos(i) = x.position; yr(i) = mv_num(x.year);
    comp(i) = x.component; inst(i) = x.instance; calc(i) = qty(i) * mv_num(x.price);
    if isKey(price, x.position), pdev = max(pdev, abs(price(x.position) - mv_num(x.price))); end
end
R = mv_row(R, 'removal lines: max |quantity x unit price - saved amount|', 0, max(abs(calc - amt)), 6, 'EUR');
R = mv_row(R, 'removal lines: max |unit price - removal package V2.2|', 0, pdev, 6, 'EUR', sprintf('%d positions found in rules.json', price.Count));
term = yr == 50;
R = mv_row(R, 'terminal demolition and disposal total', 943038.10, sum(calc(term)), 2, 'EUR');
R = mv_row(R, 'replacement-event demolition and disposal', 30067.05, sum(calc(~term)), 2, 'EUR');
rc = term & ismember(pos, ["1.384.0.10.145", "1.384.0.10.025", "1.384.0.10.070"]);
R = mv_row(R, 'table 25 reinforced-concrete volume', 407.01, sum(qty(rc)), 2, 'm3');
R = mv_row(R, 'table 25 reinforced-concrete amount', 780660.51, sum(calc(rc)), 2, 'EUR');
R = mv_row(R, 'reinforced-concrete share of terminal cost', 82.8, 100 * sum(calc(rc)) / sum(calc(term)), 1, '%');
R = mv_row(R, 'terminal cost without reinforced concrete', 162377.59, sum(calc(term & ~rc)), 2, 'EUR');
R = mv_row(R, 'terminal cost without RC, share of terminal', 17.2, 100 * sum(calc(term & ~rc)) / sum(calc(term)), 1, '%');
% ---- window glazing ---------------------------------------------------------------------------------------
w = comp == "window";
fixedPanes = numel(unique(inst(w & pos == "1.384.0.06.030")));
openPanes = numel(unique(inst(w & pos == "1.384.0.06.010")));
R = mv_row(R, 'fixed panes with a demolition price (06.030)', 37, fixedPanes, 0);
R = mv_row(R, 'opening panes with a demolition price (06.010)', 62, openPanes, 0);
R = mv_row(R, 'known glazing demolition amount', 17163.98, sum(calc(w)), 2, 'EUR');
R = mv_row(R, 'fixed glazing (06.030) amount', 11649.16, sum(calc(w & pos == "1.384.0.06.030")), 2, 'EUR');
R = mv_row(R, 'opening glazing (06.010) amount', 5514.82, sum(calc(w & pos == "1.384.0.06.010")), 2, 'EUR');
q06010 = unique(round(qty(w & pos == "1.384.0.06.010"), 4));
R = mv_row(R, 'opening pane area priced by 06.010 (within 0.5-1.0 m2)', 0.90, max(q06010), 2, 'm2', sprintf('%g ', q06010));
mv_write(R, 'check_lcc_items', struct('B0', B0));
end
