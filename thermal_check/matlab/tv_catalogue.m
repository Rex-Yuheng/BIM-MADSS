function CAT = tv_catalogue(file)
%TV_CATALOGUE  Built-in lambda / Ug catalogue of MAS (data only) as containers.Map: field key -> entry.
%   Entry fields: status, value, fav (favourable end), quantity ('lambda_W_mK' | 'Ug_W_m2K'), cls (material
%   class), nominal_mm, sup_value / sup_fav (DIN 4108-4 table value if the source had none), slot, component.
raw = jsondecode(fileread(file));
names = fieldnames(raw.entries);
CAT = containers.Map();
for i = 1:numel(names)
    e = raw.entries.(names{i});
    x.status = e.status;
    x.value = tv_num(tv_get(e, 'value'));
    x.fav = tv_num(tv_get(e, 'favourable_value'));
    if isnan(x.fav), x.fav = x.value; end
    x.quantity = e.quantity;
    x.cls = tv_get(e, 'material_class_id', '');
    x.nominal_mm = tv_num(tv_get(e, 'nominal_thickness_mm'));
    x.sup_value = tv_num(tv_get(e, 'supplement_if_absent.value'));
    x.sup_fav = tv_num(tv_get(e, 'supplement_if_absent.favourable_value'));
    x.slot = tv_get(e, 'slot', '');
    x.component = tv_get(e, 'component', '');
    CAT(names{i}) = x;
end
end
