function thermal_verify(varargin)
%THERMAL_VERIFY  Main entry of the independent thermal (U-value) verification of BIM-MAS V2.1.
%   Runs both parts and writes every table and figure (separate Chinese and English versions, 300 dpi PNG):
%     1  thermal_independent_t21  independent U of the 288 components of the full-building run t21, 15 value
%        scenarios, Monte Carlo, design-space count, cross-check with the MAS analysis captures   -> <out>\t21
%     2  thermal_compare_runs     checks K1-K8 on the on-device test series and the scenario comparison of the
%        optimization runs (same pool, paired runs, seeds)                                       -> <out>\runs
%   Part 2 runs only when the test results exist. Nothing outside <out> is written.
%
%   Run from Windows (MATLAB R2020a or later, files are UTF-8):
%     matlab -batch "cd('thermal_check\matlab'); thermal_verify"
%   Optional name-value pairs override the default paths:
%     'catalogue'  ..\..\thermal_extension\payload\mas\thermal_r1\catalogue.json
%     't21'        evidence\t21_assessment.json      (read only)
%     'results'    results                  (written by the test scripts)
%     'out'        out
%     'pools'      'P01:0.24,0.15,0.11;P04:0.24,0.20,0.15'                 (limits for the same-pool comparison)
%     'part'       'all' | 't21' | 'runs'
o = struct('catalogue', '..\..\thermal_extension\payload\mas\thermal_r1\catalogue.json', ...
    't21', 'evidence\t21_assessment.json', 'results', 'results', ...
    'out', 'out', 'pools', 'P01:0.24,0.15,0.11;P04:0.24,0.20,0.15', 'part', 'all');
for i = 1:2:numel(varargin)
    if ~isfield(o, varargin{i}), error('thermal_verify:option', 'Unknown option %s', varargin{i}); end
    o.(varargin{i}) = varargin{i + 1};
end
here = fileparts(mfilename('fullpath')); addpath(here);
if ~exist(o.out, 'dir'), mkdir(o.out); end
logFile = fullfile(o.out, 'thermal_verify_log.txt'); if exist(logFile, 'file'), delete(logFile); end
diary(logFile); cleanup = onCleanup(@() diary('off'));
fprintf('thermal_verify  %s\n', datestr(now, 'yyyy-mm-dd HH:MM:SS'));
if exist('OCTAVE_VERSION', 'builtin'), fprintf('Octave %s\n', OCTAVE_VERSION); else, fprintf('MATLAB %s\n', version); end
fprintf('catalogue %s\nt21       %s\nresults   %s\nout       %s\n\n', o.catalogue, o.t21, o.results, o.out);
need(o.catalogue);
if any(strcmp(o.part, {'all', 't21'}))
    need(o.t21);
    cap = fullfile(o.results, 'analysis'); if ~exist(cap, 'dir'), cap = ''; end
    fprintf('== Part 1: independent recalculation of t21 ==\n'); t0 = tic;
    thermal_independent_t21(o.catalogue, o.t21, fullfile(o.out, 't21'), cap);
    fprintf('Part 1 done in %.1f s\n\n', toc(t0));
end
if any(strcmp(o.part, {'all', 'runs'}))
    if ~exist(o.results, 'dir')
        fprintf('== Part 2 skipped: %s does not exist yet (run the test series first) ==\n', o.results);
    else
        fprintf('== Part 2: on-device test series ==\n'); t0 = tic;
        thermal_compare_runs(o.catalogue, o.results, fullfile(o.out, 'runs'), o.pools);
        fprintf('Part 2 done in %.1f s\n', toc(t0));
    end
end
fprintf('\nAll outputs in %s\n', o.out);
end

function need(f)
if ~exist(f, 'file'), error('thermal_verify:missing', 'Input file not found: %s', f); end
end
