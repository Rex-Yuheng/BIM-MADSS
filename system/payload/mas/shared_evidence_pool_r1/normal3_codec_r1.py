"""Shared clean three-file reader candidate. Structural integrity is not authority.

No filesystem reads, migration, original-signature copying or numeric permission.
The unchanged original four-file branch remains in standalone_material_codec_r9.
"""
from .standalone_material_codec_r7 import canonical, closed, document, need, pointer, sha, validate_operative_pointers, LEGACY, LOCAL_PATH

NORMAL3 = {"manifest.json", "records.json", "reviews.json"}
MANIFEST = "mas-evidence-batch/1.1"


def normal_facet(facet):
    """Classify declared review labels; the signed label/bytes remain untouched."""
    names={'physical_basic':'physical','physical_technical':'physical','ENV':'environment','initialcost':'initial_cost',
           'SOC':'social','source_SOC':'social','social_source_constraint_evidence':'social','social_source_constraint':'social',
           'life_Use':'service_life','service_life_Use':'service_life'}
    if facet.startswith('life_Use_') and facet[len('life_Use_'):].isdigit():return 'service_life'
    return names.get(facet,facet)


def _clean_source_strings(value):
    # Inspect source strings, not JSON escape sequences in verbatim evidence.
    if type(value) is dict:
        for k,v in value.items():_clean_source_strings(k);_clean_source_strings(v)
    elif type(value) is list:
        for v in value:_clean_source_strings(v)
    elif type(value) is str:
        need(not LEGACY.search(value),'LEGACY_PERMANENT_CODE_REFUSED')
        need(not LOCAL_PATH.search(value),'ABSOLUTE_HISTORY_PATH_REFUSED')
        need('col-current-material-source-payload-unissued-draft' not in value,'DRAFT_BODY_REFUSED')


# These are administrative history, never the current scientific native version.
EXTERNAL_HISTORY_KEYS = {"old_identity", "original_identity", "identity_mapping", "coverage_map", "migration_history", "original_signed_subject", "original_subject", "old_package", "old_package_ref", "original_package_ref", "legacy_reader", "runtime_fallback", "mode_id", "mode_session_id", "original_signature", "original_human_event"}


def _clean_current(value):
    if type(value) is dict:
        need(not (set(value) & EXTERNAL_HISTORY_KEYS), "NORMAL3_EXTERNAL_HISTORY_ONLY")
        for child in value.values():
            _clean_current(child)
    elif type(value) is list:
        for child in value:
            _clean_current(child)


def _identity(value):
    closed(value, {"authority_namespace_id", "permanent_object_id", "database_version"}, "NORMAL3_IDENTITY_REQUIRED")
    need(all(type(x) is str and x.strip() for x in value.values()), "NORMAL3_IDENTITY_TEXT_REQUIRED")
    return tuple(value[k] for k in ("authority_namespace_id", "permanent_object_id", "database_version"))


def decode_files(files, *, documents=None):
    return _decode_files(files, documents=documents, user=False)


def decode_user_files(files, *, documents=None):
    return _decode_files(files, documents=documents, user=True)


