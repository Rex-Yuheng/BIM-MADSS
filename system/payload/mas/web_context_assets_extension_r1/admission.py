"""Qualify Web assets/lifecycle using exact delivery-selected current policies."""
from __future__ import annotations

from contextlib import ExitStack
from pathlib import Path
import stat
from pathlib import PurePosixPath
import sys

MAS = Path(__file__).resolve().parents[1]
if str(MAS) not in sys.path:
    sys.path.insert(0, str(MAS))


if __name__ == "__main__":
    helper_directory = MAS.parent / "standalone_runtime_r1"
    if str(helper_directory) not in sys.path:
        sys.path.insert(0, str(helper_directory))
    from normal_entry_pool_bridge_r1 import normal_source_custody
    with normal_source_custody(MAS.parent):
        from web_context_assets_extension_r1.admission import _main_with_source_custody
        result = _main_with_source_custody()
    raise SystemExit(result)

from production_owner_bridge_r1.core import NO_EFFECTS, canonical, document, need, pin, workspace, RUNTIME_RELATIVE
from production_owner_bridge_r1.retained import RetainedFiles
from observation_proxy_extension_r2.admission import ObservationProxyAdmission, reference, CONTEXT_REF, ISSUER, MAS_THREAD, GIT

PACKAGE = RUNTIME_RELATIVE + "/mas/web_context_assets_extension_r1"
ACCEPTANCE = PACKAGE + "/root_binding/ACCEPTED_WEB_CONTEXT_ASSETS_BINDING_R1.json"
DELIVERY = PACKAGE + "/root_binding/ROOT_WEB_CONTEXT_ASSETS_DELIVERY_R1.json"
POLICY = PACKAGE + "/root_binding/ROOT_WEB_CONTEXT_ASSETS_POLICY_R3.json"
NONREVOCATION = PACKAGE + "/root_binding/ROOT_WEB_CONTEXT_ASSETS_NONREVOCATION_R3.json"
ENTRY = "mas/new_model_display_r5/display_server.mjs"
ARGUMENTS = ["--port", "43808", "--mas-status-port", "44909"]
CONTROLLER = "standalone_runtime_r1/mas_independent_web_context_assets_r1.py"
SERVICE_MODULE = "standalone_runtime_r1/services_web_context_assets_r1.py"
RETAINED_OBSERVATION = {"bytes": 3680, "relative_path": ".bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/observation_proxy_extension_r2/root_binding/ROOT_OBSERVATION_PROXY_POLICY_R4.json", "sha256": "33e59a49b9c82d1754dcafe57fdd2f5ada45e93d59ca8c89aa6e88a23991f244"}
RETAINED_R4 = {"relative_path": RUNTIME_RELATIVE + "/mas/new_model_display_r4/display_server.mjs", "bytes": 7893, "sha256": "4099bab95215b85eba16533dedac0ac9de0e9747b69d49ff138584a2735e8943"}
ASSET_MANIFEST = "mas/new_model_display_r5/assessment-assets.json"
BASE_SOURCE_NAMES = (ENTRY, ASSET_MANIFEST,
    "mas/web_context_assets_extension_r1/__init__.py", "mas/web_context_assets_extension_r1/admission.py",
    SERVICE_MODULE, CONTROLLER, "standalone_runtime_r1/mas_web_context_assets_r1.ps1",
    "standalone_runtime_r1/startup_diagnostics_r1.py")
ASSET_DIRECTORY = "mas/new_model_display_r5/"
CONTENT_TYPES = {".html": "text/html; charset=utf-8", ".mjs": "text/javascript; charset=utf-8",
    ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
    ".json": "application/json; charset=utf-8", ".txt": "text/plain; charset=utf-8", ".md": "text/markdown; charset=utf-8", ".zip": "application/zip"}


def validate_presentation_policy(policy, *, current_binding, observation_policy_ref, context_policy_ref):
    """The original load predicate; inputs are exact current owning refs."""
    keys = {"schema_version", "issuer", "decision", "fixture_only", "current_binding", "asset_manifest_ref", "workflow_path",
            "retained_observation_policy_ref", "retained_context_policy_ref", "retained_r4_source_ref", "source_files",
            "web_entry", "web_arguments", "lifecycle_entry", "service_module", "asset_routes", "inherited_api_routes",
            "scientific_or_price_inputs_changed", "read_only", "effects"}
    need(set(policy) == keys and policy["schema_version"] == "root-web-context-assets-policy/2.0" and policy["issuer"] == ISSUER
         and policy["decision"] == "accepted_exact_versioned_web_context_assets" and policy["fixture_only"] is False
         and policy["current_binding"] == current_binding
         and policy["workflow_path"] == "path_a_quick_feedback" and policy["retained_observation_policy_ref"] == reference(observation_policy_ref)
         and policy["retained_context_policy_ref"] == reference(context_policy_ref) and policy["retained_r4_source_ref"] == RETAINED_R4
         and policy["web_entry"] == ENTRY and policy["web_arguments"] == ARGUMENTS and policy["lifecycle_entry"] == CONTROLLER
         and policy["service_module"] == SERVICE_MODULE
         and policy["inherited_api_routes"] == "unchanged_r4_handler_plus_unified_project_data" and policy["scientific_or_price_inputs_changed"] is False
         and policy["read_only"] is True and policy["effects"] == NO_EFFECTS, "WEB_CONTEXT_ASSETS_EXACT_PRESENTATION_POLICY_REQUIRED")


