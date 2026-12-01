"""Exact business-file I/O over the same qualified original ECO authority.

This view selects no owner, release, Source, Store or scientific permission.
The unchanged cost-facts consumer still performs every owning verification.
Only finite refs from its Root-bound wrapper and release binding use native
business custody; all Source and authority methods remain on the original.
"""
from __future__ import annotations

from types import FunctionType, SimpleNamespace

from eco_service_intake_candidate.contracts import need, strict
from eco_service_intake_candidate.file_custody import HeldFiles, no_reparse, relative
from eco_service_owner_r7 import cost_facts as original
from eco_service_owner_r7.authority import _pin


class _ExactBusinessReadPort:
    def __init__(self, authority, *, workspace, namespace, receipt):
        self._authority = authority
        self._refs, self._native_names = {}, set()
        self._workspace, self._namespace, self._receipt = workspace, namespace, receipt

    def __getattr__(self, name):
        return getattr(self._authority, name)

    def _add(self, name, value):
        name = str(relative(name)).replace("\\", "/")
        need(type(value) is dict and type(value.get("bytes")) is int and value["bytes"] > 0 and
             type(value.get("sha256")) is str and len(value["sha256"]) == 64 and
             all(char in "0123456789abcdef" for char in value["sha256"]),
             "INSTALLED_FACTS_EXACT_BUSINESS_BYTE_PIN_REQUIRED")
        ref = {key: value[key] for key in ("bytes", "sha256")}
        need(name not in self._refs or self._refs[name] == ref, "INSTALLED_FACTS_BUSINESS_READ_REF_CONFLICT")
        self._refs[name] = ref

    def read(self, name, expected=None):
        name = str(relative(name)).replace("\\", "/")
        ref = self._refs.get(name)
        if ref is None:
            need(not name.startswith(self._namespace + "/") and name != self._receipt,
                 "INSTALLED_FACTS_BUSINESS_READ_REF_NOT_BOUND")
            return self._authority.read(name, expected)
        need(type(expected) is dict and {key: expected.get(key) for key in ("bytes", "sha256")} == ref,
             "INSTALLED_FACTS_EXACT_BUSINESS_BYTE_PIN_REQUIRED")
        authority = self._authority
        if name not in self._native_names:
            path = no_reparse(self._workspace / relative(name))
            held = authority.stack.enter_context(HeldFiles(path.parent, [path.name]))
            raw = held.raw[path.name]
            need(_pin(raw) == ref and (name not in authority.raw_by_name or authority.raw_by_name[name] == raw),
                 "ROOT_BOUND_ORIGINAL_BYTES_MISMATCH", name)
            authority.held.append(held)
            authority.raw_by_name[name] = raw
            self._native_names.add(name)
        raw = authority.raw_by_name[name]
        need(_pin(raw) == ref, "ROOT_BOUND_ORIGINAL_BYTES_MISMATCH", name)
        return raw


