"""Deterministic canonical Source ports over the original Root-held facts.

The selection belongs to the existing MaterialPipelineAdmission policy. No
package assertion, fixture flag or successful callback supplies that selection.
"""
from copy import deepcopy
from .batch_contract import canonical, document, need, sha

DECLARED_BATCH = "structure-exact-issued-static-material-source-batch-interface-and-data-bridge/1.1"
DECLARED_STATUS = "ROOT_ACCEPTED_EXACT_DECLARED_ORIGINAL_COL_STATIC_SOURCE_BATCH_FOR_ORIGINAL_MAS_RECEIVER_NOT_CALCULATION"
ROOT_ISSUER = {"role": "structure_control", "thread_id": "01a1231f-0068-7a00-b17e-4a00e7dd78ff"}


class OriginalCanonicalSourceAuthority:
    def __init__(self, authority, *, service=None, resources=None):
        from material_pipeline_integration_r1.admission import MaterialPipelineAdmission
        need(type(authority) is MaterialPipelineAdmission and authority.fixture_only is False,
             "CANONICAL_ORIGINAL_PIPELINE_AUTHORITY_REQUIRED")
        self.authority = authority
        self.selection = deepcopy(authority.policy.get("canonical_source_authority"))
        need(type(self.selection) is dict and self.selection.get("schema_version") in (
             "mas-original-canonical-source-authority-selection/1.0",
             "mas-original-canonical-source-authority-selection/1.1"), "CANONICAL_CURRENT_SOURCE_SELECTION_REQUIRED")
        self._receipts = None
        self._documents = {}
        self._representation_bridges = {}
        self._portable = None
        selected=self.selection.get('portable_resources')
        if selected is not None:
            need(service is not None and resources is not None,'CANONICAL_ORIGINAL_PORTABLE_RESOURCE_LIFETIME_REQUIRED')
            from .portable_source_resources_r1 import bind_portable_resources
            self._portable=bind_portable_resources(authority=authority,service=service,resources=resources,selection=selected,receiving_ref=self.selection['receiving_contract_ref'])
        self.replay_current()

    def _read(self, ref):
        if self._portable is not None and ref!=self.selection['catalogue_ref']:return self._portable.read(ref)
        need(type(ref) is dict and set(ref) == {"relative_path", "bytes", "sha256"},
             "CANONICAL_HELD_SOURCE_EXACT_REF_REQUIRED")
        raw = self.authority.sources.raw.get(ref["relative_path"])
        need(type(raw) is bytes and len(raw) == ref["bytes"] and sha(raw) == ref["sha256"],
             "CANONICAL_SOURCE_NOT_IN_ORIGINAL_HELD_AUTHORITY")
        return raw

    def _document(self, ref):
        key=canonical(ref)
        if key not in self._documents:self._documents[key]=document(self._read(ref))
        return self._documents[key]

    def _validate_normal3_groups(self, declared):
        from .normal3_source_facts_r1 import verify_current_batch,verify_legacy_representation,verify_postissue_nr,RECEIVING
        groups={}
        for item in self.selection['materials']:
            groups.setdefault(canonical(item['receiving_qualification_ref']),[]).append(item)
        result={}
        for items in groups.values():
            received=self._document(items[0]['receiving_qualification_ref'])
            need(received.get('schema_version')==RECEIVING,'CANONICAL_NORMAL3_BATCH_RECEIVING_FAMILY_REQUIRED')
            members=received['members']
            for member in members:
                need(member['source_package']==declared[canonical(member['material_identity'])]['source_package'],
                     'CANONICAL_DECLARED_SOURCE_PACKAGE_CHANGED')
            owner_ref=received['owner_mechanical_acceptance_ref']
            for item in items:
                need(all(item['owner_acceptance_ref'][k]==owner_ref[k] for k in ('bytes','sha256')),
                     'CANONICAL_SELECTED_WHOLE_OWNER_BYTES_CHANGED')
            if 'source_evidence' in received:
                from .normal3_source_facts_r1 import verify_multi_source_batch
                verified,bridges=verify_multi_source_batch(received,owner_raw=self._read(owner_ref),selected=items,
                    source_state_id=self.selection['source_state_id'],read=self._read)
                for current,member in bridges.items():
                    self._representation_bridges[current]=canonical(dict(
                        schema_version='mas-root-qualified-normal3-representation-equivalence/1.0',
                        original_issued_subject=member['original_issued_subject'],current_representation_subject=member['current_representation_subject'],
                        receiving_qualification_ref=items[0]['receiving_qualification_ref'],
                        representation_equivalence_ref=member['representation_equivalence_ref'],
                        **({'original_receiving_qualification_ref':member['original_receiving_qualification_ref']}
                           if 'original_receiving_qualification_ref' in member else {})))
                need(not set(result).intersection(verified),'CANONICAL_DUPLICATE_ORIGINAL_OWNER_SELECTION')
                result.update(verified)
                continue
            envelope=self._document(received['Source_envelope_ref'])
            roles=self._document(received['Source_roles_ref'])
            origin=self._document(received['owner_origin_ref'])
            verified=verify_current_batch(received,envelope=envelope,roles=roles,owner_raw=self._read(owner_ref),
                origin=origin,selected=items,source_state_id=self.selection['source_state_id'])
            for member in members:
                if 'original_issued_subject' in member:
                    verify_legacy_representation(member,read=self._read)
                    self._representation_bridges[canonical(member['current_representation_subject']['record_ref'])]=canonical(dict(
                        schema_version='mas-root-qualified-normal3-representation-equivalence/1.0',
                        original_issued_subject=member['original_issued_subject'],current_representation_subject=member['current_representation_subject'],
                        original_receiving_qualification_ref=member['original_receiving_qualification_ref'],
                        receiving_qualification_ref=items[0]['receiving_qualification_ref'],representation_equivalence_ref=member['representation_equivalence_ref']))
            nr=self._document(received['owner_acceptance_NR_ref'])
            verify_postissue_nr(received,envelope=envelope,origin=origin,nr=nr,current_status=self._document(nr['current_Owner_status_ref']))
            need(not set(result).intersection(verified),'CANONICAL_DUPLICATE_ORIGINAL_OWNER_SELECTION')
            result.update(verified)
        return result

    def replay_current(self):
        self.authority.replay()
        need(self.authority.policy.get("canonical_source_authority") == self.selection,
             "CANONICAL_SOURCE_SELECTION_CHANGED")
        if self._receipts is not None:
            return
        self._receipts = self._validate_selected_facts()

    def _declared_members(self, contract):
        """One explicit complete set, selected by the existing held authority."""
        from unified_assessment_r1.catalogue.canonical_identity import validate_catalogue, validate_identity, validate_active_payload
        need(contract.get("status") == DECLARED_STATUS and contract.get("issuer") == ROOT_ISSUER
             and contract.get("source_state_id") == self.selection["source_state_id"],
             "CANONICAL_QUALIFIED_DECLARED_BATCH_CONTRACT_REQUIRED")
        need(self.selection.get("schema_version") == "mas-original-canonical-source-authority-selection/1.1"
             and self.selection.get("receiving_context") == "normal",
             "CANONICAL_EXPLICIT_NORMAL_DECLARED_SELECTION_REQUIRED")
        catalogue = self._document(self.selection["catalogue_ref"])
        validate_catalogue(catalogue)
        members, selected = contract.get("members"), self.selection.get("materials")
        need(type(members) is list and bool(members) and type(selected) is list and bool(selected),
             "CANONICAL_COMPLETE_DECLARED_MATERIAL_SET_REQUIRED")
        declared, chosen = {}, set()
        for member in members:
            identity = member["material_identity"]
            validate_active_payload(identity)
            slots = [row for row in catalogue["material_slots"]
                     if identity.get("permanent_object_id", "").startswith(row["permanent_id_prefix"] + "-")]
            need(len(slots) == 1, "CANONICAL_DECLARED_CURRENT_CATALOGUE_ID_REQUIRED")
            validate_identity(identity, slots[0]["slot_id"], catalogue)
            key = canonical(identity)
            need(key not in declared, "CANONICAL_DUPLICATE_DECLARED_MATERIAL_IDENTITY")
            declared[key] = member
        for item in selected:
            key = canonical(item["material_identity"])
            need(key in declared and key not in chosen, "CANONICAL_EXACT_UNIQUE_DECLARED_SELECTION_REQUIRED")
            chosen.add(key)
            need(item["receiving_contract_ref"] == self.selection["receiving_contract_ref"],
                 "CANONICAL_DECLARED_BATCH_CONTRACT_SUBSTITUTION_REFUSED")
            # The held MAS copy and original issuer locator can differ. Their
            # exact bytes/hash must be the qualification named by this member.
            expected = declared[key]["receiving_qualification_ref"]
            need(all(item["receiving_qualification_ref"][field] == expected[field] for field in ("bytes", "sha256")),
                 "CANONICAL_DECLARED_RECEIVING_QUALIFICATION_CHANGED")
        need(chosen == set(declared), "CANONICAL_COMPLETE_DECLARED_MATERIAL_SET_REQUIRED")
        return declared

    def _validate_selected_facts(self):
        """Static original-fact comparison; the caller separately owns current authority."""
        contract = self._document(self.selection["receiving_contract_ref"])
        declared = self._declared_members(contract) if contract.get("schema_version") == DECLARED_BATCH else None
        if declared is None:
            need(self.selection.get("receiving_context") == "history_recovery",
                 "CANONICAL_LEGACY_RECEIVER_REQUIRES_EXPLICIT_HISTORY_RECOVERY")
        need(declared is not None or (contract.get("schema_version") == "structure-exact-issued-static-material-source-batch-interface-and-data-bridge/1.0"
             and contract.get("status") == "ROOT_ACCEPTED_NINE_EXACT_ORIGINAL_COL_STATIC_SOURCE6_FOR_ORIGINAL_MAS_RECEIVER_NOT_CALCULATION"
             and contract.get("source_state_id") == self.selection["source_state_id"]),
             "CANONICAL_ORIGINAL_OLD9_RECEIVING_CONTRACT_REQUIRED")
        need(type(self.selection.get("materials")) is list and self.selection["materials"],
             "CANONICAL_EXACT_MATERIAL_SOURCE_SELECTION_REQUIRED")
        if declared is not None:
            receipts=[self._document(item['receiving_qualification_ref']) for item in self.selection['materials']]
            if any(r.get('schema_version')=='structure-exact-issued-static-material-source-receiving-qualification/1.1' for r in receipts):
                return self._validate_normal3_groups(declared)
        selected = {}
        for item in self.selection["materials"]:
            identity = item["material_identity"]
            selected_contract = contract if declared is not None else self._document(item["receiving_contract_ref"])
            need(selected_contract.get("source_state_id") == self.selection["source_state_id"],
                 "CANONICAL_SELECTED_RECEIVING_STATE_CHANGED")
            if declared is not None:
                members = [declared[canonical(identity)]]
            elif selected_contract == contract:
                members = [m for m in contract["members"] if m["material_identity"] == identity]
            else:
                need(selected_contract.get("schema_version") == "structure-exact-issued-core002-material5-interface-and-data-bridge/1.0"
                     and selected_contract.get("status") == "ROOT_ACCEPTED_EXACT_ORIGINAL_COL_STATIC_SOURCE6_FOR_ORIGINAL_MAS_RECEIVER_NOT_CALCULATION"
                     and identity["permanent_object_id"] == "EW-CORE-002",
                     "CANONICAL_INDEPENDENT_CORE002_RECEIVING_CONTRACT_REQUIRED")
                members = [{"material_identity": identity, "source_package": selected_contract["source_package"]}]
            need(len(members) == 1, "CANONICAL_MATERIAL_NOT_IN_ORIGINAL_RECEIVING_SCOPE")
            received = self._document(item["receiving_qualification_ref"])
            need(received.get("decision") == "accepted_exact_static_material_source_subject_for_original_receiver_only"
                 and received.get("material_identity") == identity
                 and received.get("source_package") == members[0]["source_package"],
                 "CANONICAL_CURRENT_EXACT_RECEIVING_QUALIFICATION_REQUIRED")
            nr = self._document(received["owner_acceptance_NR_ref"])
            origin = self._document(item["owner_origin_ref"])
            envelope = self._document(received["Source_envelope_ref"])
            status = nr["source_owner_acceptance"]
            scope = received["exact_reviewed_static_scope"]
            if declared is not None:
                from unified_assessment_r1.catalogue.canonical_identity import validate_active_payload
                validate_active_payload(scope["record_ref"])
                need(received.get("issuer") == ROOT_ISSUER
                     and received.get("subject") == envelope.get("subject")
                     and envelope["subject"]["data_sha256"] == scope["data_sha256"]
                     and envelope["subject"]["content_set_digest"] == scope["content_set_digest"],
                     "CANONICAL_DECLARED_FULL_SUBJECT_OR_ISSUER_CHANGED")
            need(status.get("decision") == "accepted_not_revoked" and status["material_identity"] == identity
                 and status["Source_identity"] == envelope["Source_identity"]
                 and status["Source_identity"] == {"id": received["source_package"]["id"],
                                                     "version": received["source_package"]["version"]}
                 and status["actual_original_review_scope"]["record_ref"] == scope["record_ref"]
                 and origin["material_identity"] == identity
                 and origin["accepted_static_scope"]["record_ref"] == scope["record_ref"]
                 and envelope["subject"]["material_identity"] == identity
                 and envelope["subject"]["record_ref"] == scope["record_ref"],
                 "CANONICAL_CURRENT_OWNER_SOURCE_IDENTITY_OR_NR_CHANGED")
            for key in ("data_sha256", "content_set_digest", "covered_field_ids", "covered_profile_ids", "covered_use_ids"):
                need(status["actual_original_review_scope"][key] == scope[key]
                     and origin["accepted_static_scope"][key] == scope[key],
                     "CANONICAL_ORIGINAL_OWNER_EXACT_STATIC_SCOPE_CHANGED")
            raw = self._read(item["owner_acceptance_ref"])
            acceptance = document(raw)
            need(acceptance.get("accepted") is True and acceptance.get("status") == "accepted"
                 and acceptance["material_identity"] == identity and acceptance["record_ref"] == scope["record_ref"]
                 and acceptance["issuer"]["owner_domain"] == "construction_options_library"
                 and acceptance["issuer"]["control_thread_id"] == origin["original_owner_task_id"],
                 "CANONICAL_INDEPENDENT_ORIGINAL_OWNER_RECEIPT_CHANGED")
            for key in ("data_sha256", "content_set_digest", "covered_field_ids", "covered_profile_ids", "covered_use_ids"):
                need(acceptance[key] == scope[key], "CANONICAL_MECHANICAL_SCOPE_OUTSIDE_RECEIVING_QUALIFICATION")
            key = canonical({"material_identity": identity, "record_ref": scope["record_ref"]})
            need(key not in selected, "CANONICAL_DUPLICATE_ORIGINAL_OWNER_SELECTION")
            selected[key] = raw
        return selected

    def read_owner_acceptance(self, *, material_identity, record_ref):
        key = canonical({"material_identity": material_identity, "record_ref": record_ref})
        need(key in self._receipts, "CANONICAL_OWNER_EXACT_MATERIAL_RECORD_NOT_SELECTED")
        return self._receipts[key]

    def bind_input(self):
        if self.selection.get('receiving_context')=='normal':
            from .normal3_material_package_r1 import bind_normal3_input
            return bind_normal3_input(read_owner_acceptance=self.read_owner_acceptance,replay_current=self.replay_current,
                catalogue=self._document(self.selection['catalogue_ref']),
                read_representation_bridge=lambda ref:self._representation_bridges.get(canonical(ref)))
        need(self.selection.get("receiving_context") == "history_recovery",
             "CANONICAL_EXPLICIT_RECEIVING_CONTEXT_REQUIRED")
        from .canonical_owner_provider_r1 import bind_owner_standalone_input
        from .standalone_material_codec_r7 import validate_static
        from .material_static_reader_r1 import read_field
        return bind_owner_standalone_input(validate_static=validate_static, read_field=read_field,
            read_owner_acceptance=self.read_owner_acceptance, replay_current=self.replay_current)


