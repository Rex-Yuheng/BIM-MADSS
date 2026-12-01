"""Compatible service DATA envelope on the original atomic pool importer.

This codec retains original price/Use bytes. It grants no scientific readiness.
The old envelope Mode is only the original writer's fixed storage partition.
"""
from dataclasses import replace
import re

from .batch_contract import (PreparedPackage, PreparedRecord, _archive, canonical,
    document, need, sha, text, digest, member_path)

CODEC = 'mas-internal-removal-service-package/1.0'
RULE = 'mas-internal-removal-service-import/1.0'
SOURCE = 'construction-lcc-service-source-collection-manifest/1.0'
FAMILIES = ('mas-lcc-service-price-fact/1.0', 'mas-lcc-service-use/1.1')
TRANSPORT = 'mas-removal-disposal-transport/1.0'


def is_service_archive(raw):
    from io import BytesIO
    from zipfile import ZipFile
    need(type(raw) is bytes and 0 < len(raw) <= 64*1024*1024,'POOL_ARCHIVE_SIZE_LIMIT')
    with ZipFile(BytesIO(raw)) as archive:
        info = archive.getinfo('manifest.json')
        need(info.file_size <= 4*1024*1024,'SERVICE_MANIFEST_SIZE_LIMIT')
        from .uploaded_service_package_r1 import compatible as uploaded_service
        from .portable_library_package import SCHEMA as PORTABLE, RULES_SCHEMA, package_kind
        manifest = document(archive.read(info))
        if manifest.get('schema_version') == RULES_SCHEMA:
            return manifest.get('package_kind') == 'removal_disposal'
        if manifest.get('schema_version') == PORTABLE:
            return package_kind(manifest) in ('removal_disposal', 'scaffolding')
        return compatible(manifest) or uploaded_service(manifest)


def _source_compatible(manifest):
    source=manifest.get('source_package')
    return (manifest.get('schema_version') == 'mas-user-data-package/1.0'
        and type(source) is dict and source.get('schema_version') == SOURCE
        and source.get('producer_domain') == 'construction_options_library')


def compatible(manifest):
    return _source_compatible(manifest) or manifest.get('schema_version') == TRANSPORT


def _prepare_transport(raw, files, manifest):
    need(set(manifest) == {'schema_version', 'package_kind', 'package_id', 'package_version',
                          'source_manifests', 'records'} and manifest['package_kind'] == 'removal_disposal',
         'SERVICE_TRANSPORT_MANIFEST_REQUIRED')
    text(manifest['package_id'])
    need(type(manifest['package_version']) is str
         and re.fullmatch(r'(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)', manifest['package_version'])
         and len(manifest['package_version']) <= 96, 'SERVICE_TRANSPORT_TWO_PART_VERSION_REQUIRED')
    sources = manifest['source_manifests']
    need(type(sources) is list and 1 <= len(sources) <= 16, 'SERVICE_TRANSPORT_BOUNDED_SOURCE_SET_REQUIRED')
    consumed = {'manifest.json'}
    declared_records, records, members, review_refs = [], [], [], []
    for index, source_ref in enumerate(sources, 1):
        prefix = f'sources/{index}/'
        name = prefix + 'manifest.json'
        need(type(source_ref) is dict and set(source_ref) == {'path', 'bytes', 'sha256'}
             and source_ref['path'] == name, 'SERVICE_TRANSPORT_SOURCE_MANIFEST_REQUIRED')
        original = files.get(name)
        need(type(original) is bytes and type(source_ref['bytes']) is int
             and 0 < len(original) <= 4*1024*1024 and len(original) == source_ref['bytes']
             and sha(original) == digest(source_ref['sha256']), 'SERVICE_TRANSPORT_SOURCE_MANIFEST_CHANGED')
        source = document(original)
        need(_source_compatible(source), 'SERVICE_TRANSPORT_EXACT_SOURCE_RECORDS_REQUIRED')
        source_files = {path[len(prefix):]: value for path, value in files.items() if path.startswith(prefix)}
        prepared = prepare(raw, files=source_files)
        # Each Use belongs to its own verified package. Additional source
        # packages contribute price observations only.
        need(index == 1 or all(document(row.identity)['source_schema_version'] == FAMILIES[0]
                              for row in prepared.records), 'SERVICE_TRANSPORT_OBSERVATIONS_ONLY_REQUIRED')
        records.extend(prepared.records)
        declared_records.extend(source['records'])
        consumed.update(prefix + path for path in source_files)
        members.append((canonical({**source_ref, 'media_type': 'application/json'}), original))
        for meta, value in prepared.members:
            descriptor = document(meta)
            members.append((canonical({**descriptor, 'path': prefix + descriptor['path']}), value))
        review_refs.append({'path': prefix+'reviews.json', 'sha256': sha(prepared.reviews_raw)})
    need(consumed == files.keys() and declared_records == manifest['records']
         and len({row.identity for row in records}) == len(records), 'SERVICE_TRANSPORT_EXACT_SOURCE_RECORDS_REQUIRED')
    identity = canonical({'mode_id': 'material_mode', 'producer_domain': 'mas_data_transport',
                          'package_id': manifest['package_id'], 'package_version': manifest['package_version']})
    return replace(prepared, identity=identity, manifest_raw=files['manifest.json'],
                   records=tuple(records), members=tuple(members), reviews_raw=canonical({'source_reviews':review_refs}))


