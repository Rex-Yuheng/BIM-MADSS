function run_all()
%RUN_ALL  Runs every block check one after the other (each script checks one block only) and writes
%   out\summary.csv with the number of matching and differing values per script, and out\run_all_log.txt.
%   Usage:  matlab -batch "cd('<this folder>'); run_all"
here = fileparts(mfilename('fullpath')); addpath(fullfile(here, 'common'));
P = mv_paths();
logf = fullfile(P.out, 'run_all_log.txt'); if exist(logf, 'file'), delete(logf); end
diary(logf); c = onCleanup(@() diary('off'));
fprintf('run_all  %s  MATLAB %s\n', char(datetime('now')), version);
S = {'check_gwp_lod100', 'check_gwp_residential', 'check_lcc_scaffold', 'check_color_position', ...
     'check_lcc_discounting', 'check_lcc_items', 'check_search_results', 'check_search_convergence', ...
     'check_uvalue_iso6946'};
fid = fopen(fullfile(P.out, 'summary.csv'), 'w', 'n', 'UTF-8'); fwrite(fid, [239 187 191], 'uint8');
fprintf(fid, 'script,match,DIFF,new,seconds,error\n');
for k = 1:numel(S)
    fprintf('\n================ %s ================\n', S{k}); t0 = tic; err = '';
    try
        feval(S{k});
    catch e
        err = e.message; fprintf(2, '%s failed: %s\n', S{k}, err);
    end
    m = NaN; d = NaN; n = NaN;
    f = fullfile(P.out, S{k}, [S{k} '_result.json']);
    if isempty(err) && exist(f, 'file'), r = jsondecode(fileread(f)); m = r.match; d = r.diff; n = r.new; end
    fprintf(fid, '%s,%g,%g,%g,%.1f,"%s"\n', S{k}, m, d, n, toc(t0), err);
end
fclose(fid);
fprintf('\nSummary written to %s\n', fullfile(P.out, 'summary.csv'));
end
