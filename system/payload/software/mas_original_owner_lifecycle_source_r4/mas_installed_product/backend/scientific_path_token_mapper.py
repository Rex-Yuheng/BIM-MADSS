"""Explicit three-token scientific boundary map; Source proposal, no adoption.

These exact domains are independent; static_library_only is not scientific.
Mapping changes only an explicitly named path axis. It supplies no omitted
Scope dimension, release admission or owner qualification.
"""
from types import MappingProxyType

MAPPING_SCHEMA = "mas-material-path-a-token-mapping/0.2-source-proposed"
TOKENS = MappingProxyType({
    "COL": "path_a", "MAS_wire": "Path_A", "review_semantic": "path_a_quick_feedback",
})


class ScientificPathMappingRefusal(ValueError):
    def __init__(self, code, subject):
        self.code, self.subject = code, subject
        super().__init__(code + ":" + subject)


def map_scientific_path_token_source_proposed(token, *, source_domain, target_domain):
    if type(source_domain) is not str or source_domain not in TOKENS:
        raise ScientificPathMappingRefusal("EXPLICIT_SOURCE_PATH_DOMAIN_REQUIRED", str(source_domain))
    if type(target_domain) is not str or target_domain not in TOKENS:
        raise ScientificPathMappingRefusal("EXPLICIT_TARGET_PATH_DOMAIN_REQUIRED", str(target_domain))
    if type(token) is not str or token != TOKENS[source_domain]:
        raise ScientificPathMappingRefusal("EXACT_SCIENTIFIC_PATH_TOKEN_REQUIRED", source_domain)
    return TOKENS[target_domain]


def map_scientific_scope_source_proposed(scope, *, source_domain, target_domain):
    if type(scope) is not dict or "path_id" not in scope:
        raise ScientificPathMappingRefusal("EXPLICIT_ORIGINAL_PATH_AXIS_REQUIRED", "scope.path_id")
    if not all(type(key) is str for key in scope):
        raise ScientificPathMappingRefusal("ORIGINAL_SCOPE_KEYS_REQUIRED", "scope")
    result = dict(scope)
    result["path_id"] = map_scientific_path_token_source_proposed(
        scope["path_id"], source_domain=source_domain, target_domain=target_domain)
    return result


def inspect_path_mapping_source_proposal():
    return {
        "schema_version": MAPPING_SCHEMA, "status": "SOURCE_PROPOSED_NOT_ADOPTED",
        "tokens": dict(TOKENS), "static_library_only_cast_allowed": False,
        "fills_missing_scope_axes": False, "scientific_use_allowed": False,
        "owner_qualification_created": False, "current_activation": False,
    }