def prepare(raw, *, files=None):
    from lcc_service_cashflow_r1.contracts import validate_record
    from unified_assessment_r1.canonical_service_rules import validate_rule
    files = _archive(raw) if files is None else files
    need('manifest.json' in files and len(files['manifest.json']) <= 4*1024*1024,
         'SERVICE_MANIFEST_REQUIRED')
    manifest = document(files['manifest.json'])
    if manifest.get('schema_version') == TRANSPORT:
        return _prepare_transport(raw, files, manifest)
    need(_source_compatible(manifest) and set(manifest) == {'schema_version','package_id','package_version',
        'mode_id','package_kind','source_package','purpose','declared_scope','members','records'}
        and manifest['mode_id'] == 'material_mode' and manifest['purpose'] == 'source_data_transport_only',
        'SERVICE_EXACT_COMPATIBLE_ENVELOPE_REQUIRED')
    for key in ('package_id','package_version'):text(manifest[key])
    source = manifest['source_package']
    need(set(source) == {'producer_domain','schema_version','id','version'}
        and source['id'] == manifest['package_id'] and source['version'] == manifest['package_version'],
        'SERVICE_PACKAGE_IDENTITY_CONFLICT')
    inventory = manifest['members']; rows = manifest['records']
    need(type(inventory) is list and 0 < len(inventory) <= 4096
        and type(rows) is list and rows,'SERVICE_BOUNDED_INVENTORY_REQUIRED')
    members = {}
    for meta in inventory:
        need(type(meta) is dict and set(meta) == {'path','bytes','sha256','media_type'},'SERVICE_MEMBER_DESCRIPTOR_REQUIRED')
        name = member_path(meta['path']); digest(meta['sha256'])
        need(name != 'manifest.json' and name not in members and name in files
            and type(meta['bytes']) is int and len(files[name]) == meta['bytes']
            and sha(files[name]) == meta['sha256'],'SERVICE_MEMBER_CONTENT_CONFLICT')
        text(meta['media_type']); members[name] = (canonical(meta), files[name])
    need(set(files) == set(members) | {'manifest.json'} and 'reviews.json' in files,
        'SERVICE_MEMBER_SET_CONFLICT')
    # Data closure, not old image/review-tree requirements. Reviews remain exact
    # declarations and cannot upgrade the import into independent verification.
    document(files['reviews.json'])
    def original(ref):
        name = member_path(ref['member_path'])
        need(name in members and ref['package_id'] == manifest['package_id']
            and ref['package_version'] == manifest['package_version']
            and ref['bytes'] == len(files[name]) and ref['sha256'] == sha(files[name]),
            'SERVICE_EXACT_COMPANION_MEMBER_REQUIRED')
        return members[name]
    scope = manifest['declared_scope']
    need(type(scope) is dict, 'SERVICE_DECLARED_SCOPE_REQUIRED')
    has_uses = any(row.get('source_schema_version') == FAMILIES[1] for row in rows)
    # Source prices can be retained before any model/material Use is selected.
    correlated = 'correlated_service_correspondence_ref' in scope
    selected = None
    if has_uses or correlated or 'current209_correspondence_ref' in scope:
        need(not correlated or (has_uses and 'current209_correspondence_ref' not in scope), 'SERVICE_CORRESPONDENCE_SCOPE_CONFLICT')
        correspondence = scope.get('correlated_service_correspondence_ref' if correlated else 'current209_correspondence_ref')
        need(type(correspondence) is dict and set(correspondence) == {'path','bytes','sha256'},'SERVICE_CORRESPONDENCE_REF_REQUIRED')
        cm = members.get(correspondence['path'])
        need(cm is not None and correspondence['bytes'] == len(cm[1]) and correspondence['sha256'] == sha(cm[1]),
            'SERVICE_CORRESPONDENCE_CONTENT_CONFLICT')
        table = document(cm[1])
        need(type(table.get('material_database_version')) is str and table['material_database_version']
            and type(table.get('rows')) is list and table['rows'],
            'SERVICE_CURRENT_CORRESPONDENCE_REQUIRED')
        seen_materials=set()
        for row in table['rows']:
            identity=row.get('frozen_identity')
            need(type(identity) is dict and set(identity)=={'authority_namespace_id','permanent_object_id','database_version'}
                and identity['database_version']==table['material_database_version']
                and all(type(value) is str and value for value in identity.values()),'SERVICE_EXACT_MATERIAL_TUPLE_REQUIRED')
            key=canonical(identity);need(key not in seen_materials,'SERVICE_DUPLICATE_MATERIAL_TUPLE');seen_materials.add(key)
            digest(row.get('current_material_record_sha256'));digest(row.get('current_material_Data_sha256'))
        if correlated:
            from .correlated_removal_data import prepare_correspondence
            observations=table.get('source_observation_branches',[])
            if 'source_observation_branches' in table:
                from .observed_removal_data import prepare_observation
                need(type(observations) is list and 0 < len(observations) <= 16, 'SERVICE_BOUNDED_OBSERVATION_BRANCHES_REQUIRED')
                ref=table['unchanged_signed_correspondence_ref']; original_table=members.get(ref['path'])
                need(original_table is not None and len(original_table[1])==ref['bytes'] and sha(original_table[1])==ref['sha256']
                    and document(original_table[1])=={k:v for k,v in table.items() if k not in (
                        'source_observation_branches','unchanged_signed_correspondence_ref')}, 'SERVICE_ORIGINAL_SIGNED_CORRESPONDENCE_CHANGED')
                cm=original_table
            selected = prepare_correspondence(table, files, manifest, contains_observations=bool(observations))
            for observation in observations:
                observed,use_id = prepare_observation(observation,files,manifest)
                need(use_id not in selected, 'SERVICE_DUPLICATE_CORRELATED_USE')
                selected[use_id]=observed
    seen, prepared, price_raw = set(), [], {}
    for row in rows:
        need(row['source_schema_version'] in FAMILIES and row['mode_id'] == 'material_mode'
            and type(row['member_paths']) is list and len(row['member_paths']) == 1,
            'SERVICE_REAL_PRICE_OR_USE_RECORD_REQUIRED')
        for key in ('permanent_id','record_version','record_id'):text(row[key])
        key = row['source_schema_version'], row['permanent_id'], row['record_version']
        need(key not in seen,'SERVICE_DUPLICATE_RECORD_IDENTITY'); seen.add(key)
        name = member_path(row['member_paths'][0]); need(name in members,'SERVICE_ORIGINAL_RECORD_MEMBER_REQUIRED')
        body = document(files[name]); validate_record(body,row['source_schema_version'])
        identity = {'mode_id':'material_mode','producer_domain':source['producer_domain'],
            **{k:row[k] for k in ('source_schema_version','permanent_id','record_version')}}
        if row['source_schema_version'] == FAMILIES[0]:
            need((body['service_id'],body['service_version']) == (row['permanent_id'],row['record_version']),
                 'SERVICE_PRICE_RECORD_IDENTITY_CONFLICT')
            price_raw[(body['service_id'],body['service_version'])] = files[name]
        else:
            need((body['use_id'],body['use_version']) == (row['permanent_id'],row['record_version']),
                 'SERVICE_USE_RECORD_IDENTITY_CONFLICT')
        validation = canonical({'rule_version':RULE,'status':'valid','known_missing':[],
            'limits':['Internal service DATA validated; original declared maturity and applicability retained; no scientific admission created.']})
        prepared.append((identity,body,name,validation))
    output = []; consumed = set()
    for identity,body,name,validation in prepared:
        attached = [members[name]]
        if identity['source_schema_version'] == FAMILIES[1]:
            if selected is None:
                rule_member = original(body['measurement_rule_ref']); rule = document(rule_member[1]); validate_rule(rule)
                need(all(rule[k] == body[k] for k in ('use_id','use_version','service_id','service_version')),
                    'SERVICE_RULE_USE_IDENTITY_CONFLICT')
                fact_member = original(rule['price_fact_ref'])
            else:
                correlated_source = selected.get(body['use_id'])
                need(correlated_source is not None and name == correlated_source['Use']['member_path'], 'SERVICE_CORRELATED_USE_NOT_SELECTED')
                fact_member = members[correlated_source['price']['member_path']]
                rule_member = members[correlated_source['measurement_rule']['member_path']]
                if 'observation' in correlated_source:
                    meta, data=members[correlated_source['observation']['path']]
                    attached.append((canonical({**document(meta),'service_member_role':'correlated_observation_relation'}),data))
                else:
                    projection = correlated_source['MAS_preview_rule']
                    meta, data = members[projection['member_path']]
                    attached.append((canonical({**document(meta),'service_member_role':'correlated_provisional_rule'}), data))
                consumed.add(body['use_id'])
            need(price_raw.get((body['service_id'],body['service_version'])) == fact_member[1],
                'SERVICE_RULE_PRICE_IDENTITY_CONFLICT')
            attached.append(rule_member)
            if selected is None or 'observation' not in correlated_source:
                attached.append((canonical({**document(cm[0]),'service_member_role':'material_correspondence'}),cm[1]))
        output.append(PreparedRecord(canonical(identity),files[name],tuple(attached),CODEC,validation))
    if selected is not None:
        need(consumed == set(selected) and len(price_raw) == len(selected), 'SERVICE_CORRELATED_RECORD_SET_CHANGED')
    report = canonical({'rule_version':RULE,'status':'valid','known_missing':[],
        'limits':['No scientific readiness or independent review is inferred from source declarations.']})
    identity = canonical({'mode_id':'material_mode','producer_domain':source['producer_domain'],
        'package_id':manifest['package_id'],'package_version':manifest['package_version']})
    return PreparedPackage(identity,raw,files['manifest.json'],files['reviews.json'],tuple(members.values()),
        tuple(output),report,())
