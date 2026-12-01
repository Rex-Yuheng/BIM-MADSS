"""Owner-held adapter for exact pool records; no activation or calculation."""
from copy import deepcopy

from .batch_contract import MATERIAL_RULE, need, record_ref


class MaterialStaticProvider:
    def __init__(self, *, pool, read_field, current_guard, rule_version=MATERIAL_RULE, read_fields=None):
        need(pool.mode_id == "material_mode" and callable(read_field) and callable(current_guard),
             "MATERIAL_ORIGINAL_OWNER_READER_PORT_REQUIRED")
        self.pool, self._read_field, self._current = pool, read_field, current_guard
        self.rule_version=rule_version
        need(read_fields is None or callable(read_fields), "MATERIAL_BATCH_READER_PORT_REQUIRED")
        self._read_fields = read_fields

    def read_fields(self, wrapper_ref, requests):
        self._current()
        wrapper_ref, requests = deepcopy(wrapper_ref), deepcopy(requests)
        record_ref(wrapper_ref)
        user=self.rule_version=='mas-user-material-normalized-record/1.0'
        source_schema = wrapper_ref["source_schema_version"]
        need(wrapper_ref["mode_id"] == "material_mode"
             and wrapper_ref["producer_domain"] == ('user_provided' if user else "construction_options_library")
             and (source_schema == self.rule_version or (not user and source_schema == MATERIAL_RULE)),
             "MATERIAL_PUBLIC_CANONICAL_FAMILY_REQUIRED")
        need(type(requests) is list and requests and all(type(item) is dict
             and set(item) == {"source_profile_id", "use_identity", "field_pointer"}
             for item in requests), "MATERIAL_EXACT_FIELD_REQUESTS_REQUIRED")
        loaded, validity = None, None

        def load_record(ref):
            nonlocal loaded, validity
            need(ref == wrapper_ref, "MATERIAL_PROVIDER_RECORD_CHANGED")
            if loaded is None:
                validity = self.pool.get_validity(ref)
                need(validity["record_ref"] == ref and validity["status"] == "active",
                     "MATERIAL_CURRENT_RECORD_REVOKED")
                # The original SQL port binds identity, row hash and rule before
                # returning its opaque validation_ref; no caller-supplied report.
                rule=self.rule_version
                if user:
                    from .user_material_package_r1 import selected_validation_rule
                    rule=selected_validation_rule(self.pool,ref)
                loaded = self.pool.get_record(ref, rule_version=rule, include_provenance=False)
                if self.rule_version in ("col-material-static-normalized-record/1.1","mas-user-material-normalized-record/1.0"):
                    selected={(item['source_profile_id'],item['use_identity'].get('use_id')) for item in requests}
                    loaded['field_index']=[]
                    for pid,uid in selected:
                        loaded['field_index'].extend(self.pool.lookup(ref,kind='field',source_profile_id=pid,use_id=uid))
            return loaded if self._read_fields is not None else deepcopy(loaded)

        if self._read_fields is not None:
            result = self._read_fields(wrapper_ref, requests=requests, load_record=load_record)
        else:
            result = [self._read_field(wrapper_ref, load_record=load_record, **request)
                      for request in requests]
        need(loaded is not None and self.pool.get_validity(wrapper_ref) == validity,
             "MATERIAL_VALIDITY_CHANGED_DURING_READ")
        self._current()
        return result

    def read_field(self, wrapper_ref, *, source_profile_id, use_identity, field_pointer):
        return self.read_fields(wrapper_ref, [{"source_profile_id": source_profile_id,
            "use_identity": use_identity, "field_pointer": field_pointer}])[0]
