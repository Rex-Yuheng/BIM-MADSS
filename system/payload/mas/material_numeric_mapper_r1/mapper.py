"""Pure Source30 numeric field mapping candidate, never an admission port.

The caller supplies already retained exact bytes. No paths are opened here.
Original v3 selector/wire validation is retained unchanged. This module reads
native factors; it neither evaluates kernels nor creates project quantities.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict
from decimal import Decimal, InvalidOperation
import re
import xml.etree.ElementTree as ET

from .retained_pipeline_types_r1.contracts import document, encoded, pointer, FileRef, PipelineRefusal
from .retained_pipeline_types_r1.contracts_v3 import ProvenancePin, Selector, ValueOrigin


NS = {"p": "http://lca.jrc.it/ILCD/Process", "c": "http://lca.jrc.it/ILCD/Common",
      "e": "http://www.iai.kit.edu/EPD/2013"}
ROLES = ("Source30", "four_field_subject", "use_wire", "physical_subject",
         "independent_unsigned_context", "official_XML", "official_extraction",
         "official_native_reference_caption")
MANIFEST_SCHEMA = "col-existing-single-material-real-source-input-selection-for-numeric-reader-preparation/1.0"


class MappingRefusal(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def need(condition, code):
    if not condition:
        raise MappingRefusal(code)


def _pin(row):
    return row.get("file_pin", row)


def _logical_ref(ref):
    # An opaque original locator is not turned into filesystem permission.
    return FileRef(ref["path"].replace("\\", "/").rsplit("/", 1)[-1], ref["bytes"], ref["sha256"])


def _literal(value):
    need(type(value) is str and bool(value), "SOURCE_FACTOR_LITERAL_REQUIRED")
    try:
        finite = Decimal(value).is_finite()
    except InvalidOperation:
        finite = False
    need(finite, "SOURCE_FACTOR_MUST_BE_FINITE")
    return value  # No normalization, rounding, conversion or multiplication.


class NumericMapperCandidate:
    """Immutable technical selection; no accepted/current/permission flag."""

    @classmethod
    def from_preparation_manifest(cls, raw, *, expected_manifest, fixture_contract=False):
        need(type(fixture_contract) is bool, "EXPLICIT_FIXTURE_STATE_REQUIRED")
        need(expected_manifest is not None or fixture_contract, "EXACT_PREPARATION_MANIFEST_PIN_REQUIRED")
        try:
            if expected_manifest is not None:
                ProvenancePin(**expected_manifest).verify(raw)
            manifest = document(raw)
        except PipelineRefusal as exc:
            raise MappingRefusal(exc.code) from None
        need(manifest.get("schema_version") == MANIFEST_SCHEMA, "EXACT_NUMERIC_PREPARATION_SCHEMA_REQUIRED")
        obj = cls()
        obj._manifest_raw = encoded(manifest)
        obj.manifest_ref = deepcopy(expected_manifest)
        obj.fixture_contract = fixture_contract
        return obj

    @property
    def manifest(self):
        return document(self._manifest_raw)

    def map_source(self, artifacts):
        try:
            return self._map(artifacts)
        except PipelineRefusal as exc:
            raise MappingRefusal(exc.code) from None
        except (KeyError, TypeError, AttributeError, IndexError, ET.ParseError):
            raise MappingRefusal("NUMERIC_SOURCE_SHAPE_UNAVAILABLE") from None

    def _map(self, artifacts):
        m = self.manifest
        need(type(artifacts) is dict and set(artifacts) == set(ROLES), "EXACT_CLOSED_ARTIFACT_ROLES_REQUIRED")
        docs = {}
        for role in ROLES:
            raw = artifacts[role]
            need(type(raw) is bytes, "EXACT_RETAINED_BYTES_REQUIRED")
            ProvenancePin(**_pin(m["actual_input_refs"][role])).verify(raw)
            if role != "official_XML":
                docs[role] = document(raw)
        src, subject, uses, context = (docs[x] for x in
            ("Source30", "four_field_subject", "use_wire", "independent_unsigned_context"))
        shape = m["actual_Source4_shape"]
        body_pointer = shape["body_pointer"]
        need(body_pointer == "/environment/source_record_4/value", "EXACT_SOURCE4_BODY_POINTER_REQUIRED")
        body = pointer(src, body_pointer)
        need(body["mode_id"] == uses["mode_id"] == context["mode_id"] == "material_mode", "CROSS_MODE_NUMERIC_SOURCE_REFUSED")
        identity = m["identity_and_inventory"]["object_identity"]
        need(all(x == identity for x in (src["library_object_identity"], subject["object_identity"],
             uses["object_identity"], context["object_identity"], body["object_triple"])), "EXACT_SOURCE_IDENTITY_JOIN_REQUIRED")
        need(src["database_version"] == uses["database_version"] == context["database_version"]
             and src["source_option_version"] == identity["option_version"], "EXACT_SOURCE_DATABASE_VERSION_REQUIRED")
        refs = {k: _logical_ref(_pin(m["actual_input_refs"][k])) for k in ROLES}
        need(subject["source_payload"] == asdict(refs["Source30"]), "EXACT_SUBJECT_SOURCE_PIN_REQUIRED")
        need(subject["physical_specification"]["physical_subject"] == asdict(refs["physical_subject"]), "EXACT_SUBJECT_PHYSICAL_PIN_REQUIRED")
        frozen = context["frozen_source"]
        for key, role in (("source_payload_ref", "Source30"), ("four_field_subject_ref", "four_field_subject"),
                          ("physical_subject_ref", "physical_subject"), ("use_relations_ref", "use_wire")):
            need(frozen[key] == asdict(refs[role]), "EXACT_INDEPENDENT_EXPECTATIONS_JOIN_REQUIRED")
        profile = m["identity_and_inventory"]["source_profile_id"]
        relations = uses["relations"]
        need(len(relations) == 1 and relations[0]["source_profile_id"] == profile,
             "EXACT_SINGLE_PROFILE_USE_REQUIRED")
        relation = relations[0]
        need(uses["canonical_home_slot_id"] == relation["target_slot_id"] == subject["canonical_slot_id"]
             == src["canonical_slot_id"] == m["identity_and_inventory"]["canonical_home"], "EXACT_USE_SLOT_REQUIRED")
        need(bool(context["selections"]) and all(s["request"]["source_profile_id"] == profile and
                 s["request"]["use_selector"] == relation["use_selector"] and
                 s["relation_pointer"] == "/relations/0" for s in context["selections"]), "EXACT_CONTEXT_USE_REQUIRED")
        physical_profiles = docs["physical_subject"]["physical_subject"]["profiles"]
        need(len(physical_profiles) == 1 and profile == "source-profile:sha256:" +
             physical_profiles[0]["source_origin"]["content_sha256"], "EXACT_PHYSICAL_PROFILE_REQUIRED")
        group_pointer = shape["native_factor_group_pointer"]
        need(re.fullmatch(re.escape(body_pointer) + r"/common_ENV/candidates/(0|[1-9][0-9]*)", group_pointer),
             "EXACT_NATIVE_FACTOR_GROUP_POINTER_REQUIRED")
        group = pointer(src, group_pointer)
        dataset = shape["exact_dataset_tuple"]
        need((group["dataset_uuid"], group["dataset_version"]) == (dataset["uuid"], dataset["version"]), "EXACT_OFFICIAL_DATASET_REQUIRED")
        extraction_ref = m["actual_input_refs"]["official_extraction"]
        extraction = pointer(docs["official_extraction"], extraction_ref["json_pointer"])
        caption_ref = m["actual_input_refs"]["official_native_reference_caption"]
        caption = pointer(docs["official_native_reference_caption"], caption_ref["json_pointer"])
        need(all((x["dataset_uuid"], x["dataset_version"]) == (dataset["uuid"], dataset["version"])
                 for x in (extraction, caption)), "EXACT_CAPTION_EXTRACTION_DATASET_REQUIRED")
        need(_logical_ref(extraction["file_pin"]) == refs["official_XML"], "EXACT_EXTRACTION_XML_PIN_REQUIRED")
        flow = shape["declared_reference"]
        for key, field in (("amount_literal", "reference_amount_literal"), ("flow_uuid", "reference_flow_uuid"),
                           ("flow_version", "reference_flow_version")):
            need(group[field] == extraction[field] == flow[key], "EXACT_NATIVE_REFERENCE_FLOW_REQUIRED")
        need(flow["unit"] == shape["native_reference_route_state"]["native_ENV_reference_unit"] ==
             body["native_reference_flow_quantity_proposal"]["native_ENV_reference_unit"], "EXACT_NATIVE_REFERENCE_UNIT_REQUIRED")
        _literal(flow["amount_literal"])
        need(Decimal(flow["amount_literal"]) > 0, "POSITIVE_DECLARED_REFERENCE_REQUIRED")
        need(flow["unit"] in ("m3", "kg", "m2", "qm"), "UNSUPPORTED_NATIVE_UNIT")
        climates = group["climate_results"]
        need(len(climates) == 1, "EXACT_SINGLE_CLIMATE_METHOD_REQUIRED")
        climate, method = climates[0], shape["climate_method"]
        need(all(climate[k] == method[k] for k in ("method_uuid", "method_version", "method_xpath")), "EXACT_LCIA_METHOD_VERSION_REQUIRED")
        matches = [x for x in extraction["climate_results"] if
                   (x["method_uuid"], x["method_version"], x["method_xpath"]) ==
                   (method["method_uuid"], method["method_version"], method["method_xpath"])]
        need(len(matches) == 1 and matches[0]["values"] == climate["values"], "EXACT_ORIGINAL_EXTRACTION_LITERALS_REQUIRED")
        root = ET.fromstring(artifacts["official_XML"])
        original_method = root.find(method["method_xpath"], NS)
        need(original_method is not None and original_method.get("refObjectId") == method["method_uuid"]
             and original_method.get("version") == method["method_version"], "EXACT_XML_METHOD_REQUIRED")
        unit = shape["output_indicator_unit_new_locator_only"]
        need(_logical_ref(unit["source_ref"]) == refs["official_XML"], "EXACT_UNIT_XML_PIN_REQUIRED")
        result_pointer = method["method_xpath"].rsplit("/", 1)[0]
        need(unit["xpath"] == result_pointer + "/c:other/e:referenceToUnitGroupDataSet",
             "EXACT_SELECTED_LCIA_UNIT_POINTER_REQUIRED")
        unit_node = root.find(unit["xpath"], NS)
        need(unit_node is not None and unit_node.attrib == unit["reference_attributes_original"], "EXACT_XML_UNIT_GROUP_REQUIRED")
        labels = [{"language": x.get("{http://www.w3.org/XML/1998/namespace}lang"), "text": x.text}
                  for x in unit_node.findall("c:shortDescription", NS)]
        need(labels == unit["labels_original"] and bool(labels) and all(x["text"] for x in labels), "EXACT_OUTPUT_UNIT_LABEL_REQUIRED")
        factors = []
        need(len(shape["source_values"]) == len(climate["values"]), "EXACT_FACTOR_LOCATOR_SET_REQUIRED")
        for i, value in enumerate(climate["values"]):
            selected = shape["source_values"][i]
            loc = group_pointer + "/climate_results/0/values/" + str(i) + "/value_literal"
            need(selected["Source30_literal_pointer"] == loc and
                 _logical_ref(selected["Source30_file_ref"]) == refs["Source30"], "EXACT_FACTOR_LITERAL_SELECTOR_REQUIRED")
            need((value["module"], value["scenario"], value["xpath"], value["value_literal"]) ==
                 (selected["module"], selected["scenario_literal"], selected["official_XML_xpath"], selected["original_value_literal"]),
                 "EXACT_NATIVE_MODULE_SCENARIO_LITERAL_REQUIRED")
            need(value["xpath"] == result_pointer + "/c:other/e:amount[" + str(i + 1) + "]",
                 "EXACT_SELECTED_LCIA_AMOUNT_POINTER_REQUIRED")
            node = root.find(value["xpath"], NS)
            need(node is not None and node.text == value["value_literal"] and
                 node.get("{" + NS["e"] + "}module") == value["module"] and
                 node.get("{" + NS["e"] + "}scenario", "") == value["scenario"], "EXACT_XML_FACTOR_ORIGIN_REQUIRED")
            factors.append({"module": value["module"], "scenario": value["scenario"],
                "value_lexeme": _literal(Selector(refs["Source30"], loc).select(artifacts["Source30"])),
                "selector": asdict(Selector(refs["Source30"], loc)),
                "official_XML_ref": asdict(refs["official_XML"]), "official_XML_xpath": value["xpath"],
                "method_uuid": method["method_uuid"], "method_version": method["method_version"],
                "output_unit_labels_original": deepcopy(labels)})
        need(len({(x["module"], x["scenario"]) for x in factors}) == len(factors), "DUPLICATE_NATIVE_MODULE_SCENARIO")
        return {"schema_version": "mas-technical-numeric-source-map/1.0", "status": "TECHNICAL_SOURCE_FIELDS_MAPPED_NOT_ADMITTED",
            "identity": deepcopy(identity), "mode_id": "material_mode", "database_version": src["database_version"],
            "profile_id": profile, "use_selector": relation["use_selector"], "target_slot_id": relation["target_slot_id"],
            "source_selector": asdict(Selector(refs["Source30"], body_pointer)),
            "manifest_ref": deepcopy(self.manifest_ref), "fixture_contract": self.fixture_contract,
            "declared_reference_flow": {"value_lexeme": flow["amount_literal"], "unit": flow["unit"],
                "flow_uuid": flow["flow_uuid"], "flow_version": flow["flow_version"]},
            "LCIA_method": deepcopy(method), "output_unit": deepcopy(unit),
            "module_factors": [x for x in factors if x["module"] != "D"],
            "module_D_separate": [x for x in factors if x["module"] == "D"],
            "source_missing_state": "not_declared_unless_an_original_typed_reason_says_otherwise",
            "default_assessment_subset_selected": False,
            "original_source_flags": {k: src[k] for k in ("scientifically_accepted", "runtime_eligible", "published", "current_human_review_created")},
            "original_scope_limit": deepcopy(m["physical_and_generic_limit"]),
            "scientific_ready": False, "runtime_admission_created": False, "signature_created": False,
            "project_quantity": None, "project_ENV": None, "project_C0": None,
            "kernel_calls": 0, "Source4_numerical_activation_ref": None}


def source_factor(mapped, *, module, scenario=""):
    """Return one original literal or a typed absence, never an inferred zero."""
    factors = mapped["module_D_separate"] if module == "D" else mapped["module_factors"]
    matches = [x for x in factors if (x["module"], x["scenario"]) == (module, scenario)]
    need(len(matches) <= 1, "EXACT_ONE_NATIVE_MODULE_SCENARIO_REQUIRED")
    return {"state": "source_declared", "factor": deepcopy(matches[0]), "D_separate": module == "D"} if matches else {
        "state": "not_declared", "factor": None, "D_separate": module == "D"}


def validate_technical_domain_use(mapper, artifacts, *, origin, domain, field_id, mode_id,
                                  identity, profile_id, use_selector, value):
    """Mechanical callback shape for an eventual genuine validator wrapper.

    This does not implement its interface_ref/current-role/permission methods.
    The original Owner must verify/adopt the ValueOrigin and scientific scope
    before using this callback. A valid selector alone grants nothing.
    """
    need(type(mapper) is NumericMapperCandidate, "EXPLICIT_NUMERIC_MAPPER_CANDIDATE_REQUIRED")
    mapped = mapper.map_source(artifacts)
    need((domain, field_id, mode_id) == ("ENV", "source_evidence.environment", "material_mode"),
         "EXACT_ENV_TECHNICAL_DOMAIN_REQUIRED")
    need(identity == mapped["identity"] and profile_id == mapped["profile_id"]
         and use_selector == mapped["use_selector"], "EXACT_DOMAIN_IDENTITY_PROFILE_USE_REQUIRED")
    try:
        original = ValueOrigin.from_source(origin)
        need(asdict(original.selector) == mapped["source_selector"], "EXACT_VALUE_ORIGIN_SELECTOR_REQUIRED")
        need(original.selector.select(artifacts["Source30"]) == value, "EXACT_ORIGINAL_DOMAIN_VALUE_REQUIRED")
    except PipelineRefusal as exc:
        raise MappingRefusal(exc.code) from None
    return {"status": "TECHNICAL_DOMAIN_USE_MATCHED_NOT_OWNER_ADOPTED", "mapped": mapped,
            "value_origin": original.as_source(), "origin_permission_verified": False,
            "scientific_ready": False, "runtime_admission_created": False, "new_signature_created": False}


def native_quantity_route_status(mapped, *, area_unit_mapping=None):
    """Classify an explicit source flow; no project value or conversion runs."""
    need(mapped.get("schema_version") == "mas-technical-numeric-source-map/1.0"
         and mapped.get("mode_id") == "material_mode", "EXACT_TECHNICAL_MAPPING_REQUIRED")
    flow = mapped["declared_reference_flow"]
    unit = flow["unit"]
    need(unit in ("m3", "kg", "m2", "qm"), "UNSUPPORTED_NATIVE_UNIT")
    result = {"status": "TECHNICAL_ROUTE_SHAPE_ONLY", "quantity_route": "declared_reference_flow",
              "source_unit_original": unit, "canonical_unit_candidate": unit,
              "project_quantity": None, "scientific_ready": False, "accepted_quantity_method_ref": None}
    if unit == "qm":
        if area_unit_mapping is None:
            return {**result, "status": "typed_unavailable", "code": "NATIVE_AREA_EXPLICIT_UNIT_MAPPING_UNBOUND"}
        need(type(area_unit_mapping) is dict and set(area_unit_mapping) == {
            "source_unit", "canonical_unit", "scale_lexeme", "flow_uuid", "flow_version", "evidence_ref"}
            and (area_unit_mapping["source_unit"], area_unit_mapping["canonical_unit"], area_unit_mapping["scale_lexeme"])
            == ("qm", "m2", "1") and all(area_unit_mapping[k] == flow[k] for k in ("flow_uuid", "flow_version")),
            "EXACT_AREA_ALIAS_MAPPING_REQUIRED")
        try:
            ProvenancePin(**area_unit_mapping["evidence_ref"])
        except (PipelineRefusal, TypeError):
            raise MappingRefusal("EXACT_AREA_ALIAS_EVIDENCE_PIN_REQUIRED") from None
        result.update(canonical_unit_candidate="m2", alias_selection=deepcopy(area_unit_mapping),
                      alias_permission_verified=False)
    else:
        need(area_unit_mapping is None, "UNRELATED_AREA_MAPPING_REFUSED")
    return result


def composition_method_status(components):
    """No compatibility is inferred from GWP labels, units or shared UUIDs."""
    need(type(components) is list and bool(components), "EXPLICIT_COMPONENT_METHOD_SET_REQUIRED")
    pairs = []
    for part in components:
        need(part.get("schema_version") == "mas-technical-numeric-source-map/1.0"
             and part.get("mode_id") == "material_mode", "EXACT_TECHNICAL_MAPPING_REQUIRED")
        method = part["LCIA_method"]
        need(all(type(method.get(k)) is str and method[k] for k in ("method_uuid", "method_version")),
             "EXACT_METHOD_UUID_AND_VERSION_REQUIRED")
        pairs.append((method["method_uuid"], method["method_version"]))
    return {"status": "exact_method_tuple_observed" if len(set(pairs)) == 1 else "typed_unavailable",
            "code": None if len(set(pairs)) == 1 else "COMMON_LCIA_METHOD_OR_BRIDGE_UNBOUND",
            "method_tuples": [list(x) for x in pairs], "accepted_common_method_or_bridge_ref": None,
            "aggregate_ENV": None, "scientific_ready": False}