def require_current_software_ref(selected, ref):
    """Keep Root Source and exact installed fixed software as distinct inputs."""
    ref = reference(ref)
    if ref["relative_path"] in selected.refs:
        return selected.require_ref(ref)
    from normal_entry_pool_bridge_r1 import installed_software_path
    installed_software_path(ref)
    return ref


def current_context_version():
    from unified_assessment_r1.context.project_context import SCHEMA, SAVE_SCHEMA
    version=SCHEMA.removeprefix('mas-project-context/')
    need(SCHEMA=='mas-project-context/'+version and SAVE_SCHEMA=='mas-project-context-save/'+version,
         'WEB_CONTEXT_ASSETS_CURRENT_CONTEXT_CONTRACT_REQUIRED')
    return version


def external_wall_example_api_routes(upstream):
    return [
        {'path': '/api/optimization-runs', 'methods': ['GET', 'HEAD'], 'upstream': upstream,
         'upstream_path': '/api/optimization-runs', 'response_limit_bytes': 67108864},
        {'path': '/api/optimization-runs/external-wall-example', 'methods': ['POST'], 'upstream': upstream,
         'upstream_path': '/api/optimization-runs/external-wall-example',
         'command_schema': 'mas-external-wall-example-command/1.1', 'max_body_bytes': 1048576,
         'response_limit_bytes': 16777216},
        {'path': '/api/optimization-runs/component', 'methods': ['POST'], 'upstream': upstream,
         'upstream_path': '/api/optimization-runs/component',
         'command_schema': 'mas-component-optimization-command/1.0', 'max_body_bytes': 1048576,
         'response_limit_bytes': 16777216},
        {'path_prefix': '/api/optimization-runs/', 'path_suffix': '', 'identity': 'optimization_run_id',
         'methods': ['GET', 'HEAD'], 'upstream': upstream, 'upstream_path': 'request_path',
         'response_limit_bytes': 67108864}
    ]


def compatible_library_routes(routes):
    """Validate a coherent protocol family, preserving every other route field."""
    prefix = '/api/material-pipeline/data-packages'
    versions = {prefix: ('mas-user-data-package-upload/1.1', 'mas-user-data-package-upload/1.2'),
        prefix + '/recover': ('mas-user-data-package-recovery/1.1', 'mas-user-data-package-recovery/1.2'),
        prefix + '/library': ('mas-shared-library-command/1.0', 'mas-shared-library-command/1.2'),
        prefix + '/library/operation': ('mas-shared-library-operation-read/1.0', 'mas-shared-library-operation-read/1.2')}
    need(type(routes) is list and all(type(row) is dict for row in routes),
         'WEB_CONTEXT_ASSETS_ROUTE_LIST_REQUIRED')
    selected = [row for row in routes if row.get('path') in versions]
    need(len(selected) == len(versions) and len({row['path'] for row in selected}) == len(versions)
         and any(all(row.get('command_schema') == versions[row['path']][index] for row in selected)
                 for index in (0, 1)), 'WEB_CONTEXT_ASSETS_COHERENT_LIBRARY_PROTOCOL_REQUIRED')
    return [dict(row, command_schema=versions[row['path']][0]) if row.get('path') in versions else row
            for row in routes]


