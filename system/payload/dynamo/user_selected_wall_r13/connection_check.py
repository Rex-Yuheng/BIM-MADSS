"""Read the already-open genuine Host context. Never starts or runs a graph."""
from pathlib import Path


def observe_current_host():
    result = {"schema_version": "mas-product-host-connection-observation/1.0",
              "status": "connection_not_observed", "bridge_connection": "connection_not_observed",
              "effects": {"Run_called": False, "Host_started": False, "Store_opened": False,
                          "Owner_constructed": False, "model_changed": False}}
    try:
        import clr
        clr.AddReference("DynamoRevitDS")
        clr.AddReference("PythonNodeModels")
        clr.AddReference("RevitServices")
        from Dynamo.Applications import DynamoRevit
        from Dynamo.Graph.Workspaces import HomeWorkspaceModel
        from Dynamo.Models import RunSettings, RunType
        from PythonNodeModels import PythonNode
        from RevitServices.Persistence import DocumentManager
        workspace = DynamoRevit.RevitDynamoModel.CurrentWorkspace
        if not isinstance(workspace, HomeWorkspaceModel):
            raise ValueError("PRODUCT_HOST_CURRENT_HOME_WORKSPACE_REQUIRED")
        assembly = clr.GetClrType(HomeWorkspaceModel).Assembly.GetName()
        if str(assembly.Name) != "DynamoCore" or str(assembly.Version) != "3.7.0.11777":
            raise ValueError("PRODUCT_HOST_DYNAMO_3_7_0_11777_REQUIRED")
        prop = clr.GetClrType(HomeWorkspaceModel).GetProperty("RunSettings")
        if prop is None or prop.PropertyType != clr.GetClrType(RunSettings):
            raise ValueError("PRODUCT_HOST_TYPED_RUN_SETTINGS_REQUIRED")
        settings = prop.GetValue(workspace)
        from System import Convert
        mode = clr.GetClrType(RunSettings).GetProperty("RunType")
        if mode is None or mode.PropertyType != clr.GetClrType(RunType) or int(Convert.ToInt32(mode.GetValue(settings))) != 0:
            raise ValueError("PRODUCT_HOST_MANUAL_MODE_REQUIRED")
        graph = Path(str(workspace.FileName))
        expected = Path(__file__).parent / "graph.dyn"
        if graph != expected or str(workspace.Guid) != "773cd294-a612-4fc9-9943-9b2959a489de":
            raise ValueError("PRODUCT_HOST_INSTALLED_GRAPH_IDENTITY_REQUIRED")
        nodes = [node for node in workspace.Nodes if str(node.GUID).replace("-", "").lower() == "f9ea680fb3a94489b33eaeeb3f499f29"]
        if len(nodes) != 1 or not isinstance(nodes[0], PythonNode) or str(nodes[0].EngineName) != "CPython3":
            raise ValueError("PRODUCT_HOST_ACTUAL_CPYTHON3_REQUIRED")
        application = DocumentManager.Instance.CurrentUIApplication.Application
        if str(application.VersionNumber) != "2026" or str(application.SubVersionNumber) != "2026.5":
            raise ValueError("PRODUCT_HOST_REVIT_2026_5_REQUIRED")
        import sys
        from System import Environment
        result.update(status="host_context_observed_bridge_not_observed", engine="CPython3",
                      dynamo_version=str(assembly.Version), revit_version=str(application.VersionNumber),
                      revit_subversion=str(application.SubVersionNumber), revit_build=str(application.VersionBuild),
                      host_python_version=sys.version, dotnet_runtime_version=str(Environment.Version),
                      graph_relative_to_product="dynamo/user_selected_wall_r13/graph.dyn",
                      note="The read bridge is observed only by its qualified describe/close handshake; this function does not run it.")
    except Exception as error:
        result["reason"] = str(error)
    return result