class InstalledFactsReadPort(_ExactBusinessReadPort):
    def __init__(self, authority, source_binding):
        super().__init__(authority, workspace=original.WORKSPACE,
            namespace=original.LOCAL_NAMESPACE, receipt=original.ADMISSION)
        wrapper = original._registered_wrapper(authority)
        need(wrapper == source_binding, "INSTALLED_FACTS_PROJECT_WRAPPER_ORIGINAL_BINDING_MISMATCH")
        binding_pin = original._binding_pin(wrapper)
        binding = strict(original._accepted_root_pin(authority, binding_pin), "Root_exact_installed_facts_read_route")
        need(binding.get("local_mode_namespace") == original.LOCAL_NAMESPACE and
             binding.get("source_bundle_relative_to_workspace") == original.SOURCE_BUNDLE,
             "INSTALLED_FACTS_FIXED_MODE_NAMESPACE_MISMATCH")
        # These pins describe routing only. The real original consumer checks
        # the full schema, source/review applicability, complete bundle/member
        # set, original quantities and local admission before returning facts.
        for row in binding["files"]:
            self._add(original.LOCAL_NAMESPACE + "/" + str(relative(row["path"])), row)
        metadata = {"binding": binding, "binding_pin": binding_pin}
        self._add(original.LOCAL_NAMESPACE + "/" + original.INTAKE_FILE,
                  _pin(original._intake_bytes(metadata)))
        self._add(original.ADMISSION, _pin(original._admission_bytes(authority, metadata)))
        scope = authority.registration["project_scope"]
        project_refs = [scope["quantity_binding_ref"], *(wrapper.get(key) for key in
            ("quantity_binding_ref", "current_freeze_ref", "quantity_crossbinding_ref"))]
        for value in project_refs:
            if value is None:
                continue
            ref = original._parameter_pin(value)
            name = authority.resolve_pin(ref)
            copies = [row for rows in authority.copy_by_source.values() for row in rows
                if row["installed_relative_to_workspace"] == name and
                {key: row[key] for key in ("bytes", "sha256")} ==
                {key: ref[key] for key in ("bytes", "sha256")}]
            if copies:
                continue  # Original Root-copy qualification owns this read.
            need(name.startswith(original.ORIGINAL_PROJECT_NAMESPACE),
                 "INSTALLED_FACTS_PROJECT_PARAMETER_ORIGINAL_NAMESPACE_REQUIRED")
            self._add(name, ref)

class ServiceReadPort(_ExactBusinessReadPort):
    def __init__(self, authority, *, owner=None):
        from eco_service_owner_r7 import authority as service
        super().__init__(authority, workspace=service.WORKSPACE,
            namespace=service.LOCAL_NAMESPACE, receipt=service.ADMISSION)
        need(authority.registration["release"]["release_id"] == service.RELEASE_ID,
             "ROOT_EXACT_SERVICE_RELEASE_REQUEST_MISMATCH")
        for name, ref in authority.release_files.items():
            self._add(service.LOCAL_NAMESPACE + "/" + str(relative(name)), ref)
        if owner is not None:
            need(owner.authority is authority, "ECO_SERVICE_ORIGINAL_AUTHORITY_REQUIRED")
            expected = owner._admission_bytes({"bundle_sha256": authority.registration["release"]["bundle_sha256"]})
            self._add(service.ADMISSION, _pin(expected))


def _with_local_globals(function, **replacements):
    values = dict(function.__globals__)
    values.update(replacements)
    selected = FunctionType(function.__code__, values, function.__name__, function.__defaults__, function.__closure__)
    selected.__kwdefaults__ = function.__kwdefaults__
    return selected


def profile_projection_on_owned_service(binding):
    """Keep both original resolver/projection bodies and the genuine owner.

    Only this invocation's resolver port changes physical business I/O. No
    protected function, module global, formula or process factory is replaced.
    The original engine still authenticates role, Source, reviews and admission;
    the real per-call economic owner closes its original authority afterward.
    """
    from eco_cost_execution_r7 import adapter as cost
    from eco_service_intake_candidate import intake
    from eco_service_owner_r7.adapter import _OriginalEconomicOwner
    owners = []
    def owner_with_native_reads(request):
        need(not owners, "ECO_SERVICE_ONE_ORIGINAL_RESOLVER_OWNER_REQUIRED")
        owner = intake._resolve_current_owner(request)
        try:
            need(type(owner) is _OriginalEconomicOwner, "ECO_SERVICE_GENUINE_ORIGINAL_OWNER_REQUIRED")
            owner.authority = ServiceReadPort(owner.authority, owner=owner)
            owners.append(owner)
            return owner
        except BaseException:
            owner.close()
            raise
    resolver = _with_local_globals(intake.resolve_service_profile, _resolve_current_owner=owner_with_native_reads)
    projection = _with_local_globals(cost._profile_projection,
        intake=SimpleNamespace(resolve_service_profile=resolver))
    try:
        return projection(binding)
    finally:
        for owner in reversed(owners):
            owner.close()
