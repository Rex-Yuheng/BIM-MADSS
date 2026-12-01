"""Select pure functions through the genuine retained original Owner loader.

Selection borrows an open Owner/loader and explicit Root input bindings. There
is no direct ENV file import, source-copy loader or fallback callback. These
mechanism ports do not admit inputs, issue results or make a formula scientific.
"""
import copy

from .admission import MaterialPipelineAdmission, need
from .journal import require_hash


def bind_qualified_owner_core(*, existing_original_entry, original_normal_loader,
                              authority, capability, input_sha256):
    need(type(authority) is MaterialPipelineAdmission,
         "MATERIAL_PIPELINE_EXACT_OWNER_ADMISSION_REQUIRED")
    authority.authorize(existing_original_entry, "read_lifecycle_diagnostic", capability)
    require_hash(input_sha256)
    rows = [row for row in authority.policy.get("accepted_lifecycle_inputs", [])
        if row.get("input_sha256") == input_sha256 and
           row.get("owner_scope") == existing_original_entry.project["scope"]]
    need(len(rows) == 1, "MATERIAL_PIPELINE_EXACT_LIFECYCLE_INPUT_UNBOUND")
    binding = rows[0].get("owner_core_binding")
    need(type(binding) is dict, "MATERIAL_PIPELINE_EXACT_ORIGINAL_CORE_SELECTION_UNBOUND")

    def retained(ref):
        need(type(ref) is dict and set(ref) == {"relative_path", "bytes", "sha256"},
             "MATERIAL_PIPELINE_EXACT_ORIGINAL_CORE_SOURCE_REF_REQUIRED")
        raw = authority.sources.raw.get(ref["relative_path"])
        import hashlib
        need(raw is not None and len(raw) == ref["bytes"] and
             hashlib.sha256(raw).hexdigest() == ref["sha256"],
             "MATERIAL_PIPELINE_ORIGINAL_CORE_NOT_RETAINED_IN_QUALIFIED_SOURCE")
        return copy.deepcopy(ref)

    env_ref = retained(binding["env_kernel_ref"])
    eco_ref = retained(binding["eco_kernel_ref"])
    need(eco_ref["bytes"] == 20373 and eco_ref["sha256"] ==
         "e59b6841ae782ff940362e2746e66bf35d5edd7721ec4f14961ab529e89f8cdc",
         "MATERIAL_PIPELINE_EXACT_R186_ORIGINAL_ECO_KERNEL_REQUIRED")
    adapter_ref = retained(binding["lifecycle_adapter_ref"])
    selections = tuple(copy.deepcopy(binding["selection_refs"]))
    from lifecycle_rules_r1.borrowed import BorrowedFunction, OwnerCore
    from lifecycle_rules_r1.original_kernel import bind_original_env_kernel, KERNEL_MODULE
    # This existing validator checks the exact LocalInstalledManifestImport and
    # the class of the same original Entry. It constructs neither resource.
    from env_candidate_execution_seam.owner_source_successor_r2.adapter.api import _borrow_original_entry
    loader = _borrow_original_entry(existing_original_entry, original_normal_loader)
    ports = {}
    for key, symbol in (("env.reconcile_quantity", "reconcile_quantity"),
                        ("env.indicator_impact", "calculate_indicator_impact"),
                        ("env.native_volume_impact", "calculate_native_volume_intensity_impact")):
        function = loader.load_public_export(KERNEL_MODULE, symbol)
        ports[key] = BorrowedFunction(function, KERNEL_MODULE, symbol, env_ref, selections)
    # ECO already publishes these three pure calculations on its existing
    # installed module. No nonexistent backend/calculations.py alias is used.
    eco = authority.original.port._module("eco_cost_execution_r7.calculations")
    expected_path = authority.root / eco_ref["relative_path"]
    from pathlib import Path
    need(Path(eco.__file__).resolve() == expected_path.resolve(),
         "MATERIAL_PIPELINE_ACTUAL_ORIGINAL_ECO_CORE_ORIGIN_REQUIRED")
    for key, symbol in (("eco.scaffolding", "calculate_scaffolding"),
                        ("eco.demolition", "calculate_demolition"),
                        ("eco.replacement", "calculate_replacement")):
        function = vars(eco).get(symbol)
        need(callable(function), "MATERIAL_PIPELINE_ORIGINAL_ECO_PUBLIC_FUNCTION_MISSING")
        ports[key] = BorrowedFunction(function, eco.__name__, symbol, eco_ref, selections)
    core = bind_original_env_kernel(original_core=OwnerCore(ports), adapter_source_ref=adapter_ref,
                                    adapter_selection_refs=selections)
    authority.replay()
    # The owning dispatcher must replay custody/eligibility before dispatch and
    # when accepting returned work. Pure worker calls do not touch the Store.
    return core
