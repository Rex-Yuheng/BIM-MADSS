"""New canonical-family adapter over the original held Source/native lifetime.

This is an unqualified Source candidate. The explicit inputs schema selects only
original acceptance refs. An independently selected authority replay must check
the actual issuer/NR/qualification/effect scope; package assertions never fill it.
The old Common/installed_cost route and its fixed selection remain unchanged.
"""
from copy import deepcopy
import threading

from .batch_contract import canonical, document, need
from .canonical_owner_provider_r1 import bind_owner_standalone_input
from .original_custody import _ref, _pin

INPUTS = "mas-canonical-owner-provider-inputs/1.0"
EVIDENCE = {"software_qualification_ref", "current_owner_policy_ref", "profile_ref",
            "native_binding_ref", "owner_scope"}


class RetainedCanonicalOwnerResources:
    def __init__(self, *, lifetime, source_read, source_replay, inputs, evidence, replay_authority):
        from .bootstrap import EarlyPoolLifetime
        from .owner_lifetime import OriginalNativePoolCustody
        need(type(lifetime) is EarlyPoolLifetime
             and type(lifetime.custody) is OriginalNativePoolCustody,
             "CANONICAL_OWNER_GENUINE_EARLY_NATIVE_LIFETIME_REQUIRED")
        need(source_read == lifetime.read and source_replay == lifetime.source_replay,
             "CANONICAL_OWNER_ORIGINAL_SOURCE_PORTS_REQUIRED")
        need(callable(replay_authority), "CANONICAL_OWNER_AUTHORITY_REPLAY_REQUIRED")
        need(type(inputs) is dict and set(inputs) == {"schema_version", "material_acceptances"}
             and inputs["schema_version"] == INPUTS and type(inputs["material_acceptances"]) is list
             and inputs["material_acceptances"], "CANONICAL_OWNER_EXPLICIT_INPUTS_REQUIRED")
        need(type(evidence) is dict and set(evidence) == EVIDENCE,
             "CANONICAL_OWNER_CURRENT_EVIDENCE_REQUIRED")
        self.lifetime, self._read, self._source_replay = lifetime, source_read, source_replay
        self.inputs, self.evidence = deepcopy(inputs), deepcopy(evidence)
        self._authority, self._thread = replay_authority, threading.get_ident()
        self._selection = {}
        self.replay_current()
        retained = {name: _pin(source_read(_ref(evidence[name])), evidence[name]) for name in
                    ("software_qualification_ref", "current_owner_policy_ref", "profile_ref", "native_binding_ref")}
        profile = document(retained["profile_ref"])
        selected_profile = profile.get("shared_evidence_pool")
        need(type(selected_profile) is dict and selected_profile.get("pool_id") == lifetime.config["pool_id"]
             and selected_profile.get("config_ref") == lifetime.binding["config_ref"],
             "CANONICAL_OWNER_PROFILE_CONFIG_POOL_CHANGED")
        native = document(retained["native_binding_ref"])
        need(native.get("native", native.get("shared_evidence_pool", {}).get("native")) == lifetime.binding["native"],
             "CANONICAL_OWNER_NATIVE_BINDING_CHANGED")
        policy = document(retained["current_owner_policy_ref"])
        need(policy == lifetime.authority.policy and policy.get("shared_evidence_pool") == lifetime.binding,
             "CANONICAL_OWNER_CURRENT_POLICY_CHANGED")
        need(type(evidence["owner_scope"]) is dict and evidence["owner_scope"].get("mode_id") == "material_mode",
             "CANONICAL_OWNER_CURRENT_MATERIAL_SCOPE_REQUIRED")
        for row in self.inputs["material_acceptances"]:
            need(type(row) is dict and set(row) == {"material_identity", "record_ref", "owner_acceptance_ref"},
                 "CANONICAL_OWNER_EXACT_ACCEPTANCE_SELECTION_REQUIRED")
            key = canonical({"material_identity": row["material_identity"], "record_ref": row["record_ref"]})
            need(key not in self._selection, "CANONICAL_OWNER_DUPLICATE_ACCEPTANCE_SELECTION")
            self._selection[key] = deepcopy(_ref(row["owner_acceptance_ref"]))
        self.replay_current()

    def replay_current(self):
        need(threading.get_ident() == self._thread, "CANONICAL_OWNER_ORIGINAL_THREAD_REQUIRED")
        need(self._source_replay() is not False, "CANONICAL_OWNER_SOURCE_REPLAY_REFUSED")
        need(self.lifetime.replay("read_shared_evidence", "material_mode") is not False,
             "CANONICAL_OWNER_NATIVE_REPLAY_REFUSED")
        need(self._authority(inputs=deepcopy(self.inputs), evidence=deepcopy(self.evidence)) is not False,
             "CANONICAL_OWNER_AUTHORITY_REPLAY_REFUSED")

    def read_owner_acceptance(self, *, material_identity, record_ref):
        key = canonical({"material_identity": material_identity, "record_ref": record_ref})
        need(key in self._selection, "CANONICAL_OWNER_ACCEPTANCE_NOT_SELECTED")
        reference = self._selection[key]
        return _pin(self._read(reference), reference)


def bind_retained_owner_standalone_input(*, lifetime, source_read, source_replay, inputs, evidence,
                                        replay_authority, validate_static, read_field):
    resources = RetainedCanonicalOwnerResources(lifetime=lifetime, source_read=source_read,
        source_replay=source_replay, inputs=inputs, evidence=evidence, replay_authority=replay_authority)
    return bind_owner_standalone_input(validate_static=validate_static, read_field=read_field,
        read_owner_acceptance=resources.read_owner_acceptance, replay_current=resources.replay_current)