def selected_asset_contract(manifest, selected, policy, *, context_version=None):
    """Validate software routing after the original Owner has qualified Source.

    This check grants no authority. Root members and unchanged fixed software
    use their original selected-build/artifact custody; routes carry no byte pins.
    """
    if context_version is None:context_version=current_context_version()
    from unified_assessment_r1.context.context_transport import MAX_CONTEXT_COMMAND_BYTES
    from unified_assessment_r1.assessment_scheduler import DISPLAY_MAX_BYTES
    need(type(manifest) is dict and set(manifest) == {"schema_version", "web_entry", "asset_routes", "api_routes"}
         and manifest["schema_version"] == "mas-assessment-web-assets/1.0" and manifest["web_entry"] == ENTRY,
         "WEB_CONTEXT_ASSETS_SELECTED_MANIFEST_REQUIRED")
    routes = manifest["asset_routes"]
    need(type(routes) is list and 1 <= len(routes) <= 64, "WEB_CONTEXT_ASSETS_BOUNDED_ROUTE_MANIFEST_REQUIRED")
    paths, sources = set(), set()
    for row in routes:
        need(type(row) is dict and set(row) == {"path", "methods", "source", "content_type"},
             "WEB_CONTEXT_ASSETS_CLOSED_ROUTE_DECLARATION_REQUIRED")
        path, name = row["path"], row["source"]
        need(type(path) is str and path.startswith("/") and len(path) <= 256 and
             all(char.isascii() and (char.isalnum() or char in "/_.-") for char in path) and
             not any(token in path for token in ("?", "#", "%", "\\", ":")) and
             path != "//" and "//" not in path and not set(path.split("/")).intersection({".", ".."}) and
             not path.startswith("/api/") and path not in paths and row["methods"] == ["GET", "HEAD"],
             "WEB_CONTEXT_ASSETS_EXACT_READ_ONLY_ROUTE_REQUIRED")
        need(type(name) is str and name.startswith(ASSET_DIRECTORY) and "\\" not in name and
             not set(name.split("/")).intersection({"", ".", ".."}) and
             str(PurePosixPath(name)) == name and PurePosixPath(name).suffix in CONTENT_TYPES and
             row["content_type"] == CONTENT_TYPES[PurePosixPath(name).suffix],
             "WEB_CONTEXT_ASSETS_FIXED_LOCAL_ASSET_SOURCE_REQUIRED")
        paths.add(path)
        sources.add(name)
    by_path = {row["path"]: row for row in routes}
    need(all(by_path.get(path, {}).get("source") == ASSET_DIRECTORY + "index.html" for path in ("/", "/index.html", "/model")),
         "WEB_CONTEXT_ASSETS_ONE_ASSESSMENT_ENTRY_REQUIRED")
    api_routes = compatible_library_routes(manifest["api_routes"])
    # BIM-MAS Live Link: exact Revit routes on the same business API are allowed in
    # addition to the original route list (which is then checked unchanged).
    live_upstream = {"hostname": "127.0.0.1", "port": 44919}
    live_expected = [
        {"path": "/api/live/revit/status", "methods": ["GET", "HEAD"], "upstream": live_upstream,
         "upstream_path": "/api/live/revit/status"},
        {"path": "/api/live/revit/open", "methods": ["POST"], "upstream": live_upstream, "upstream_path": "/api/live/revit/open",
         "command_schema": "mas-live-revit-command/1.0", "max_body_bytes": 16384},
        {"path": "/api/live/revit/new", "methods": ["POST"], "upstream": live_upstream, "upstream_path": "/api/live/revit/new",
         "command_schema": "mas-live-revit-command/1.0", "max_body_bytes": 16384},
        {"path": "/api/live/revit/show", "methods": ["POST"], "upstream": live_upstream, "upstream_path": "/api/live/revit/show",
         "command_schema": "mas-live-revit-command/1.0", "max_body_bytes": 16384},
        {"path": "/api/live/revit/selection", "methods": ["GET", "HEAD"], "upstream": live_upstream,
         "upstream_path": "/api/live/revit/selection"}]
    # BIM-MAS optimization write-back: six exact POST routes may follow the five Live Link routes.
    writeback_expected = [
        {"path": "/api/live/revit/writeback/" + name, "methods": ["POST"], "upstream": live_upstream,
         "upstream_path": "/api/live/revit/writeback/" + name, "command_schema": "mas-live-revit-writeback/1.0",
         "max_body_bytes": 16384, "response_limit_bytes": 4194304}
        for name in ("candidates", "check", "apply", "verify", "restore", "records")]
    live_routes = [row for row in api_routes if str(row.get("path", "")).startswith("/api/live/")]
    need(live_routes in ([], live_expected, live_expected + writeback_expected), "WEB_LIVE_LINK_EXACT_ROUTES_REQUIRED")
    api_routes = [row for row in api_routes if not str(row.get("path", "")).startswith("/api/live/")]
    # BIM-MAS thermal (U-value) feature: two exact routes on the same business API.
    thermal_expected = [
        {"path": "/api/thermal/catalogue", "methods": ["GET", "HEAD"], "upstream": live_upstream,
         "upstream_path": "/api/thermal/catalogue", "response_limit_bytes": 4194304},
        {"path": "/api/thermal/evaluate", "methods": ["POST"], "upstream": live_upstream,
         "upstream_path": "/api/thermal/evaluate", "command_schema": "mas-thermal-command/1.0",
         "max_body_bytes": 1048576, "response_limit_bytes": 8388608}]
    thermal_routes = [row for row in api_routes if str(row.get("path", "")).startswith("/api/thermal/")]
    need(thermal_routes in ([], thermal_expected), "WEB_THERMAL_EXACT_ROUTES_REQUIRED")
    api_routes = [row for row in api_routes if not str(row.get("path", "")).startswith("/api/thermal/")]
    if ASSET_DIRECTORY + 'report-visuals.mjs' in sources:
        overview = '/api/assessment/report/overview'
        expected = {'path': overview, 'methods': ['GET', 'HEAD'], 'upstream': api_routes[0]['upstream'],
                    'upstream_path': overview, 'response_limit_bytes': 16777216}
        need(api_routes[-1:] == [expected], 'WEB_REPORT_EXACT_OVERVIEW_READ_REQUIRED')
        api_routes = api_routes[:-1]
    if ASSET_DIRECTORY + 'report-analysis.mjs' in sources:
        expected_report = [{'path': '/api/assessment/report' + suffix, 'methods': ['POST'],
            'upstream': api_routes[0]['upstream'], 'upstream_path': '/api/assessment/report' + suffix,
            'command_schema': schema, 'max_body_bytes': 16384, 'response_limit_bytes': 33554432}
            for suffix, schema in (('', 'mas-agent-report-task/1.0'), ('/read', 'mas-agent-report-read/1.0'),
                                   ('/operation', 'mas-agent-report-operation/1.0'))]
        need(api_routes[-3:] == expected_report, 'WEB_REPORT_EXACT_BOUNDED_ANALYSIS_ROUTES_REQUIRED')
        api_routes = api_routes[:-3]
    if ASSET_DIRECTORY + 'report.mjs' in sources:
        saved_scenarios = '/api/material-pipeline/lifecycle-cost/results'
        need(api_routes[-1:] == [{'path': saved_scenarios, 'methods': ['GET', 'HEAD'],
             'upstream': api_routes[0]['upstream'], 'upstream_path': saved_scenarios,
             'response_limit_bytes': 16777216}], 'WEB_REPORT_EXACT_SAVED_SCENARIO_READ_REQUIRED')
        api_routes = api_routes[:-1]
    exact_detail = {"path_prefix": "/api/assessment/details/", "path_suffix": ".json", "identity": "sha256",
         "methods": ["GET", "HEAD"], "upstream": {"hostname": "127.0.0.1", "port": 44919},
         "upstream_path": "request_path", "response_limit_bytes": 33554432}
    if type(api_routes) is list and api_routes[3:4] == [exact_detail]:
        api_routes = api_routes[:3] + api_routes[4:]
    need(api_routes == [{"path": "/api/assessment", "methods": ["GET", "HEAD"],
         "upstream": {"hostname": "127.0.0.1", "port": 44919}, "upstream_path": "/api/assessment", "response_limit_bytes": DISPLAY_MAX_BYTES},
         {"path": "/api/project-data/context", "methods": ["GET", "HEAD", "POST"],
         "upstream": {"hostname": "127.0.0.1", "port": 44919}, "upstream_path": "/api/project-data/context",
         "command_schema": "mas-project-context-save/" + context_version, "response_schema": "mas-project-context/" + context_version, "max_body_bytes": MAX_CONTEXT_COMMAND_BYTES if context_version in ("8.0", "9.0") else 16384 if context_version in ("6.0", "7.0") else 2048},
         {"path_prefix": "/api/assessment/geometry/", "path_suffix": ".json", "identity": "sha256",
         "methods": ["GET", "HEAD"], "upstream": {"hostname": "127.0.0.1", "port": 44919},
         "upstream_path": "request_path", "response_limit_bytes": 33554432},
         {"path": "/api/project-data/files", "methods": ["GET", "HEAD", "POST"],
         "upstream": {"hostname": "127.0.0.1", "port": 44919}, "upstream_path": "/api/project-data/files",
         "body_kind": "multipart/form-data", "max_body_bytes": 135266304, "max_file_bytes": 134217728,
         "response_schema": "mas-project-files/1.0"},
         {"path": "/api/assessment/analyze", "methods": ["POST"],
         "upstream": {"hostname": "127.0.0.1", "port": 44919}, "upstream_path": "/api/assessment/analyze",
         "command_schema": "mas-canonical-assessment-analyze/1.0", "max_body_bytes": 16384, "response_limit_bytes": 33554432}] + [{'path': '/api/material-pipeline/data-packages', 'methods': ['POST'], 'upstream': {'hostname': '127.0.0.1', 'port': 44919}, 'upstream_path': '/api/material-pipeline/data-packages', 'command_schema': 'mas-user-data-package-upload/1.1', 'max_body_bytes': 89482584}, {'path': '/api/material-pipeline/data-packages/recover', 'methods': ['POST'], 'upstream': {'hostname': '127.0.0.1', 'port': 44919}, 'upstream_path': '/api/material-pipeline/data-packages/recover', 'command_schema': 'mas-user-data-package-recovery/1.1', 'max_body_bytes': 4096}, {'path': '/api/material-pipeline/data-packages/capabilities', 'methods': ['GET', 'HEAD'], 'upstream': {'hostname': '127.0.0.1', 'port': 44919}, 'upstream_path': '/api/material-pipeline/data-packages/capabilities'}, {'path_prefix': '/api/material-pipeline/data-packages/', 'path_suffix': '', 'identity': 'request_id', 'methods': ['GET', 'HEAD'], 'upstream': {'hostname': '127.0.0.1', 'port': 44919}, 'upstream_path': 'request_path'}, {'path': '/api/material-pipeline/library', 'methods': ['GET', 'HEAD', 'POST'], 'upstream': {'hostname': '127.0.0.1', 'port': 44919}, 'upstream_path': '/api/material-pipeline/library', 'command_schema': 'mas-material-library-control/1.0', 'max_body_bytes': 16384, 'response_limit_bytes': 33554432}] + [{'path': '/api/material-pipeline/data-packages/library', 'methods': ['POST'], 'upstream': {'hostname': '127.0.0.1', 'port': 44919}, 'upstream_path': '/api/material-pipeline/data-packages/library', 'command_schema': 'mas-shared-library-command/1.0', 'max_body_bytes': 16384, 'response_limit_bytes': 33554432}, {'path': '/api/material-pipeline/data-packages/library/operation', 'methods': ['POST'], 'upstream': {'hostname': '127.0.0.1', 'port': 44919}, 'upstream_path': '/api/material-pipeline/data-packages/library/operation', 'command_schema': 'mas-shared-library-operation-read/1.0', 'max_body_bytes': 32768, 'response_limit_bytes': 33554432}] + ([{"path": "/api/assessment/scenario", "methods": ["POST"], "upstream": {"hostname": "127.0.0.1", "port": 44919}, "upstream_path": "/api/assessment/scenario", "command_schema": "mas-project-assessment-scenario-selection/1.0", "max_body_bytes": 16384},
         {"path": "/api/assessment/scenario/operation", "methods": ["POST"], "upstream": {"hostname": "127.0.0.1", "port": 44919}, "upstream_path": "/api/assessment/scenario/operation", "command_schema": "mas-project-assessment-scenario-operation/1.0", "max_body_bytes": 16384}] if context_version != "4.0" else []) + ([{'path': '/api/assessment/analyze/operation', 'methods': ['POST'], 'upstream': {'hostname': '127.0.0.1', 'port': 44919}, 'upstream_path': '/api/assessment/analyze/operation', 'command_schema': 'mas-canonical-assessment-operation-read/1.0', 'max_body_bytes': 16384, 'response_limit_bytes': 33554432}] if context_version in ("5.0", "6.0", "7.0", "8.0", "9.0") else []) + (external_wall_example_api_routes(manifest["api_routes"][0]["upstream"]) if any(row["source"] == ASSET_DIRECTORY + "external-wall-example.mjs" for row in routes) else []),
         "WEB_CONTEXT_ASSETS_ORIGINAL_ASSESSMENT_PROJECT_ROUTES_REQUIRED")
    expected_names = {RUNTIME_RELATIVE + "/" + name for name in set(BASE_SOURCE_NAMES).union(sources)}
    declared = policy.get("source_files")
    need(type(declared) is list and len(declared) == len(expected_names)
         and {reference(row)["relative_path"] for row in declared} == expected_names,
         "WEB_CONTEXT_ASSETS_EXACT_SELECTED_SOURCE_AND_ROUTES_REQUIRED")
    by_name = {row["relative_path"]: row for row in declared}
    expected_refs = tuple(require_current_software_ref(selected, by_name[name]) for name in sorted(expected_names))
    need(policy.get("asset_routes") == routes,
         "WEB_CONTEXT_ASSETS_EXACT_SELECTED_SOURCE_AND_ROUTES_REQUIRED")
    return routes, expected_refs



