function v = tv_verdict(U, lim)
%TV_VERDICT  'not_computable' | 'no_requirement' | 'meets' | 'above'.
if isnan(U), v = 'not_computable';
elseif isnan(lim), v = 'no_requirement';
elseif U <= lim, v = 'meets';
else, v = 'above';
end
end