def bind_original_source_input(authority, *, service=None, resources=None):
    from contextlib import ExitStack
    with ExitStack() as owned:
        current=OriginalCanonicalSourceAuthority(authority,service=service,resources=owned)
        result=current.bind_input()
        if resources is not None:resources.callback(owned.pop_all().close)
        return result


class OriginalInstallerCanonicalSourceAuthority(OriginalCanonicalSourceAuthority):
    """The same fact verifier under the existing pre-Owner installer lifetime."""
    def __init__(self, *, engine, selection, read_selected, replay_selected):
        engine._stable_require_original_lock()
        need(engine._STABLE["documents"]["write_profile"].get("canonical_source_authority") == selection,
             "CANONICAL_SOURCE_NOT_SELECTED_BY_ORIGINAL_INSTALLER")
        self.engine, self.selection = engine, deepcopy(selection)
        self._read_selected, self._replay_selected = read_selected, replay_selected
        self._receipts = None
        self._documents = {}
        self._representation_bridges = {}
        self.replay_current()

    def _read(self, ref):
        raw = self._read_selected(ref)
        need(type(raw) is bytes and len(raw) == ref["bytes"] and sha(raw) == ref["sha256"],
             "CANONICAL_ORIGINAL_INSTALLER_HELD_SOURCE_CHANGED")
        return raw

    def replay_current(self):
        self.engine._stable_require_original_lock()
        need(self.engine._STABLE["documents"]["write_profile"].get("canonical_source_authority") == self.selection,
             "CANONICAL_ORIGINAL_INSTALLER_SELECTION_CHANGED")
        self._replay_selected()
        if self._receipts is None:
            self._receipts = self._validate_selected_facts()