def _decode_files(files, *, documents, user):
    need(type(files) is dict and (NORMAL3 <= set(files) if user else set(files) == NORMAL3), "NORMAL3_EXACT_CUSTOMER_FILES_REQUIRED")
    need(all(type(raw) is bytes for raw in files.values()), "MEMBER_BYTES_REQUIRED")
    manifest, records, reviews = documents if documents is not None else (document(files[name]) for name in ("manifest.json", "records.json", "reviews.json"))
    closed(manifest, {"schema_version", "package_id", "package_version", "producer_domain", "purpose", "members", "records"}, "NORMAL3_MANIFEST_KEYS_REQUIRED")
    need(manifest["schema_version"] == ("mas-evidence-batch/1.2" if user else MANIFEST) and manifest["purpose"] == "source_data_transport_only", "NORMAL3_PROFILE_REQUIRED")
    need(manifest["producer_domain"] == ("user_provided" if user else "construction_options_library"), "NORMAL3_PRODUCER_REQUIRED")
    expected = [{"path": name, "bytes": len(files[name]), "sha256": sha(files[name]), "media_type": "application/json"} for name in sorted(NORMAL3 - {"manifest.json"})]
    if user:
        from .batch_contract import member_path
        inventory=manifest['members'];need(type(inventory) is list and 2<=len(inventory)<=4096,'USER_MATERIAL_BOUNDED_MEMBERS_REQUIRED')
        paths,attachments=set(),set()
        for member in inventory:
            closed(member,{'path','bytes','sha256','media_type'},'USER_MATERIAL_EXACT_MEMBER_REQUIRED')
            name=member_path(member['path'])
            need(name!='manifest.json' and name not in paths and name in files and type(member['bytes']) is int
                and member['bytes']==len(files[name]) and member['sha256']==sha(files[name])
                and type(member['media_type']) is str and bool(member['media_type']),'USER_MATERIAL_MEMBER_CHANGED')
            if name not in NORMAL3:
                need(name=='attachments/'+member['sha256'] and member['sha256'] not in attachments,'USER_MATERIAL_DEDUPLICATED_ATTACHMENT_REQUIRED')
                attachments.add(member['sha256'])
            else:need(member['media_type']=='application/json','USER_MATERIAL_JSON_DOCUMENT_REQUIRED')
            paths.add(name)
        need(paths==set(files)-{'manifest.json'},'USER_MATERIAL_EXACT_MEMBER_SET_REQUIRED')
    else:need(manifest["members"] == expected, "NORMAL3_MEMBER_INVENTORY_CHANGED")
    closed(records, {"schema_version", "records"}, "NORMAL3_RECORD_DOCUMENT_REQUIRED")
    review_fields = {"schema_version", "reviews"}
    if 'preparation_contexts' in reviews:
        review_fields.add('preparation_contexts')
    if user and 'terminal_environment' in reviews:
        review_fields.add('terminal_environment')
    closed(reviews, review_fields, "NORMAL3_REVIEW_DOCUMENT_REQUIRED")
    need(records["schema_version"] == ("mas-evidence-batch-records/1.4" if user else "mas-evidence-batch-records/1.3")
         and reviews["schema_version"] == ("mas-evidence-batch-reviews/1.2" if user else "mas-evidence-batch-reviews/1.1"), "NORMAL3_DOCUMENT_VERSION_REQUIRED")
    rows, decisions, descriptors = records["records"], reviews["reviews"], manifest["records"]
    need(type(rows) is list and 0 < len(rows) and type(decisions) is list and type(descriptors) is list and len(rows) == len(decisions) == len(descriptors), "NORMAL3_COMPLETE_RECORD_SET_REQUIRED")
    identities, record_ids = set(), set()
    for index, (row, review, selected) in enumerate(zip(rows, decisions, descriptors)):
        data = row["data"]
        direct = "material_identity" in data and "profile" in data and "Uses" in data
        if direct:
            from .portable_library_package import validate_published_early_estimate_uses
            validate_published_early_estimate_uses(data)
            identity = data["material_identity"]
            profiles, uses = [data["profile"]], data["Uses"]
            need(data.get("Source") == data["profile"].get("source_fact_key") and type(data.get("Source")) is str and data["Source"], "NORMAL3_EXACT_DIRECT_SOURCE_REQUIRED")
            profile_prefix, use_prefix = "/profile", "/Uses"
            profile_roots = {"physical": "physical", "environment": "ENV_candidate", "initial_cost": "complete_installed_service", "social": "source_SOC"}
        else:
            physical_identity = data["library_object_identity"]
            need(type(physical_identity) is dict and set(physical_identity) in ({"authority_namespace_id", "permanent_object_id", "database_version"}, {"authority_namespace_id", "permanent_object_id", "option_version"}, {"authority_namespace_id", "permanent_object_id", "database_version", "option_version"}), "NORMAL3_PHYSICAL_IDENTITY_REQUIRED")
            identity = {"authority_namespace_id": physical_identity["authority_namespace_id"], "permanent_object_id": physical_identity["permanent_object_id"], "database_version": data["database_version"]}
            need("database_version" not in physical_identity or physical_identity["database_version"] == identity["database_version"], "NORMAL3_PHYSICAL_DATABASE_CHANGED")
            need("option_version" not in physical_identity or physical_identity["option_version"] == row["record_version"], "NORMAL3_PHYSICAL_OPTION_CHANGED")
            validate_operative_pointers(data)
            technical = data["technical_evidence"]
            profiles, uses = technical["profiles"], technical["selected_Uses"]
            profile_prefix, use_prefix = "/technical_evidence/profiles", "/technical_evidence/selected_Uses"
            profile_roots = {"physical": "physical_profile", "environment": "bounded_ENV", "initial_cost": "complete_installed_service", "social": "source_SOC"}
        key = _identity(identity)
        need(key not in identities and row["record_id"] not in record_ids, "NORMAL3_DUPLICATE_IDENTITY_OR_RECORD")
        identities.add(key); record_ids.add(row["record_id"])
        need(identity["permanent_object_id"] == row["permanent_id"], "NORMAL3_CURRENT_IDENTITY_CHANGED")
        ref = {"producer_domain": manifest["producer_domain"], **{k: row[k] for k in ("source_schema_version", "permanent_id", "record_version")}, "sha256": sha(canonical(row))}
        need(selected == {"material_identity": identity, "record_id": row["record_id"], "json_pointer": f"/records/{index}", "record_ref": ref}, "NORMAL3_RECORD_BINDING_CHANGED")
        need(review["material_identity"] == identity and review["record_ref"] == ref and review["data_sha256"] == sha(canonical(data)), "NORMAL3_REVIEW_BINDING_CHANGED")
        scope = review["scope"]
        need(type(profiles) is list and profiles and type(uses) is list and uses, "NORMAL3_FULL_GROUP_REQUIRED")
        need(all(type(p.get("source_fact_key")) is str and p["source_fact_key"].strip() for p in profiles), "NORMAL3_EXACT_PROFILE_SOURCE_REQUIRED")
        pids, uids = [p["source_profile_id"] for p in profiles], [u["use_id"] for u in uses]
        need(len(set(pids)) == len(pids) and len(set(uids)) == len(uids), "NORMAL3_DUPLICATE_PROFILE_OR_USE")
        need(scope["material_identity"] == identity and scope["data_sha256"] == review["data_sha256"] and scope["profile_ids"] == pids and scope["Use_ids"] == uids, "NORMAL3_FULL_GROUP_SCOPE_CHANGED")
        need(type(scope["fields"]) is list and scope["fields"], "NORMAL3_FIELD_SCOPE_REQUIRED")
        use_profiles = {}
        for use in uses:
            bound = use.get("profile_ids", [use["source_profile_id"]] if "source_profile_id" in use else [])
            need(type(bound) is list and bound and len(bound) == len(set(bound)) and set(bound) <= set(pids), "NORMAL3_USE_PROFILE_BINDING_CHANGED")
            use_profiles[use["use_id"]] = set(bound)
            if direct and "profile_local_pointer" in use:
                need(use["profile_local_pointer"] in ("/profile", f"/records/{index}/data/profile"), "NORMAL3_OPERATIVE_PROFILE_POINTER_CHANGED")
        field_ids = set()
        for field in scope["fields"]:
            need(field["field_id"] not in field_ids, "NORMAL3_DUPLICATE_FIELD")
            field_ids.add(field["field_id"])
            need(field["source_profile_id"] in pids and type(field["permitted_use_ids"]) is list and field["permitted_use_ids"] and set(field["permitted_use_ids"]) <= set(uids), "NORMAL3_FIELD_PROFILE_USE_CHANGED")
            selected_uses = [u for u in uses if u["use_id"] in field["permitted_use_ids"]]
            need(len(selected_uses) == len(field["permitted_use_ids"]) and all(field["source_profile_id"] in use_profiles[u["use_id"]] for u in selected_uses), "NORMAL3_FIELD_PROFILE_USE_CHANGED")
            pi = pids.index(field["source_profile_id"])
            facet = normal_facet(field["facet"])
            if user and 'facet_family' in field:
                need(type(field['facet_family']) is str and normal_facet(field['facet_family'])==facet,
                     'USER_MATERIAL_FIELD_FACET_FAMILY_CONFLICT')
            if facet == "environment" and field["data_pointer"].startswith(use_prefix + "/"):
                need(len(selected_uses) == 1, "NORMAL3_ONE_USE_ENV_REQUIRED")
                expected_paths = {f"{use_prefix}/{i}/bounded_ENV" for i, u in enumerate(uses) if u in selected_uses}
            elif facet in profile_roots:
                expected_paths = {(profile_prefix if direct else f"{profile_prefix}/{pi}") + "/" + profile_roots[facet]}
            else:
                need(facet == "service_life", "NORMAL3_KNOWN_FACET_REQUIRED")
                life_keys = {u['use_id']: 'service_life_selection' if 'service_life_selection' in u else 'service_life'
                             for u in selected_uses}
                expected_paths = {f"{use_prefix}/{i}/{life_keys[u['use_id']]}" for i, u in enumerate(uses) if u in selected_uses}
                for u in selected_uses:
                    if life_keys[u['use_id']] == 'service_life_selection':
                        from unified_assessment_r1.qualified_facts import validate_service_life_selection
                        validate_service_life_selection(u['service_life_selection'])
                whole_use={f"{use_prefix}/{i}" for i,u in enumerate(uses) if u in selected_uses}
                if field['facet'] in ('life_Use','service_life_Use') and field['data_pointer'] in whole_use:
                    need(len(selected_uses)==1,'NORMAL3_ONE_USE_LIFE_REQUIRED');expected_paths=whole_use
                else:
                    need(all(sha(canonical(u.get(life_keys[u['use_id']]))) == field["value_sha256"] for u in selected_uses), "NORMAL3_LIFE_USE_VALUE_CHANGED")
            need(any(field["data_pointer"] == root or field["data_pointer"].startswith(root + "/") for root in expected_paths),
                 "NORMAL3_FIELD_FACET_PROFILE_USE_POINTER_CHANGED")
            need(field["value_sha256"] == sha(canonical(pointer(data, field["data_pointer"]))), "NORMAL3_FIELD_VALUE_CHANGED")
    attachment = None
    if 'terminal_environment' in reviews:
        from .portable_library_package import validate_terminal_environment
        validate_terminal_environment(reviews['terminal_environment'], rows)
    if user:
        from .material_identity_projection import MaterialIdentityProjection, member
        attachment = member(manifest)
    if 'preparation_contexts' in reviews:
        from .preparation_contexts import PreparationContexts
        contexts = PreparationContexts(reviews['preparation_contexts'], rows)
        from unified_assessment_r1.research_recipe_contexts import validate_recipe_representation_entries
        validate_recipe_representation_entries(contexts, rows,
            {r['record_id']:r['record_ref'] for r in manifest['records']}, reviews.get('terminal_environment', {}))
        if attachment is not None:
            projection = MaterialIdentityProjection(files[attachment['path']], attachment=attachment,
                manifest=manifest, contexts=contexts)
            by_id = {row['record_id']: row for row in rows}
            verified = set()
            for entry, projected in projection.entries.items():
                key = (projected['record_id'], projected['use_id'], projected['source_profile_id'])
                if key not in verified:
                    projection.predecessor(entry, by_id[projected['record_id']])
                    verified.add(key)
    else:
        need(attachment is None, 'MATERIAL_IDENTITY_PROJECTION_PREPARATION_CONTEXTS_REQUIRED')
        need(not any('source_recipe_evidence_entry_id' in u for row in rows
                     for u in row['data'].get('Uses', row['data'].get('technical_evidence', {}).get('selected_Uses', []))),
             'RECIPE_SUCCESSOR_DECLARED_EVIDENCE_MISSING')
    for value in (manifest, records, reviews):
        _clean_source_strings(value)
        _clean_current(value)
    return {"manifest": manifest, "records": records, "reviews": reviews, "members": files,
            "validation": {"rule_version": "mas-user-material-normalized-record/1.0" if user else "col-material-static-normalized-record/1.1", "status": "valid", "numeric_permission": False,
                           "owner_authority_verified_by_codec": False, "Source_issuance_permission": False}}
