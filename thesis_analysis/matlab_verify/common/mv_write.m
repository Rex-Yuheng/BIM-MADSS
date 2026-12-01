function mv_write(R, name, extra)
%MV_WRITE  Print the comparison rows and write out\<name>\<name>_rows.csv (UTF-8 with BOM) and
%   <name>_result.json (rows plus any extra struct). Returns nothing.
if nargin < 3, extra = struct(); end
P = mv_paths(); d = fullfile(P.out, name);
if ~exist(d, 'dir'), mkdir(d); end
fprintf('\n%-62s %16s %18s %12s  %s\n', 'item', 'thesis', 'MATLAB', 'diff', 'status');
for r = R
    fprintf('%-62s %16s %18s %12s  %s\n', r.item, fmt(r.thesis, r.decimals), fmt(r.matlab, r.decimals + 2), ...
        fmt(r.diff, r.decimals + 2), r.status);
end
nd = sum(strcmp({R.status}, 'DIFF')); nm = sum(strcmp({R.status}, 'match')); nn = sum(strcmp({R.status}, 'new'));
fprintf('%s: %d match, %d DIFF, %d new (no thesis value)\n', name, nm, nd, nn);
fid = fopen(fullfile(d, [name '_rows.csv']), 'w', 'n', 'UTF-8');
fwrite(fid, [239 187 191], 'uint8');
fprintf(fid, 'item,thesis,matlab,diff,status,unit,note\n');
for r = R
    fprintf(fid, '"%s",%s,%s,%s,%s,"%s","%s"\n', strrep(r.item, '"', ''''), fmt(r.thesis, r.decimals), ...
        fmt(r.matlab, r.decimals + 4), fmt(r.diff, r.decimals + 4), r.status, r.unit, strrep(r.note, '"', ''''));
end
fclose(fid);
S = struct('script', name, 'matlab_version', version, 'run_at', char(datetime('now', 'Format', 'yyyy-MM-dd HH:mm:ss')), ...
    'match', nm, 'diff', nd, 'new', nn, 'rows', R, 'extra', extra);
fid = fopen(fullfile(d, [name '_result.json']), 'w', 'n', 'UTF-8');
fwrite(fid, jsonencode(S, 'PrettyPrint', true), 'char'); fclose(fid);
end

function s = fmt(v, k)
if isnan(v), s = ''; else, s = sprintf(['%.' num2str(max(k, 0)) 'f'], v); end
end