class WebContextAssetsAdmission:
    def __init__(self):
        self.stack, self.held, self.original = ExitStack(), [], None
        self.policy = self.policy_ref = None
        self.nonrevocation_ref = self.retained_observation_policy_ref = self.retained_context_policy_ref = None
        self.delivery_held = None
        self.asset_routes = self.asset_source_refs = self.asset_manifest_ref = self.api_routes = None
        self.closed = False
        self.installed_lifecycle = None
        from normal_entry_pool_bridge_r1 import installation_instance_and_profile, installed_lifecycle_ports
        self.installed = installation_instance_and_profile()[0].get("schema_version") in (
            "mas-installation-instance/1.2", "mas-installation-instance/1.3")
        if self.installed:
            self.root = Path(installed_lifecycle_ports()["layout"]["app_root"]).resolve()
            expected = self.root / "mas/web_context_assets_extension_r1/admission.py"
        else:
            self.root = workspace()
            expected = self.root / PACKAGE / "admission.py"
        need(Path(__file__).resolve() == expected, "WEB_CONTEXT_ASSETS_FIXED_INSTALLED_ORIGIN_REQUIRED")

    def no_reparse(self, name):
        path = self.root / name
        need(not any(item.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT for item in (path, *path.parents)), "WEB_CONTEXT_ASSETS_SOURCE_REPARSE_REFUSED")

    def read(self, ref, fixed=None):
        reference(ref, fixed)
        self.no_reparse(ref["relative_path"])
        held = self.stack.enter_context(RetainedFiles(self.root, [ref]))
        self.held.append((held, [ref]))
        return document(held.raw[ref["relative_path"]])

    def load(self):
        try:
            if self.installed:
                return self._load_installed()
            path = self.root / ACCEPTANCE
            need(path.is_file(), "WEB_CONTEXT_ASSETS_EXACT_ROOT_ACCEPTANCE_NOT_BOUND")
            accepted = self.read({"relative_path": ACCEPTANCE, **pin(path.read_bytes())}, ACCEPTANCE)
            need(set(accepted) == {"schema_version", "status", "accepted_by_thread_id", "root_commit", "root_tree", "delivery_ref"}
                 and accepted["schema_version"] == "mas-web-context-assets-accepted-binding/1.0"
                 and accepted["status"] == "accepted_independent_root_readback" and accepted["accepted_by_thread_id"] == MAS_THREAD
                 and all(type(accepted[key]) is str and GIT.fullmatch(accepted[key]) for key in ("root_commit", "root_tree")), "WEB_CONTEXT_ASSETS_ORIGINAL_MAS_ROOT_READBACK_REQUIRED")
            delivery = self.read(accepted["delivery_ref"], DELIVERY)
            self.delivery_held = self.held[-1][0]
            need(set(delivery) == {"schema_version", "issuer", "current_binding", "root_source", "policy_ref", "nonrevocation_ref"}
                 and delivery["schema_version"] == "root-web-context-assets-delivery/1.0" and delivery["issuer"] == ISSUER
                 and type(delivery["root_source"]) is dict and delivery["root_source"].get("commit") == accepted["root_commit"]
                 and delivery["root_source"].get("tree") == accepted["root_tree"], "WEB_CONTEXT_ASSETS_ACCEPTED_ROOT_DELIVERY_MISMATCH")
            self.original = ObservationProxyAdmission().load()
            gate = self.original.context.port.base_gate()
            need(delivery["current_binding"] == gate.admission["current_binding"], "WEB_CONTEXT_ASSETS_CURRENT_ROOT_BINDING_MISMATCH")
            gate.authority._projection(delivery["root_source"])
            # Trust selection only after the owning Root projection has qualified.
            for key in ("policy_ref", "nonrevocation_ref"):
                ref = reference(delivery[key])
                matches = [row for row in delivery["root_source"]["members"] if row.get("installed_relative_to_workspace") == ref["relative_path"]]
                need(len(matches) == 1 and all(matches[0].get(item) == ref[item] for item in ("bytes", "sha256")), "WEB_CONTEXT_ASSETS_POLICY_NOT_IN_ACCEPTED_ROOT_SOURCE")
            policy = self.read(delivery["policy_ref"])
            validate_presentation_policy(policy, current_binding=delivery["current_binding"],
                observation_policy_ref=self.original.policy_ref, context_policy_ref=self.original.context.policy_ref)
            from normal_entry_pool_bridge_r1 import selected_runtime_build_view
            selected = selected_runtime_build_view()
            need(delivery["root_source"]["commit"] == selected.source_identity["commit"] and
                 delivery["root_source"]["tree"] == selected.source_identity["tree"] and
                 tuple(delivery["root_source"]["members"]) == selected.root_members,
                 "WEB_CONTEXT_ASSETS_QUALIFIED_SELECTED_BUILD_REQUIRED")
            manifest_ref = reference(policy["asset_manifest_ref"], RUNTIME_RELATIVE + "/" + ASSET_MANIFEST)
            selected.require_ref(manifest_ref)
            manifest = self.read(manifest_ref)
            routes, expected_refs = selected_asset_contract(manifest, selected, policy)
            sources = policy["source_files"]
            self.asset_routes, self.asset_source_refs, self.asset_manifest_ref = routes, expected_refs, manifest_ref
            self.api_routes = manifest["api_routes"]
            # The manifest is already held by read(); retain each new source once.
            pending_sources = [ref for ref in sources if ref["relative_path"] != manifest_ref["relative_path"]]
            for ref in [*pending_sources, RETAINED_R4]:
                self.no_reparse(ref["relative_path"])
            held = self.stack.enter_context(RetainedFiles(self.root, [*pending_sources, RETAINED_R4]))
            self.held.append((held, [*pending_sources, RETAINED_R4]))
            nonrevocation = self.read(delivery["nonrevocation_ref"])
            need(set(nonrevocation) == {"schema_version", "issuer", "status", "current_binding", "policy_ref"}
                 and nonrevocation["schema_version"] == "root-web-context-assets-nonrevocation/1.0" and nonrevocation["issuer"] == ISSUER
                 and nonrevocation["status"] == "active" and nonrevocation["current_binding"] == delivery["current_binding"]
                 and nonrevocation["policy_ref"] == delivery["policy_ref"], "WEB_CONTEXT_ASSETS_EXACT_ACTIVE_NONREVOCATION_REQUIRED")
            self.policy, self.policy_ref = policy, dict(delivery["policy_ref"])
            self.nonrevocation_ref = dict(delivery["nonrevocation_ref"])
            self.retained_observation_policy_ref = dict(self.original.policy_ref)
            self.retained_context_policy_ref = dict(self.original.context.policy_ref)
            self.replay()
            return self
        except BaseException:
            self.close()
            raise

    def _load_installed(self):
        from types import SimpleNamespace
        from copy import deepcopy
        from normal_entry_pool_bridge_r1 import bind_installed_project_runtime, installed_ordinary_runtime_ports
        from material_pipeline_integration_r1.admission import MaterialPipelineAdmission
        ports = installed_ordinary_runtime_ports()
        self.installed_lifecycle = bind_installed_project_runtime()
        self.original = MaterialPipelineAdmission.from_installed_runtime(lifecycle_admission=self.installed_lifecycle, **ports)
        policy = self.original.policy.get("web_presentation")
        need(type(policy) is dict and set(policy) == {"schema_version", "asset_manifest_ref", "source_files", "asset_routes",
             "web_entry", "web_arguments", "lifecycle_entry", "service_module", "read_only", "effects",
             "retained_context_unchanged", "inherited_r4_unchanged"} and
             policy["schema_version"] == "mas-installed-web-presentation/1.0" and
             policy["web_entry"] == ENTRY and policy["web_arguments"] == ARGUMENTS and
             policy["lifecycle_entry"] == CONTROLLER and policy["service_module"] == SERVICE_MODULE and
             policy["read_only"] is True and policy["effects"] == NO_EFFECTS and
             policy["retained_context_unchanged"] is True and policy["inherited_r4_unchanged"] is True,
             "INSTALLED_WEB_PRESENTATION_FRAGMENT_REQUIRED")
        refs = policy["source_files"]
        qualified = self.original._installed_runtime.profile
        need(type(refs) is list and bool(refs) and len({ref.get("relative_path") for ref in refs}) == len(refs)
             and all(ref in qualified["source_files"] for ref in refs) and
             all(ref in qualified["qualified_code_refs"] for ref in refs if ref.get("relative_path") in BASE_SOURCE_NAMES and
                 ref["relative_path"] != ASSET_MANIFEST), "INSTALLED_WEB_HELD_SOURCE_CLOSURE_REQUIRED")
        raw = self.original.sources.raw
        manifest_ref = policy["asset_manifest_ref"]
        need(manifest_ref in refs and manifest_ref["relative_path"] == ASSET_MANIFEST,
             "INSTALLED_WEB_EXACT_MANIFEST_REF_REQUIRED")
        self._installed_source_refs = deepcopy(refs)
        # The existing JavaScript receipt uses logical Source locators; physical
        # assets remain relative to its installed module on every machine.
        projected = [{**deepcopy(ref), "relative_path": RUNTIME_RELATIVE + "/" + ref["relative_path"]} for ref in refs]
        by_name = {ref["relative_path"]: ref for ref in projected}
        def require_ref(ref):
            need(by_name.get(ref["relative_path"]) == ref, "INSTALLED_WEB_SELECTED_SOURCE_REF_CHANGED")
            return ref
        selected = SimpleNamespace(refs=by_name, require_ref=require_ref)
        self._installed_manifest_raw = raw[ASSET_MANIFEST]
        manifest = document(self._installed_manifest_raw)
        routes, sources = selected_asset_contract(manifest, selected,
            {"source_files": projected, "asset_routes": policy["asset_routes"]})
        self.policy, self.policy_ref = deepcopy(policy), deepcopy(self.original.policy_ref)
        self.asset_routes, self.asset_source_refs = routes, sources
        self.asset_manifest_ref = {**deepcopy(manifest_ref), "relative_path": RUNTIME_RELATIVE + "/" + ASSET_MANIFEST}
        self.api_routes = manifest["api_routes"]
        self.replay()
        return self

    def replay(self):
        need(not self.closed and self.policy is not None, "WEB_CONTEXT_ASSETS_ROOT_QUALIFICATION_NOT_HELD")
        if self.installed:
            self.original.replay()
            need(self.original.policy.get("web_presentation") == self.policy and
                 self.original.policy_ref == self.policy_ref and
                 all(self.original.sources.raw[ref["relative_path"]] ==
                     self.original._installed_runtime._read(ref) for ref in self._installed_source_refs),
                 "INSTALLED_WEB_HELD_PRESENTATION_CHANGED")
            return
        from normal_entry_pool_bridge_r1 import protected_admission_replay
        with protected_admission_replay():
            self.original.replay()
            for held, refs in self.held:
                for ref in refs:
                    self.no_reparse(ref["relative_path"])
                held.replay()
            selected = document(self.delivery_held.raw[DELIVERY])
            need(self.policy_ref == selected["policy_ref"] and self.nonrevocation_ref == selected["nonrevocation_ref"] and
                 self.original.policy_ref == self.retained_observation_policy_ref == self.policy["retained_observation_policy_ref"] and
                 self.original.context.policy_ref == self.retained_context_policy_ref == self.policy["retained_context_policy_ref"] and
                 self.policy["current_binding"] == self.original.context.port.base_gate().admission["current_binding"], "WEB_CONTEXT_ASSETS_RETAINED_BINDING_CHANGED")

    def receipt(self):
        self.replay()
        if self.installed:
            from copy import deepcopy
            return {"status": "qualified_root_bound", "fixture_only": False, "read_only": True, "web_entry": ENTRY,
                "asset_routes": deepcopy(self.asset_routes), "api_routes": deepcopy(self.api_routes),
                "asset_manifest_ref": deepcopy(self.asset_manifest_ref), "retained_context_unchanged": True,
                "inherited_r4_unchanged": True, "retained_observation_policy_ref": None, "retained_context_policy_ref": None,
                "policy_ref": deepcopy(self.policy_ref), "nonrevocation_ref": None,
                "source_files": deepcopy(list(self.asset_source_refs)), "effects": dict(NO_EFFECTS)}
        from normal_entry_pool_bridge_r1 import selected_runtime_build_view
        selected = selected_runtime_build_view()
        delivery = document(self.delivery_held.raw[DELIVERY])
        root_source = delivery["root_source"]
        need(root_source["commit"] == selected.source_identity["commit"] and
             root_source["tree"] == selected.source_identity["tree"] and
             tuple(root_source["members"]) == selected.root_members,
             "WEB_CONTEXT_ASSETS_QUALIFIED_SELECTED_BUILD_REQUIRED")
        # Every mounted source came from the selected software route manifest.
        # Nested assets are exact members, without directory scans or fallback.
        sources = [dict(ref) for ref in self.asset_source_refs]
        for ref in sources:
            require_current_software_ref(selected, ref)
        return {"status": "qualified_root_bound", "fixture_only": False, "read_only": True, "web_entry": ENTRY,
                "asset_routes": self.asset_routes, "api_routes": self.api_routes, "asset_manifest_ref": dict(self.asset_manifest_ref), "retained_context_unchanged": True, "inherited_r4_unchanged": True,
                "retained_observation_policy_ref": dict(self.retained_observation_policy_ref),
                "retained_context_policy_ref": dict(self.retained_context_policy_ref),
                "policy_ref": dict(self.policy_ref), "nonrevocation_ref": dict(self.nonrevocation_ref),
                "source_files": sources, "effects": NO_EFFECTS}

    def close(self):
        if not self.closed:
            self.closed = True
            try:
                self.stack.close()
            finally:
                if self.original is not None:
                    self.original.close()
                if self.installed_lifecycle is not None:
                    self.installed_lifecycle.close()


def _main_with_source_custody():
    need(len(sys.argv) == 1, "WEB_CONTEXT_ASSETS_NO_CALLER_SELECTOR_ARGUMENTS")
    from normal_entry_pool_bridge_r1 import protected_admission_replay
    gate = WebContextAssetsAdmission()
    try:
        primary = None
        try:
            with protected_admission_replay():
                try:
                    gate.load()
                    receipt = gate.receipt()
                except BaseException as error:
                    primary = error
                    raise
        except BaseException as error:
            if primary is not None and error is not primary:
                raise primary from error
            raise
        print(canonical(receipt).decode("utf-8"))
        return 0
    finally:
        gate.close()


def main():
    from pathlib import Path
    import sys
    runtime = MAS.parent
    helper_directory = runtime / "standalone_runtime_r1"
    if str(helper_directory) not in sys.path:
        sys.path.insert(0, str(helper_directory))
    from normal_entry_pool_bridge_r1 import normal_source_custody
    with normal_source_custody(runtime):
        return _main_with_source_custody()

if __name__ == "__main__":
    raise SystemExit(main())
