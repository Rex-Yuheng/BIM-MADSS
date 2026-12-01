# Connect a new MAS installation to Dynamo

Use this once for the supported Revit 2026 / Dynamo 3.7 installation and Windows user who will use MAS. Complete MAS installation and its Initialize action first.

1. Start Revit normally and open Dynamo.
2. Open **Preferences → Package Settings → Node and Package File Locations**.
3. If a package location points to a different MAS installation, remove that entry. Choose **Add Path** and select the **dynamo** folder inside the MAS installation you are using. Keep Dynamo's default and unrelated package locations.
4. Save the preference. Close Dynamo and Revit normally, then reopen them. Dynamo view extensions can require a fresh host session to load. Save your model when the normal Revit prompt requires it.
5. Check the Dynamo console to confirm **MAS Project Client Lifecycle** loaded from the same installation as the graph you plan to open.
6. Follow the model workflow below using the installed public graph, **dynamo/MAS Assessment.dyn**, in Manual mode.

The folder browser selects the installation you actually chose. Package metadata and the extension definition are already supplied. No IDs, graph node paths, code or XML need to be entered. Loading the project connection does not itself capture a scientific snapshot, analyze, optimize or replace model materials.

## Model workflow

1. In Revit, transfer **Materials** from the paired **Revit_Materials.rvt** using native **Transfer Project Standards**. Assign them in **Edit Type > Structure** and design the model. MAS reads their structured permanent ID and record version; it does not create, update or backfill materials.
2. In MAS desktop, open **Project & Data** and create or select the project. Open the **Materials** page and select the exact release separately under **Materials**, **Removal & Disposal**, and **Scaffolding** as needed. Use **Import ZIP** for a package you have yet to import, or **Use existing library** to select an imported release.
3. In Dynamo, open the installed **dynamo/MAS Assessment.dyn** and choose **Run** once in Manual mode. Keep the Revit document open while using the live connection. MAS desktop shows the document when the connection is ready.
4. In **Project & Data**, use the live Dynamo connection to sync the current Revit model. Review the native scope preview before accepting it. If the Revit model changes, sync it again to accept a new snapshot.
5. In **Assessment**, choose **GWP** or **Full assessment**, then select **Run**. View the saved results, coverage and gaps in MAS desktop. Loading a saved snapshot and refreshing the display are read actions. For an unconfirmed operation, use its original continuation when offered.

The native connection lets you keep working in Revit. MAS retains receipts for pending operations. Calculation and material transfer each require their own explicit action.

Optional optimization uses the selected component's actual frozen total thickness with qualified slot choices. Its existing admission and runtime gate remain controlling. It does not change Revit materials or geometry.

## Existing installations

When switching to a different MAS installation, replace the prior MAS package location through Dynamo Preferences, then close Dynamo and Revit normally and reopen them. A single Dynamo host session supports one MAS extension registration. A same-root MAS update can reuse that location.

## If the extension is unavailable

Check that the selected folder belongs to this installation and that the supported Revit/Dynamo version is running. Review the Dynamo console/package load status. Keep any exact load error when asking for support. Do not treat an unavailable extension as a completed MAS connection or rerun capture to test registration.

## Package layout

The installed package folder is **dynamo/project_client_lifecycle_r1**. It contains the original **MasProjectClientLifecycle.dll**, **pkg.json**, and **extra/MasProjectClientLifecycle_ViewExtensionDefinition.xml**. The definition refers to that same DLL by a relative path. The original assembly location is preserved across different installation roots and Windows accounts.

The customer package contains one view-extension definition. An older root-level definition from development or a separate user package is not part of this fresh package.

## Official Dynamo instructions

Dynamo documents custom package locations through its Preferences folder browser: [Package Introduction](https://primer2.dynamobim.org/6_custom_nodes_and_packages/6-2_packages/1-introduction).

Dynamo documents view-extension manifests with relative assembly paths, package metadata, console verification and host reopening when required: [Extensions as Packages](https://primer2.dynamobim.org/1_developer_primer_intro/3_developing_for_dynamo/2-extensions-as-packages).
