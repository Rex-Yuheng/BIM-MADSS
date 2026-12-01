"""Importer-derived exact locators only; no domain admission or numeric defaults."""
from decimal import InvalidOperation
from .batch_contract import canonical, document, need, sha
from .standalone_material_codec_r7 import pointer
from .normal3_codec_r1 import normal_facet
from .normal3_library_r1 import declared_use_slot

SCHEMA = "mas-canonical-material-lookup/1.0"
MAX_ROWS = 65536
MODULES = ("A1-A3", "A1", "A2", "A3", "B4", "C3", "C4", "D")
# Includes normalized source facts; advance when their interpretation changes.
REFERENCE_INDEX_VERSION = "mas-imported-slot-reference-facts/1.5"

def build_index(records, reviews, catalogue, *, user_declared=False):
    from unified_assessment_r1.catalogue.canonical_identity import validate_catalogue, validate_identity
    validate_catalogue(catalogue)
    result=[]
    parsed_sources = {}
    for row,review in zip(records, reviews):
        record_start = len(result)
        identity=review['material_identity']
        if user_declared:
            # User identifiers have their own explicit namespace. Applications
            # come from declared Uses, never a guessed COL registration prefix.
            need(set(identity)=={'authority_namespace_id','permanent_object_id','database_version'} and
                 all(type(v) is str and bool(v.strip()) for v in identity.values()),'USER_MATERIAL_FULL_IDENTITY_REQUIRED')
            primary={}
        else:
            slots=[s for s in catalogue['material_slots'] if identity['permanent_object_id'].startswith(s['permanent_id_prefix']+'-')]
            need(len(slots)==1,'NORMAL3_CURRENT_CATALOGUE_SLOT_REQUIRED')
            slot=slots[0];validate_identity(identity,slot['slot_id'],catalogue)
            primary=dict(canonical_slot_id=slot['slot_id'],component_category=slot['main_component_id'])
        ref=review['record_ref'];data=row['data'];direct='material_identity' in data
        profiles=[data['profile']] if direct else data['technical_evidence']['profiles']
        uses=data['Uses'] if direct else data['technical_evidence']['selected_Uses']
        catalogue_slots={s['slot_id']:s for s in catalogue['material_slots']}
        use_slots={u['use_id']:declared_use_slot(u) for u in uses}
        need(all(s in catalogue_slots for s in use_slots.values()),'NORMAL3_DECLARED_USE_OUTSIDE_SELECTED_CATALOGUE')
        def application(uid):
            selected=catalogue_slots[use_slots[uid]]
            return dict(canonical_slot_id=selected['slot_id'],component_category=selected['main_component_id'])
        base=dict(schema_version=SCHEMA,record_ref=ref,material_identity=identity,**primary,scope_sha256=sha(canonical(review['scope'])),
            source_profile_id='',use_id='',facet='',module='',field_id='')
        def add(kind,**fields):
            need(len(result)<MAX_ROWS,'NORMAL3_LOOKUP_INDEX_BUDGET_EXCEEDED')
            result.append(canonical(dict(base,kind=kind,**fields)))
        for i,p in enumerate(profiles):
            applicable=[u for u in uses if p['source_profile_id'] in u.get('profile_ids',[u['source_profile_id']] if 'source_profile_id' in u else [])]
            seen=set()
            for u in applicable:
                if use_slots[u['use_id']] in seen:continue
                seen.add(use_slots[u['use_id']])
                add('profile',source_profile_id=p['source_profile_id'],data_pointer='/profile' if direct else '/technical_evidence/profiles/'+str(i),
                    source_fact_key=p['source_fact_key'],**application(u['use_id']))
        for i,u in enumerate(uses):
            pids=u.get('profile_ids',[u['source_profile_id']] if 'source_profile_id' in u else [])
            for pid in pids:
                add('Use',source_profile_id=pid,use_id=u['use_id'],data_pointer=('/Uses/' if direct else '/technical_evidence/selected_Uses/')+str(i),**application(u['use_id']))
        for field in review['scope']['fields']:
            value=pointer(data,field['data_pointer'])
            facet=normal_facet(field['facet'])
            def field_row(module='',path=None,selected=None):
                actual=value if path is None else selected
                for uid in field['permitted_use_ids']:
                    add('field',source_profile_id=field['source_profile_id'],use_id=uid,facet=facet,module=module,
                        field_id=field['field_id'],data_pointer=field['data_pointer'] if path is None else path,
                        value_sha256=field['value_sha256'] if path is None else sha(canonical(actual)),
                        covered_field_value_sha256=field['value_sha256'],availability='explicit_null' if actual is None else 'present',**application(uid))
            field_row()
            if facet=='environment' and type(value) is dict:
                modules=value.get('modules')
                if type(modules) is dict:
                    for module in MODULES:
                        if module in modules:field_row(module,field['data_pointer']+'/modules/'+module,modules[module])
                for i,item in enumerate(value.get('reviewed_environment_fields',[])):
                    for module in MODULES:
                        if item.get('label') in (module+' native source factor',module+'_locked_precise native source factor'):
                            field_row(module,field['data_pointer']+'/reviewed_environment_fields/'+str(i),item)
        # Rebuildable descriptors share the original importer transaction and
        # exact record/Use identity. They never contain a model or inferred life.
        from .normal3_library_r1 import _environment_reference_inventory
        from unified_assessment_r1.canonical_source_env import native_environment_projection
        indexed = [document(raw) for raw in result[record_start:]]
        for profile in (item for item in indexed if item['kind'] == 'profile'):
            pid, slot = profile['source_profile_id'], profile['canonical_slot_id']
            applicable = [item for item in indexed if item['kind'] == 'Use'
                and item['source_profile_id'] == pid and item['canonical_slot_id'] == slot]
            for use in applicable:
                uid = use['use_id']
                fields = [item for item in indexed if item['source_profile_id'] == pid
                    and item['canonical_slot_id'] == slot and item['use_id'] == uid]
                inventory = _environment_reference_inventory(data, fields, pid, uid)
                source_facts = []
                for field in fields:
                    if (field['kind'] != 'field' or field['facet'] != 'environment'
                            or field['module'] or field.get('availability') != 'present'):
                        continue
                    value = pointer(data, field['data_pointer'])
                    if type(value) is not dict or 'reviewed_environment_fields' in value:
                        continue
                    content = field['value_sha256']
                    if content not in parsed_sources:
                        try:
                            parsed_sources[content] = native_environment_projection(value)
                        except (ValueError, InvalidOperation) as error:
                            parsed_sources[content] = dict(status='unavailable',
                                reason='SOURCE_ENV_REFERENCE_NORMALIZATION_FAILED:' + str(error))
                    source_facts.append(dict(field_id=field['field_id'],
                        data_pointer=field['data_pointer'], value_sha256=content,
                        projection=parsed_sources[content]))
                add('environment_reference', source_profile_id=pid, use_id=uid,
                    facet='environment', field_id=REFERENCE_INDEX_VERSION,
                    index_version=REFERENCE_INDEX_VERSION, inventory=inventory,
                    source_facts=source_facts, scientific_permission_created=False,
                    coefficient_context='original_50_year_method_and_replacement_schedule_required',
                    **application(uid))
    return tuple(result)
