"""Qualified initial-cost facet: six issued leaf shapes, no LCC/source defaults."""
import copy,json,re
from .canonical_env_evaluator import digest
from .canonical_preparation import number


def normalize_initial_cost_source(profile, *, reference_recipe_estimate=False, effective_net_context=None):
    root=profile.get('complete_installed_service')
    if type(root) is not dict:return {'status':'unknown','reason_codes':['INITIAL_COST_SOURCE_ROOT_NOT_DECLARED']}
    typed_scope = {}
    if 'structured_service_scope' in root:
        from .qualified_facts import validate_installed_scope
        typed_scope = {'service_scope': copy.deepcopy(validate_installed_scope(root['structured_service_scope']))}
    if 'reference_recipe_quote' in root:
        from .typed_source_inputs import reference_recipe_quote
        quote = reference_recipe_quote(root)
        if reference_recipe_estimate is True:
            dates=[root[key] for key in ('price_date','price_date_original') if root.get(key) is not None]
            if dates and any(value!=dates[0] for value in dates):
                return {'status':'unknown','reason_codes':['INITIAL_COST_PRICE_CONTEXT_DECLARATIONS_CONFLICT']}
            return {'status':'prepared',
                'source':{'price_lexeme':quote['reference_rate_eur_per_reference_native_unit_literal'],
                    'source_position':profile['source_fact_key'],'quantity_unit':'m2','native_unit':'m2',
                    'currency':'EUR','effective_net_basis':quote['effective_net_tax_basis'],
                    'source_amount_field':'fixed_reference_recipe_quote',
                    'price_context':dates[0] if dates else None,
                    'source_amount_pointer':'/reference_recipe_quote/reference_recipe_total_eur_literal',
                    'included_scopes':copy.deepcopy(root),'excluded_scopes':None,'unknown_scopes':None, **typed_scope,
                    'reference_recipe_estimate':{'rule_version':'mas-selected-fixed-recipe-cost-estimate/1.0',
                        'quote':copy.deepcopy(quote),'quantity_basis':'actual_native_service_area',
                        'scope':'Selected registered recipe assumed for early cost screening; not observed reinforcement.',
                        'excluded_scope':'Formwork and undeclared services are not added to this quote.',
                        'ENV_permission_created':False}},
                'source_price_field':{'value_lexeme':quote['reference_rate_eur_per_reference_native_unit_literal'],
                    'source_amount_field':'fixed_reference_recipe_quote','reference_recipe':copy.deepcopy(quote)},
                'reason_codes':[]}
        return {'status': 'requires_project_binding',
            'reason_codes': ['REFERENCE_RECIPE_PROJECT_APPLICABILITY_REQUIRED'],
            'source_input_status': 'reference_recipe_quote_available',
            'reference_recipe_quote': quote,
            'source_amount_pointer': '/reference_recipe_quote/reference_recipe_total_eur_literal',
            'project_requirements': ['Exact selected product/version/Use and registered specification',
                'Explicit compatible fixed-recipe research scope, including reinforcement and exposure conditions',
                'Actual native service area and Origin; count the complete reference quote once',
                'Preserve formwork and other excluded or undeclared services'],
            'actual_project_qualified': False}
    fields=root.get('reviewed_cost_fields')
    def labelled(label):
        rows=[row for row in fields or [] if row.get('label')==label and row.get('section') is not True]
        return rows[0] if len(rows)==1 else None
    if fields is not None:
        row=labelled('Selected installed-service Mittel')
        if row is None:return {'status':'unknown','reason_codes':['INITIAL_COST_UNIQUE_COMPLETE_MITTEL_NOT_DECLARED']}
        amount=row.get('value');unit_text=json.dumps(row.get('original_display_format'),ensure_ascii=False)
        units=[unit for unit in ('m2','m3') if 'EUR/'+unit in unit_text]
        unit=units[0] if len(units)==1 else None
        currency='EUR' if unit is not None else None
        tax=labelled('VAT basis');tax=None if tax is None else tax.get('value')
        context=labelled('Source price context');context=None if context is None else context.get('value')
        purpose=True
        path='/reviewed_cost_fields/'+str(fields.index(row))+'/value'
    else:
        keys=[key for key in ('C_whole_original_Mittel_EUR_m2','amount_eur','Mittel') if key in root]
        if len(keys)!=1:return {'status':'unknown','reason_codes':['INITIAL_COST_UNIQUE_COMPLETE_MITTEL_NOT_DECLARED']}
        key=keys[0];amount=root[key];path='/'+key
        effective=root.get('effective_price_context') or {}
        raw_unit=root.get('native_unit') or root.get('unit')
        unit={'m2':'m2','m3':'m3','m²':'m2','m³':'m3','EUR/m2':'m2','EUR/m3':'m3'}.get(raw_unit)
        currency=root.get('currency',effective.get('currency'))
        if currency is None and (key in ('C_whole_original_Mittel_EUR_m2','amount_eur') or raw_unit in ('EUR/m2','EUR/m3')):currency='EUR'
        tax=effective.get('tax_basis')
        net_labels=('NET','net','net_excluding_MwSt')
        taxes=[value for value in (tax,root.get('effective_tax_basis_context'),root.get('effective_tax_basis')) if value is not None]
        if len(set(taxes))>1 and not all(value in net_labels for value in taxes):
            return {'status':'unknown','reason_codes':['INITIAL_COST_TAX_BASIS_DECLARATIONS_CONFLICT']}
        tax=taxes[0] if taxes else None
        context=root.get('price_date',root.get('price_date_lexeme',effective.get('price_database_version')))
        if context is None:
            contexts=[root[key] for key in ('price_release_original','price_date_original',
                'source_price_database_version','price_release_literal','release')
                if type(root.get(key)) is str and root[key].strip()]
            # Preserve the selected original label; LIVE is a database release prefix,
            # not a calendar date or permission to choose a newer quote.
            def release_key(value):
                match=re.fullmatch(r'(?:LIVE )?([0-9]{2}/[0-9]{2})',value.strip())
                return match[1] if match else value
            if len({release_key(value) for value in contexts})>1:
                return {'status':'unknown','reason_codes':['INITIAL_COST_PRICE_CONTEXT_DECLARATIONS_CONFLICT']}
            if contexts:context=contexts[0]
        group=root.get('installed_service_cost_group') or {}
        if root.get('amount_field') is not None and root.get('price_field') is not None and root['amount_field']!=root['price_field']:
            return {'status':'unknown','reason_codes':['INITIAL_COST_PRICE_FIELD_DECLARATIONS_CONFLICT']}
        listed_mittel=root.get('Mittel_complete_listed_service_not_sum_or_EP') is True
        if listed_mittel and number(str(root.get('Mittel_literal')).replace(',','.'))!=number(amount):
            return {'status':'unknown','reason_codes':['INITIAL_COST_MITTEL_LITERALS_CONFLICT']}
        purpose=(root.get('amount_field')=='Mittel'
            or root.get('price_field')=='Mittel'
            or listed_mittel
            or effective.get('amount_basis')=='original_Mittel_complete_installed_service'
            or group.get('price_coverage')=='whole_source_declared_installed_service'
            or group.get('price_kind')=='complete_source_declared_service')
    if effective_net_context is not None:
        if (effective_net_context.get('cost_sha256') != digest(root)
                or effective_net_context.get('effective_net_basis') != 'NET'
                or effective_net_context.get('no_VAT_conversion') is not True
                or not effective_net_context.get('source_refs')
                or not effective_net_context.get('project_selection_ref')
                or tax is not None or root.get('raw_source_tax_basis') is not None):
            return {'status':'unknown','reason_codes':['RESEARCH_NET_EXACT_SAVED_CONTEXT_REQUIRED']}
        tax = 'NET'
    reasons=[]
    if not purpose:reasons.append('INITIAL_INSTALLED_SERVICE_PURPOSE_NOT_DECLARED')
    if unit is None:reasons.append('QUALIFIED_NATIVE_INITIAL_BILLING_UNIT_NOT_DECLARED')
    if currency!='EUR':reasons.append('QUALIFIED_INITIAL_COST_EUR_NOT_DECLARED')
    if tax not in ('NET','net','net_excluding_MwSt'):reasons.append('QUALIFIED_EFFECTIVE_NET_BASIS_NOT_DECLARED')
    if amount is None or type(amount) is bool:reasons.append('ORIGINAL_COMPLETE_MITTEL_NOT_DECLARED')
    if reasons:return {'status':'unknown','reason_codes':reasons,'raw_source':copy.deepcopy(root)}
    return {'status':'prepared','source':{'price_lexeme':str(number(amount)),'source_position':profile['source_fact_key'],
        'quantity_unit':unit,'native_unit':unit,'currency':'EUR','effective_net_basis':tax,
        'price_context':copy.deepcopy(context),'source_amount_pointer':path,
        'included_scopes':copy.deepcopy(root),'excluded_scopes':None,'unknown_scopes':None, **typed_scope,
        **({'research_net_context':copy.deepcopy(effective_net_context)} if effective_net_context is not None else {})},
        'source_price_field':copy.deepcopy(row) if fields is not None else {'value':copy.deepcopy(amount),'source_pointer':path}}
