function tv_csv(file, head, rows)
%TV_CSV  Write a CSV (UTF-8). head: 1xK cell of names; rows: Nx K cell (numbers written with 17 significant digits).
fid = fopen(file, 'w', 'n', 'UTF-8');
fprintf(fid, '%s\n', strjoin(head, ','));
for i = 1:size(rows, 1)
    cells = cell(1, size(rows, 2));
    for j = 1:size(rows, 2)
        x = rows{i, j};
        if isempty(x) || (isnumeric(x) && isnan(x))
            cells{j} = '';
        elseif islogical(x)
            if x, cells{j} = 'true'; else, cells{j} = 'false'; end
        elseif isnumeric(x)
            cells{j} = num2str(x, 17);
        else
            s = char(x);
            if any(s == ',') || any(s == '"'), s = ['"' strrep(s, '"', '""') '"']; end
            cells{j} = s;
        end
    end
    fprintf(fid, '%s\n', strjoin(cells, ','));
end
fclose(fid);
end
