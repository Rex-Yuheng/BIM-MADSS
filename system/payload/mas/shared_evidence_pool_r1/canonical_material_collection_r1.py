"""Mode-free collection API over unchanged signed Source/storage transport.

The fixed legacy storage key exists only in this boundary. It is never an
assessment selector, permission, session, public reference or partition choice.
"""
from copy import deepcopy
import hashlib
from .batch_contract import MATERIAL_RULE, need, parse_batch, canonical
from .shared_pool import PoolReader
from .material_static_provider_r1 import MaterialStaticProvider

LEGACY_SOURCE_STORAGE_KEY = "material_mode"
PUBLIC_KEYS = {"producer_domain", "source_schema_version", "permanent_id", "record_version", "sha256"}


def collection_binding_selected(binding):
    return "record_collections" in binding


def validate_collection_binding(config, binding, capability):
    need(config["pool_id"] == binding["pool_id"] and
         binding["record_collections"] in (["canonical_material"],
             ["canonical_material", "uploaded_service_package"]), "CANONICAL_EXACT_COLLECTION_AND_POOL_REQUIRED")
    need(type(capability) is dict and capability.get("enabled") is True and any(family in binding['allowed_batch_sources'] for family in (
         {"producer_domain": "construction_options_library", "source_schema_version": MATERIAL_RULE},
         {"producer_domain":"user_provided","source_schema_version":"mas-user-material-normalized-record/1.0"})),
         "CANONICAL_ORIGINAL_IMPORT_COLLECTION_NOT_SELECTED")


def source_transport_ref(ref):
    need(type(ref) is dict and set(ref) == PUBLIC_KEYS, "CANONICAL_FIVE_FIELD_RECORD_REFERENCE_REQUIRED")
    return {**deepcopy(ref), "mode_id": LEGACY_SOURCE_STORAGE_KEY}


def parse_canonical_source(raw, *, validate_static, canonical_material):
    return parse_batch(raw, mode_id=LEGACY_SOURCE_STORAGE_KEY,
        validate_static=validate_static, canonical_material=canonical_material)


def original_storage_reader(config):
    return PoolReader(config, mode_id=LEGACY_SOURCE_STORAGE_KEY)


