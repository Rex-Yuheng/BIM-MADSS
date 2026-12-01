"""Narrow successor over the executed R5 SDK/typed-storage implementation.

Selection is resolved again for each action. Per-wall association comes from
the actual compound layers and the materials' native permanent bindings. The
legacy one-wall ProjectInformation target is never reused for another wall.
"""
import copy

from .contracts import (FUNCTIONS, ORDER, SLOTS, NO_EFFECTS, alias_release_matches,
    digest, native_uid, need, observed_scope_id, target_of)


def _check_native_target(before, target, *, own_transaction_started=False):
    if own_transaction_started:
        need(before.get("wall_kind") == "Basic" and before.get("is_read_only") is False
             and before.get("is_modifiable") is True, "CLIENT_OWN_TRANSACTION_NATIVE_STATE_REQUIRED")
        actual = {"document_unique_id": native_uid(before["document"]["unique_id"]),
                  "wall_unique_id": native_uid(before["wall"]["unique_id"])}
    else:
        actual = target_of(before)
    need(actual == target, "CLIENT_SELECTED_WALL_CHANGED")


def backend_factory(original_host, legacy_contracts):
    class SelectedWallBackend(original_host.RevitBackend):
        def _matching(self, material, source):
            value = self._get(material)
            if value is None:
                return None
            need(value.get("schema_version") == legacy_contracts.STORAGE_CONTRACT
                 and value.get("schema_guid") == legacy_contracts.SCHEMA_GUID
                 and value.get("kind") == "material" and value.get("engineering_metadata_only") is True
                 and value.get("scientific_admission_created") is False, "CLIENT_NATIVE_MATERIAL_BINDING_PROTOCOL_CONFLICT")
            need(value.get("canonical_slot_id") == source["canonical_slot_id"] and
                 value.get("library_identity") == source["library_identity"] and
                 alias_release_matches(value.get("release_binding"), source["release_binding"]),
                 "CLIENT_NATIVE_PERMANENT_TUPLE_OR_ORIGINAL_SOURCE_MISMATCH")
            return value

        def current_selection(self, catalog):
            before = self.inspect()
            target_of(before)
            layers = before["compound_structure"]["layers"]
            need(len(layers) == 4, "CLIENT_ACTUAL_FOUR_COMPOUND_LAYERS_REQUIRED")
            selected, native = {}, []
            for index, role in enumerate(ORDER):
                material = self.doc.GetElement(layers[index]["material"]["unique_id"])
                need(material is not None and isinstance(material, self.DB.Material), "CLIENT_NATIVE_LAYER_MATERIAL_REQUIRED")
                binding = self._get(material)
                candidates = [row for row in catalog["rows"] if row["role"] == role and binding is not None
                    and binding.get("library_identity") == row["library_identity"]
                    and binding.get("canonical_slot_id") == row["canonical_slot_id"]
                    and alias_release_matches(binding.get("release_binding"), row["release_binding"])]
                need(len(candidates) <= 1, "CLIENT_AMBIGUOUS_NATIVE_COMMON_MEMBER")
                if candidates:
                    self._matching(material, candidates[0])
                    selected[role] = candidates[0]["member_record_id"]
                native.append({"role": role, "material": self.identity(material),
                    "binding_status": "matched_retained_common_source" if candidates else
                        ("unbound_explicit_mapping_required" if binding is None else "stored_binding_outside_selected_package"),
                    "native_library_identity": copy.deepcopy(binding.get("library_identity")) if binding else None,
                    "source_paths_dereferenced": False})
            return {"before": before, "selections": selected, "materials": native}

        def _plan_materials(self, plan):
            return {row["role"]: row for row in plan["content"]["materials"]}

        def check_plan(self, plan, *, require_bound):
            before = self.inspect()
            _check_native_target(before, plan["target"], own_transaction_started=
                getattr(self, "_client_owned_transaction_started", False))
            layers = before["compound_structure"]["layers"]
            need(len(layers) == 4, "CLIENT_ACTUAL_FOUR_COMPOUND_LAYERS_REQUIRED")
            if plan["client_operation"] == "import_material_selection" and not require_bound:
                return before
            sources = self._plan_materials(plan)
            seen = set()
            for index, role in enumerate(ORDER):
                layer = layers[index]
                need(layer["semantic_function"] == FUNCTIONS[role]
                     and layer["native_function_name"] == original_host.PROJECT_TO_NATIVE_FUNCTION[FUNCTIONS[role]],
                     "CLIENT_CURRENT_NATIVE_LAYER_FUNCTION_MISMATCH")
                material = self.doc.GetElement(layer["material"]["unique_id"])
                need(material is not None and isinstance(material, self.DB.Material)
                     and str(material.UniqueId) not in seen, "CLIENT_DISTINCT_CURRENT_NATIVE_MATERIAL_PER_SLOT_REQUIRED")
                seen.add(str(material.UniqueId))
                stored = self._matching(material, sources[role])
                need(stored is not None or not require_bound, "CLIENT_UNBOUND_MATERIAL_EXPLICIT_PREVIEW_APPLY_REQUIRED")
            return before

        def _write_material(self, material, source, plan):
            raise ValueError("NATIVE_MATERIAL_WRITES_RETIRED_USE_REVIT_TRANSFER")

        def apply_reference_plan(self, plan):
            raise ValueError("NATIVE_MATERIAL_WRITES_RETIRED_USE_REVIT_TRANSFER")

        def verify_binding(self, plan):
            before = self.check_plan(plan, require_bound=True)
            layers, sources = before["compound_structure"]["layers"], self._plan_materials(plan)
            slots = []
            for index, role in enumerate(ORDER):
                layer = layers[index]
                material = self.doc.GetElement(layer["material"]["unique_id"])
                stored = self._matching(material, sources[role])
                slots.append({"role": role, "canonical_slot_id": SLOTS[role],
                    "native_layer_index": index, "native_layer_id": layer["native_layer_id"],
                    "material": self.identity(material),
                    "library_identity": copy.deepcopy(sources[role]["library_identity"]),
                    "release_binding": copy.deepcopy(sources[role]["release_binding"]),
                    "native_stored_release_binding": copy.deepcopy(stored["release_binding"]),
                    "native_source_alias_replay": "original_release_identity_and_three_original_bytes_hash_pins_equal_normal_common_view",
                    "current_slot_instance_id": legacy_contracts.slot_instance_id(
                        plan["target"]["document_unique_id"], str(self.wall.UniqueId), layer["native_layer_id"], role)})
            old = self.bound_wall()
            return {"kind": "current_native_wall_material_association", "target": copy.deepcopy(plan["target"]),
                "observed_component_scope_id": observed_scope_id(plan["target"]["document_unique_id"], str(self.wall.UniqueId)),
                "wall_type_unique_id": str(self.wall.WallType.UniqueId), "slots": slots,
                "legacy_wall_payload": {"status": "not_used_as_current_wall_or_scientific_qualification",
                    "stored_target": copy.deepcopy(old.get("target")) if type(old) is dict else None,
                    "current_target_matches": old.get("target") == plan["target"] if type(old) is dict else None},
                "legacy_document_target_reused": False}

        # Original capture_observation calls this verify_binding, then reads
        # actual quantities, layer widths, full mesh, phases and native states.
        # It never substitutes a material name, old wall quantity or old mesh.

    return SelectedWallBackend