class CanonicalMaterialCollection:
    def __init__(self, lifetime):
        self.lifetime = lifetime
        lifetime.replay("read_canonical_material_collection")
        self._metadata_builtin_only = lifetime.canonical_material is None and getattr(lifetime,'user_material',None) is None
        need((self._metadata_builtin_only and getattr(lifetime, 'installed_strategy', None) is not None) or
             ((lifetime.canonical_material is not None or getattr(lifetime,'user_material',None) is not None) and collection_binding_selected(lifetime.binding)),
             "CANONICAL_MATERIAL_COLLECTION_NOT_SELECTED")
        self.pool_id = lifetime.config["pool_id"]
        self.rule_version = None if lifetime.canonical_material is None else lifetime.canonical_material.validation_rule
        self.reservation = lifetime.broker.file_lease()
        try:
            from .owner_lifetime import _pool_io_window
            with _pool_io_window(lifetime, "reader"):
                self._storage = PoolReader.metadata(lifetime.config) if self._metadata_builtin_only else original_storage_reader(lifetime.config)
        except BaseException:
            self.reservation.close()
            raise
        self._provider = None if lifetime.canonical_material is None else MaterialStaticProvider(pool=self._storage,
            read_field=lifetime.canonical_material.read_field, read_fields=lifetime.canonical_material.read_fields,
            current_guard=self._external_current, rule_version=self.rule_version)
        from .user_material_package_r1 import RULE,read_user_field,read_user_fields
        self._user_provider=None if getattr(lifetime,'user_material',None) is None else MaterialStaticProvider(pool=self._storage,
            read_field=read_user_field,read_fields=read_user_fields,current_guard=self._user_current,rule_version=RULE)

    def _current(self):
        self.lifetime.replay("read_canonical_material_collection")
        if self.lifetime.canonical_material is not None:
            self.lifetime.canonical_material.replay_current()
        else:
            need(getattr(self.lifetime, 'installed_strategy', None) is not None, 'BUILTIN_METADATA_INSTALLED_STRATEGY_REQUIRED')

    def _user_current(self):
        need(getattr(self.lifetime,'user_material',None) is not None,'USER_MATERIAL_INPUT_NOT_SELECTED')
        self._current();self.lifetime.user_material.replay_current()

    def _record_current(self,ref):
        from .user_material_package_r1 import PRODUCER,RULE
        if ref.get('producer_domain')==PRODUCER and ref.get('source_schema_version')==RULE:
            self._user_current();return RULE
        self._external_current();return self.rule_version

    def _external_current(self):
        need(self.lifetime.canonical_material is not None, 'CANONICAL_EXTERNAL_SOURCE_NOT_SELECTED')
        self._current()

    def get_record(self, ref):
        rule=self._record_current(ref)
        transport = source_transport_ref(ref)
        validity = self._storage.get_validity(transport)
        need(validity["status"] == "active", "CANONICAL_CURRENT_RECORD_REVOKED")
        selected_rule=rule
        if self._user_provider is not None and rule==self._user_provider.rule_version:
            from .user_material_package_r1 import selected_validation_rule
            selected_rule=selected_validation_rule(self._storage,transport)
        loaded = self._storage.get_record(transport, rule_version=selected_rule, include_provenance=False)
        need(self._storage.get_validity(transport) == validity, "CANONICAL_VALIDITY_CHANGED_DURING_READ")
        self._record_current(ref)
        # Whole signed raw bytes remain evidence; the normal consumer receives
        # the exact canonical data, validation and public locator only.
        result={"record_ref": deepcopy(ref), "data": deepcopy(loaded["record"]["data"]),
                "validation": deepcopy(loaded["validation"]), "validation_ref": deepcopy(loaded["validation_ref"])}
        if self._user_provider is not None and rule==self._user_provider.rule_version:
            from .user_material_package_r1 import MATURITY
            result.update(**MATURITY,source_refs=deepcopy(loaded['record']['source_refs']),
                review_claims=deepcopy(loaded['validation']['limits'][0]['claimed_reviews']),provisional_early_screening_only=True)
        return result

    def _issued_family(self, ref, validation_rule):
        need(type(validation_rule) is str and validation_rule,'CANONICAL_EXACT_ISSUED_VALIDATION_RULE_REQUIRED')
        family={k:ref[k] for k in ('producer_domain','source_schema_version')}
        need(family in self.lifetime.binding['allowed_batch_sources'] and ref['source_schema_version'] in
             ('mas-lcc-service-price-fact/1.0','mas-lcc-service-use/1.1'),'CANONICAL_ISSUED_SERVICE_FAMILY_NOT_SELECTED')

    def get_issued_record(self, ref, *, validation_rule):
        """Exact already-imported service facts; no inferred import, purpose or Use."""
        self._external_current();transport=source_transport_ref(ref);self._issued_family(ref,validation_rule)
        validity=self._storage.get_validity(transport)
        need(validity['status']=='active','CANONICAL_CURRENT_RECORD_REVOKED')
        loaded=self._storage.get_record(transport,rule_version=validation_rule,include_provenance=False)
        need(self._storage.get_validity(transport)==validity,'CANONICAL_VALIDITY_CHANGED_DURING_READ');self._external_current()
        return dict(record_ref=deepcopy(ref),raw=loaded['raw'],record=deepcopy(loaded['record']),members=deepcopy(loaded['members']),
            validation=deepcopy(loaded['validation']),validation_ref=deepcopy(loaded['validation_ref']),scientific_ready=False)

    def get_internal_removal_record(self, ref, *, validation_rule):
        """Human-directed internal service DATA; original pool integrity remains required."""
        self._current();transport=source_transport_ref(ref)
        from .internal_removal_package_r1 import RULE,FAMILIES
        if validation_rule==RULE and self.lifetime.installed_strategy is not None:
            need(ref['producer_domain']=='construction_options_library' and ref['source_schema_version'] in FAMILIES,
                'CANONICAL_ISSUED_SERVICE_FAMILY_NOT_SELECTED')
        else:self._issued_family(ref,validation_rule)
        validity=self._storage.get_validity(transport)
        need(validity['status']=='active','CANONICAL_CURRENT_RECORD_REVOKED')
        loaded=self._storage.get_record(transport,rule_version=validation_rule,include_provenance=False)
        need(self._storage.get_validity(transport)==validity,'CANONICAL_VALIDITY_CHANGED_DURING_READ')
        self._current()
        return dict(record_ref=deepcopy(ref),raw=loaded['raw'],record=deepcopy(loaded['record']),
            members=deepcopy(loaded['members']),validation=deepcopy(loaded['validation']),validation_ref=deepcopy(loaded['validation_ref']),scientific_ready=False)

    def get_internal_removal_member(self, ref, member_ref, *, validation_rule, expected_validation_ref):
        loaded=self.get_internal_removal_record(ref,validation_rule=validation_rule)
        need(loaded['validation_ref']==expected_validation_ref,'LCC_POOL_TASK_SOURCE_VALIDATION_CHANGED')
        matches=[row for row in loaded['members'] if row['sha256']==member_ref['sha256']
            and row['bytes']==member_ref['bytes'] and row['path']==member_ref.get('member_path',member_ref.get('path'))]
        need(len(matches)==1,'POOL_EXACT_RECORD_MEMBER_NOT_FOUND')
        raw=self._storage.get_member(source_transport_ref(ref),member_ref['sha256'])
        self._current()
        return raw

    def check_internal_removal_current(self, ref, expected_validation_ref, *, validation_rule):
        loaded=self.get_internal_removal_record(ref,validation_rule=validation_rule)
        need(loaded['validation_ref']==expected_validation_ref,'LCC_POOL_TASK_SOURCE_VALIDATION_CHANGED')
        return {'record_ref':deepcopy(ref),'validation_ref':deepcopy(loaded['validation_ref'])}

    def list_builtin_service_record_refs(self):
        """Current installer-selected permanent DATA, not project-upload authority."""
        self._current()
        need(self.lifetime.installed_strategy is not None, 'BUILTIN_SERVICE_INSTALLED_STRATEGY_REQUIRED')
        from normal_entry_pool_bridge_r1 import selected_builtin_reference_data_ref
        selected = selected_builtin_reference_data_ref('builtin_service_package')
        if selected is None:
            return []
        refs = self._storage.builtin_service_refs(selected['sha256'])
        self._current()
        return [{key: value for key, value in ref.items() if key != 'mode_id'} for ref in refs]

    def get_builtin_scaffold_record(self, ref):
        from .builtin_scaffold_data import SCHEMA, PRODUCER, validate_kit
        self._current()
        need(ref.get('source_schema_version') == SCHEMA and ref.get('producer_domain') == PRODUCER,
             'BUILTIN_SCAFFOLD_EXACT_DATA_FAMILY_REQUIRED')
        transport = source_transport_ref(ref)
        validity = self._storage.get_validity(transport)
        need(validity['status'] == 'active', 'BUILTIN_SCAFFOLD_DATA_REVOKED')
        loaded = self._storage.get_record(transport, rule_version=SCHEMA, include_provenance=False)
        data = loaded['record']['data'];validate_kit(data)
        need(data['kit_id'] == ref['permanent_id'] and data['version'] == ref['record_version'],
             'BUILTIN_SCAFFOLD_DATA_IDENTITY_MISMATCH')
        need(self._storage.get_validity(transport) == validity, 'BUILTIN_SCAFFOLD_VALIDITY_CHANGED_DURING_READ')
        self._current()
        return dict(record_ref=deepcopy(ref), data=deepcopy(data), validation_ref=deepcopy(loaded['validation_ref']))

    def selected_service_records(self, release_ref, *, package_kind, include_gaps=False):
        self._current()
        records = self._storage.selected_service_records(release_ref, package_kind=package_kind, include_gaps=include_gaps)
        self._current()
        return deepcopy(records)

    def service_package_validation(self, release_ref, *, package_kind):
        self._current()
        result = self._storage.service_package_validation(release_ref, package_kind=package_kind)
        self._current()
        return deepcopy(result)

    def selected_service_refs(self, release_ref, *, package_kind):
        self._current()
        refs = self._storage.selected_service_refs(release_ref, package_kind=package_kind)
        self._current()
        return deepcopy(refs)

    def get_selected_service_record(self, release_ref, *, package_kind, record_ref, historical=False):
        self._current()
        record = self._storage.get_selected_service_record(release_ref, package_kind=package_kind,
            record_ref=record_ref, historical=historical)
        self._current()
        return deepcopy(record)

    def list_builtin_scaffold_records(self):
        self._current()
        refs = self._storage.builtin_scaffold_refs()
        return [self.get_builtin_scaffold_record({key:value for key,value in ref.items() if key != 'mode_id'}) for ref in refs]

    def read_fields(self, ref, requests):
        rule=self._record_current(ref)
        provider=self._user_provider if self._user_provider is not None and rule==self._user_provider.rule_version else self._provider
        views = provider.read_fields(source_transport_ref(ref), requests)
        for view in views:
            view["record_ref"] = deepcopy(ref)
        return views

    def check_current(self, ref, expected_validation_ref, *, validation_rule=None):
        """Check held immutable-fact identity and fresh state without field parsing."""
        selected_rule=self._record_current(ref)
        transport = source_transport_ref(ref)
        if validation_rule is not None:self._issued_family(ref,validation_rule)
        rule=selected_rule if validation_rule is None else validation_rule
        if validation_rule is None and self._user_provider is not None and rule==self._user_provider.rule_version:
            from .user_material_package_r1 import selected_validation_rule
            rule=selected_validation_rule(self._storage,transport,expected_validation_ref=expected_validation_ref)
        identity, _ = self._storage._record(transport)
        validity = self._storage.get_validity(transport)
        need(validity["status"] == "active", "CANONICAL_CURRENT_RECORD_REVOKED")
        selected = self._storage.db.execute(
            "SELECT v.validation_sha,length(b.raw) FROM static_validations v JOIN blobs b ON b.sha256=v.validation_sha "
            "WHERE v.identity=? AND v.content_sha=? AND v.rule_version=?", (identity, ref["sha256"], rule)).fetchone()
        need(selected is not None, "CANONICAL_SELECTED_VALIDATION_RULE_NOT_EVALUATED")
        observed = {"sha256": selected[0], "bytes": selected[1]}
        need(observed == expected_validation_ref, "CANONICAL_FROZEN_VALIDATION_REFERENCE_CHANGED")
        need(self._storage.get_validity(transport) == validity, "CANONICAL_VALIDITY_CHANGED_DURING_READ")
        self._record_current(ref)
        return {"record_ref": deepcopy(ref), "validation_ref": observed,
                "validity": {**validity, "record_ref": deepcopy(ref)}}

    def accepted_releases(self):
        self._current();result=self._storage.accepted_packages();self._current();return result

    def publication_pool_revision(self):
        """Original committed change revision for material-display dependencies."""
        self._current()
        if self._metadata_builtin_only:
            revision = self._storage.db.execute("SELECT COALESCE(MAX(revision),0) FROM changes WHERE mode_id=?",
                                                (LEGACY_SOURCE_STORAGE_KEY,)).fetchone()[0]
        else:
            revision = self._storage.get_revision()
        self._current()
        return self.pool_id, revision

    def lookup_fields(self, ref, *, source_profile_id=None, use_id=None, facet=None, module=None, limit=1024):
        self._record_current(ref);transport=source_transport_ref(ref)
        validity=self._storage.get_validity(transport)
        need(validity['status']=='active','CANONICAL_CURRENT_RECORD_REVOKED')
        result=self._storage.lookup(transport,kind='field',source_profile_id=source_profile_id,use_id=use_id,facet=facet,module=module,limit=limit)
        need(self._storage.get_validity(transport)==validity,'CANONICAL_VALIDITY_CHANGED_DURING_READ')
        self._record_current(ref);return result

    def library_index(self, *, package, canonical_slot_id, limit=4096, record_refs=None, binding_only=False, reference_only=False):
        self._current()
        need(not reference_only or (record_refs is None and not binding_only), 'REFERENCE_INDEX_NOT_NATIVE_BINDING')
        result=[]
        if record_refs is not None:
            need(type(record_refs) is list and record_refs, 'EXACT_BINDING_RECORD_REFERENCES_REQUIRED')
            selected={canonical(ref):source_transport_ref(ref) for ref in record_refs}
            need(len(selected)==len(record_refs), 'EXACT_BINDING_RECORD_REFERENCES_REQUIRED')
        else:
            need(not binding_only, 'EXACT_BINDING_RECORD_REFERENCES_REQUIRED')
            selected={None:None}
        kinds=(('profile',None),('Use',None),('field','physical'))
        if not binding_only:kinds+=(('field','environment'),('environment_reference','environment'))
        for transport in selected.values():
            for kind,facet in kinds:
                result.extend(self._storage.lookup(transport,package=package,slot=canonical_slot_id,kind=kind,facet=facet,limit=limit))
        refs={canonical(row['record_ref']):source_transport_ref(row['record_ref']) for row in result}
        if record_refs is not None:
            need(set(refs)==set(selected), 'EXACT_BINDING_RECORD_NOT_IN_SELECTED_LIBRARY_SLOT')
        for ref in refs.values():
            self._record_current(ref)
            # Reference readers diagnose revoked records individually in get_record.
            # This index grants neither consumption nor native binding permission.
            if not reference_only:
                need(self._storage.get_validity(ref)['status']=='active','CANONICAL_CURRENT_RECORD_REVOKED')
        self._current();return result

    def reference_source_facts(self, ref, *, source_profile_id, use_id):
        """Exact derived facts under the same current-record checks as fields."""
        self._record_current(ref); transport = source_transport_ref(ref)
        validity = self._storage.get_validity(transport)
        need(validity['status'] == 'active', 'CANONICAL_CURRENT_RECORD_REVOKED')
        rows = self._storage.lookup(transport, kind='environment_reference',
            source_profile_id=source_profile_id, use_id=use_id, facet='environment')
        need(self._storage.get_validity(transport) == validity, 'CANONICAL_VALIDITY_CHANGED_DURING_READ')
        self._record_current(ref)
        return rows

    def potential_reference_index(self, *, packages, canonical_slot_id):
        """Bounded ENV index dependencies, never candidate eligibility or facts."""
        need(type(packages) is list and type(canonical_slot_id) is str and canonical_slot_id,
             'REFERENCE_INDEX_EXACT_ADOPTED_PACKAGES_AND_SLOT_REQUIRED')
        selected={canonical(package):package for package in packages}
        self._current()
        rows=[];contributing=[]
        for package in selected.values():
            indexed=self._storage.lookup(package=package,slot=canonical_slot_id,kind='field',facet='environment',limit=4096)
            rows.extend(indexed)
            if indexed:contributing.append(deepcopy(package))
            need(len(rows)<=4096,'REFERENCE_INDEX_RESOURCE_BUDGET_EXCEEDED')
        refs={canonical(row['record_ref']):row['record_ref'] for row in rows}
        states=[];families=set()
        for ref in refs.values():
            family=(ref['producer_domain'],ref['source_schema_version'])
            if family not in families:
                self._record_current(ref);families.add(family)
            validity=self._storage.get_validity(source_transport_ref(ref))
            states.append({'record_ref':deepcopy(ref),'validity':{**validity,'record_ref':deepcopy(ref)}})
        self._current()
        payload={'schema_version':'mas-potential-env-reference-index/1.0','pool_id':self.pool_id,
            'canonical_slot_id':canonical_slot_id,
            'indexed_field_bindings':[value for key,value in sorted({canonical(row):row for row in rows}.items())],
            'record_states':sorted(states,key=canonical),'scientific_admission_created':False}
        return {**deepcopy(payload),'potential_reference_sha256':hashlib.sha256(canonical(payload)).hexdigest(),
            'contributing_packages':sorted(contributing,key=canonical)}

    def preparation_contexts(self, package):
        """Read explicit-version declarations from the original durable pool."""
        self._current()
        imported = self._storage.package_evidence(package)
        value = imported['reviews'].get('preparation_contexts')
        manifest = imported['manifest']
        result = {'package_ref':deepcopy(package),'reviews_ref':deepcopy(imported['reviews_ref']),
                  'metadata':deepcopy(value),
                  'record_refs':[deepcopy(row['record_ref']) for row in manifest['records']]}
        if 'terminal_environment' in imported['reviews']:
            result['terminal_environment'] = deepcopy(imported['reviews']['terminal_environment'])
            result['terminal_record_refs'] = {
                row['record_id']: deepcopy(row['record_ref']) for row in manifest['records']}
        if manifest.get('schema_version') == 'mas-evidence-batch/1.2':
            from .material_identity_projection import member
            attachment = member(manifest)
            if attachment is not None:
                self._user_current()
                result['identity_projection'] = {'manifest': deepcopy(manifest), 'attachment': deepcopy(attachment),
                    'raw': self._storage.get_package_attachment(**package, member_sha256=attachment['sha256'])}
        self._current()
        return result

    def preparation_identity_record(self, ref):
        """Resolve the one current raw-record-shaped value needed for inversion."""
        from .user_material_package_r1 import RULE, selected_validation_rule
        need(self._record_current(ref) == RULE, 'USER_MATERIAL_IDENTITY_PROJECTION_FAMILY_REQUIRED')
        transport = source_transport_ref(ref)
        validity = self._storage.get_validity(transport)
        need(validity['status'] == 'active', 'CANONICAL_CURRENT_RECORD_REVOKED')
        rule = selected_validation_rule(self._storage, transport)
        loaded = self._storage.get_record(transport, rule_version=rule, include_provenance=False)
        need(self._storage.get_validity(transport) == validity, 'CANONICAL_VALIDITY_CHANGED_DURING_READ')
        self._record_current(ref)
        return deepcopy(loaded['record'])

    def library_release_members(self, package):
        """Exact selected imported manifest membership, without another raw-source reader."""
        self._current()
        imported=self._storage.package_evidence(package)
        refs=[deepcopy(row['record_ref']) for row in imported['manifest']['records']]
        need(refs and len(refs)<=4096 and len({canonical(ref) for ref in refs})==len(refs),'EXACT_BOUNDED_RELEASE_MEMBERSHIP_REQUIRED')
        self._current();return refs

    def imported_material_lineage(self, query):
        """Optional migration provenance, read through this original pool lifetime."""
        from .imported_material_lineage_r1 import read_imported_lineage
        self._current()
        result=read_imported_lineage(self,query)
        self._current()
        return result

    def close(self):
        try:
            self._storage.close()
        finally:
            self.reservation.close()


def canonical_material_collection(lifetime):
    key = "canonical_material_collection"
    if key not in lifetime.readers:
        reader = CanonicalMaterialCollection(lifetime)
        lifetime.resources.callback(reader.close)
        lifetime.readers[key] = reader
    return lifetime.readers[key]
