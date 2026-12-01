// BIM-MAS Live Link: Revit 2026 external application for the C:\BIM-MAS copy.
//
// * Loads with Revit. When a project document opens (or becomes active) it runs the
//   installed "MAS Assessment.dyn" through Dynamo's journal automation, so the existing
//   MAS bootstrap opens its persistent native client and wakes the MAS desktop. No manual
//   Dynamo window or Manual Run is needed.
// * Listens on a local named pipe so the MAS desktop/front end can ask this Revit to open
//   or create a project document ("open" / "new"), check status, or reconnect.
// * Everything it does is logged to the configured log file.
using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.IO;
using System.IO.Pipes;
using System.Linq;
using System.Reflection;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Threading;
using System.Threading.Tasks;
using Autodesk.Revit.ApplicationServices;
using Autodesk.Revit.Attributes;
using Autodesk.Revit.DB;
using Autodesk.Revit.DB.Events;
using Autodesk.Revit.UI;
using Autodesk.Revit.UI.Events;

namespace BimMasLiveLink
{
    public sealed class Settings
    {
        public string app_root { get; set; } = @"C:\BIM-MAS\runs\current\App";
        public string dynamo_dir { get; set; } = @"D:\Revit 2026\AddIns\DynamoForRevit";
        public string graph_relative { get; set; } = @"dynamo\MAS Assessment.dyn";
        public bool auto_connect { get; set; } = true;
        // Opening another project from MAS restarts Dynamo on it (one MAS link per Revit session).
        public bool hot_switch { get; set; } = true;
        // The MAS client lifecycle host is a Dynamo view extension, which only loads with the Dynamo UI.
        public bool dynamo_show_ui { get; set; } = true;
        // Dynamo highlight of the Revit selection writes the MAS graph's selection input and runs the
        // graph; while that edit is pending the MAS client stops serving native actions (capture).
        // Off by default until it runs without touching the MAS graph.
        public bool dynamo_selection_preview { get; set; } = false;
        public string pipe_name { get; set; } = "BimMasLiveLink";
        public string log_path { get; set; } = @"C:\BIM-MAS\_logs\livelink.log";
        // Only documents under these folders connect automatically, so ordinary Revit work
        // with the original MAS installation is never redirected to this copy.
        public string[] auto_connect_path_prefixes { get; set; } = { @"C:\BIM-MAS\" };
        // Loaded from app_root before Dynamo starts, so Dynamo binds the copy's MAS client
        // assembly and not a same-named package registered elsewhere.
        public string[] preload_assemblies { get; set; } = { @"dynamo\project_client_lifecycle_r1\MasProjectClientLifecycle.dll" };

        public bool Accepts(Document document)
        {
            var path = document?.PathName ?? "";
            return auto_connect_path_prefixes == null || auto_connect_path_prefixes.Length == 0 ||
                   auto_connect_path_prefixes.Any(prefix => path.StartsWith(prefix, StringComparison.OrdinalIgnoreCase));
        }

        public static Settings Load(string directory)
        {
            var path = Path.Combine(directory, "BimMasLiveLink.json");
            var settings = File.Exists(path)
                ? JsonSerializer.Deserialize<Settings>(File.ReadAllText(path)) ?? new Settings()
                : new Settings();
            // Per-process override: a Revit started with BIMMAS_LIVELINK_CONFIG pointing at a json
            // uses that json's app_root, allowed_roots (and log_path, if given). Unset: unchanged.
            var overridePath = Environment.GetEnvironmentVariable("BIMMAS_LIVELINK_CONFIG");
            if (!string.IsNullOrWhiteSpace(overridePath) && File.Exists(overridePath))
            {
                using var json = JsonDocument.Parse(File.ReadAllText(overridePath));
                var root = json.RootElement;
                if (root.TryGetProperty("app_root", out var appRoot) && appRoot.ValueKind == JsonValueKind.String)
                    settings.app_root = appRoot.GetString();
                if (root.TryGetProperty("allowed_roots", out var roots) && roots.ValueKind == JsonValueKind.Array)
                    settings.auto_connect_path_prefixes = roots.EnumerateArray()
                        .Where(item => item.ValueKind == JsonValueKind.String)
                        .Select(item => item.GetString()).ToArray();
                if (root.TryGetProperty("log_path", out var logPath) && logPath.ValueKind == JsonValueKind.String)
                    settings.log_path = logPath.GetString();
                settings.override_path = overridePath;
            }
            return settings;
        }

        [System.Text.Json.Serialization.JsonIgnore]
        public string override_path { get; set; }

        public string GraphPath => Path.Combine(app_root, graph_relative);
    }

    internal static class Log
    {
        private static readonly object Gate = new object();
        public static string PathName;

        public static void Write(string message)
        {
            try
            {
                lock (Gate)
                {
                    Directory.CreateDirectory(Path.GetDirectoryName(PathName));
                    File.AppendAllText(PathName, DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss.fff") + " " + message + Environment.NewLine);
                }
            }
            catch
            {
                // Logging must never break Revit.
            }
        }
    }

    /// <summary>Work that must run inside a Revit API context, with an optional reply.</summary>
    internal sealed class Job
    {
        public Func<UIApplication, object> Work;
        public TaskCompletionSource<object> Done = new TaskCompletionSource<object>(TaskCreationOptions.RunContinuationsAsynchronously);
        public string Name;
    }

    public sealed partial class App : IExternalApplication
    {
        internal static App Instance;
        internal Settings Settings;
        private readonly ConcurrentQueue<Job> _jobs = new ConcurrentQueue<Job>();
        private readonly HashSet<string> _connectedDocuments = new HashSet<string>();
        private readonly HashSet<string> _pendingDocuments = new HashSet<string>();
        private string _dynamoDocument;
        private CancellationTokenSource _stop;
        private UIControlledApplication _ui;
        private DateTime _startedAt;

        public Result OnStartup(UIControlledApplication application)
        {
            Instance = this;
            _ui = application;
            _startedAt = DateTime.Now;
            var directory = Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location);
            Settings = Settings.Load(directory);
            Log.PathName = Settings.log_path;
            Log.Write("startup: app_root=" + Settings.app_root + " auto_connect=" + Settings.auto_connect
                      + (Settings.override_path != null ? " override=" + Settings.override_path : ""));

            application.ControlledApplication.DocumentOpened += OnDocumentOpened;
            application.ControlledApplication.DocumentCreated += OnDocumentCreated;
            application.ViewActivated += OnViewActivated;
            application.SelectionChanged += OnSelectionChanged;
            _event = ExternalEvent.Create(new JobRunner(this));
            CreateRibbon(application, directory);

            _stop = new CancellationTokenSource();
            var token = _stop.Token;
            new Thread(() => PipeServer(token)) { IsBackground = true, Name = "BimMasLiveLink pipe" }.Start();
            return Result.Succeeded;
        }

        public Result OnShutdown(UIControlledApplication application)
        {
            _stop?.Cancel();
            application.ViewActivated -= OnViewActivated;
            application.SelectionChanged -= OnSelectionChanged;
            application.ControlledApplication.DocumentOpened -= OnDocumentOpened;
            application.ControlledApplication.DocumentCreated -= OnDocumentCreated;
            Log.Write("shutdown");
            return Result.Succeeded;
        }

        private void CreateRibbon(UIControlledApplication application, string directory)
        {
            try
            {
                const string tab = "BIM-MADSS";
                application.CreateRibbonTab(tab);
                var panel = application.CreateRibbonPanel(tab, "Live Link");
                var assembly = Assembly.GetExecutingAssembly().Location;
                panel.AddItem(new PushButtonData("BimMasConnect", "连接 MADSS", assembly, typeof(ConnectCommand).FullName)
                {
                    ToolTip = "把当前 Revit 项目连接到 MADSS，必要时唤醒 MADSS 客户端"
                });
            }
            catch (Exception error)
            {
                Log.Write("ribbon unavailable: " + error.Message);
            }
        }

        // ---------------------------------------------------------------- events

        private static bool IsProject(Document document) =>
            document != null && !document.IsFamilyDocument && !document.IsLinked;

        private static string DocumentKey(Document document)
        {
            // One key per open file. Copies of one .rvt (or projects from one template) share
            // ProjectInformation.UniqueId, so that alone would treat a second file as connected.
            var path = document.PathName;
            return string.IsNullOrEmpty(path) ? "unsaved:" + document.Title : path.ToLowerInvariant();
        }

        private void OnDocumentOpened(object sender, DocumentOpenedEventArgs e)
        {
            if (e.Status != RevitAPIEventStatus.Succeeded || !IsProject(e.Document)) return;
            Log.Write("document opened: " + e.Document.Title);
            RequestAutoConnect(e.Document);
        }

        private void OnDocumentCreated(object sender, DocumentCreatedEventArgs e)
        {
            if (e.Status != RevitAPIEventStatus.Succeeded || !IsProject(e.Document)) return;
            Log.Write("document created: " + e.Document.Title);
            RequestAutoConnect(e.Document);
        }

        // Revit -> MAS: remember only the latest selection (read-only; the model is not touched).
        private readonly object _selectionLock = new object();
        private readonly object _statusLock = new object();
        private Task<object> _statusTask;
        private object _lastStatus;
        private object _lastSelection;
        private string _previewPending;
        private long _selectionSequence;
        private void OnSelectionChanged(object sender, SelectionChangedEventArgs e)
        {
            try
            {
                var document = e.GetDocument();
                var ids = e.GetSelectedElements().Take(200)
                    .Select(id => document.GetElement(id)?.UniqueId).Where(uid => uid != null).ToList();
                lock (_selectionLock)
                    _lastSelection = new { sequence = ++_selectionSequence, document = document.Title, path = document.PathName,
                                           unique_ids = ids, at = DateTime.Now.ToString("s") };
                // Three-way link: the MAS graph's preview node shows the selected element in Dynamo.
                if (ids.Count > 0 && Settings?.GraphPath != null && Settings.dynamo_selection_preview)
                {
                    var uid = ids[0];
                    bool queue;
                    lock (_selectionLock) { queue = _previewPending == null; _previewPending = uid; }
                    if (queue) Enqueue("dynamo preview", app =>
                    {
                        string next; lock (_selectionLock) { next = _previewPending; _previewPending = null; }
                        return DynamoRunner.PreviewSelection(Settings.GraphPath, Settings.dynamo_dir, next);
                    });
                }
            }
            catch (Exception error) { Log.Write("selection: " + error.Message); }
        }

        private static object ConstrainWallTops(UIApplication app)
        {
            var document = app.ActiveUIDocument?.Document;
            if (document == null) return new { status = "error", message = "no active document" };
            var levels = new FilteredElementCollector(document).OfClass(typeof(Level)).Cast<Level>().OrderBy(l => l.Elevation).ToList();
            var changed = new List<object>();
            using (var transaction = new Transaction(document, "BIM-MAS: constrain wall tops"))
            {
                transaction.Start();
                foreach (var wall in new FilteredElementCollector(document).OfClass(typeof(Wall)).Cast<Wall>())
                {
                    var top = wall.get_Parameter(BuiltInParameter.WALL_HEIGHT_TYPE);
                    if (top == null || top.IsReadOnly || top.AsElementId() != ElementId.InvalidElementId) continue;
                    var baseLevel = document.GetElement(wall.LevelId) as Level;
                    if (baseLevel == null) continue;
                    var baseOffset = wall.get_Parameter(BuiltInParameter.WALL_BASE_OFFSET)?.AsDouble() ?? 0;
                    var height = wall.get_Parameter(BuiltInParameter.WALL_USER_HEIGHT_PARAM)?.AsDouble() ?? 0;
                    var topZ = baseLevel.Elevation + baseOffset + height;
                    var target = levels.FirstOrDefault(l => l.Elevation >= topZ - 1e-6 && l.Elevation > baseLevel.Elevation) ?? levels.Last();
                    if (target.Id == baseLevel.Id) continue;
                    top.Set(target.Id);
                    wall.get_Parameter(BuiltInParameter.WALL_TOP_OFFSET)?.Set(topZ - target.Elevation);
                    changed.Add(new { unique_id = wall.UniqueId, base_level = baseLevel.Name, top_level = target.Name,
                                      height_mm = Math.Round(height * 304.8, 1), top_offset_mm = Math.Round((topZ - target.Elevation) * 304.8, 1) });
                }
                transaction.Commit();
            }
            if (changed.Count > 0 && !string.IsNullOrEmpty(document.PathName)) document.Save();
            return new { status = "applied", walls = changed, saved = changed.Count > 0 };
        }

        private static object SetTypeTextParameter(UIApplication app, string sharedFile, string name, string categoryName,
                                                   Dictionary<string, string> values, bool save)
        {
            var document = app.ActiveUIDocument?.Document;
            if (document == null) return new { status = "error", message = "No active Revit document." };
            if (!File.Exists(sharedFile)) return new { status = "error", message = "Shared parameter file not found: " + sharedFile };
            var category = (BuiltInCategory)Enum.Parse(typeof(BuiltInCategory), categoryName);
            var previous = app.Application.SharedParametersFilename;
            ExternalDefinition definition;
            try
            {
                app.Application.SharedParametersFilename = sharedFile;
                definition = app.Application.OpenSharedParameterFile().Groups.SelectMany(g => g.Definitions.Cast<Definition>())
                    .OfType<ExternalDefinition>().FirstOrDefault(d => d.Name == name);
            }
            finally { app.Application.SharedParametersFilename = previous; }
            if (definition == null) return new { status = "error", message = "Parameter not in the shared file: " + name };
            var set = new List<object>();
            using (var transaction = new Transaction(document, "MAS: " + name))
            {
                transaction.Start();
                var categories = app.Application.Create.NewCategorySet();
                categories.Insert(Category.GetCategory(document, category));
                var binding = app.Application.Create.NewTypeBinding(categories);
                if (!document.ParameterBindings.Insert(definition, binding, GroupTypeId.Data))
                    document.ParameterBindings.ReInsert(definition, binding, GroupTypeId.Data);
                foreach (var type in new FilteredElementCollector(document).OfCategory(category).WhereElementIsElementType().Cast<ElementType>())
                {
                    var key = values.Keys.FirstOrDefault(k => type.Name.Contains(k));
                    if (key == null) continue;
                    var parameter = type.get_Parameter(definition.GUID);
                    if (parameter == null || parameter.IsReadOnly) { set.Add(new { type = type.Name, status = "parameter_unavailable" }); continue; }
                    parameter.Set(values[key]);
                    set.Add(new { type = type.Name, value = values[key] });
                }
                transaction.Commit();
            }
            if (save) document.Save();
            return new { status = "set", parameter = name, guid = definition.GUID.ToString(), types = set, saved = save };
        }

        // MAS -> Revit: select and zoom to elements (no transaction, nothing is changed).
        private static object ShowElements(UIApplication app, List<string> uniqueIds)
        {
            var uidoc = app.ActiveUIDocument;
            if (uidoc == null) return new { status = "error", message = "No active Revit document." };
            var document = uidoc.Document;
            var found = new List<ElementId>(); var missing = new List<string>();
            foreach (var uid in uniqueIds)
            {
                var element = document.GetElement(uid);
                if (element == null) missing.Add(uid); else found.Add(element.Id);
            }
            if (found.Count == 0) return new { status = "not_found", document = document.Title, missing };
            // When the active view does not show the elements (a legend, a sheet, another level), Revit
            // would ask to search closed views: switch to the default 3D view first. Changing the
            // active view changes nothing in the model.
            var visible = false;
            try
            {
                visible = !(uidoc.ActiveView is ViewSheet) && new FilteredElementCollector(document, uidoc.ActiveView.Id)
                    .WherePasses(new ElementIdSetFilter(found)).Any();
            }
            catch (Exception) { visible = false; }
            if (!visible)
            {
                var views = new FilteredElementCollector(document).OfClass(typeof(View3D)).Cast<View3D>().Where(v => !v.IsTemplate).ToList();
                var view3d = views.FirstOrDefault(v => v.Name == "{3D}") ?? views.FirstOrDefault();
                if (view3d != null) uidoc.ActiveView = view3d;
            }
            uidoc.Selection.SetElementIds(found);
            uidoc.ShowElements(found);
            return new { status = "shown", document = document.Title, shown = found.Count, missing };
        }

        private void OnViewActivated(object sender, ViewActivatedEventArgs e)
        {
            if (IsProject(e.Document)) RequestAutoConnect(e.Document);
        }

        private void RequestAutoConnect(Document document)
        {
            if (!Settings.auto_connect || !Settings.Accepts(document)) return;
            var key = DocumentKey(document);
            lock (_pendingDocuments)
            {
                if (_connectedDocuments.Contains(key) || !_pendingDocuments.Add(key)) return;
            }
            Enqueue("auto-connect " + document.Title, app => Connect(app, key, false));
        }

        private ExternalEvent _event;

        /// <summary>Runs queued jobs in a Revit API context. Dynamo cannot start inside Idling
        /// (it subscribes to Idling itself), so jobs run from an ExternalEvent instead.</summary>
        private sealed class JobRunner : IExternalEventHandler
        {
            private readonly App _owner;
            public JobRunner(App owner) { _owner = owner; }
            public string GetName() => "BIM-MAS Live Link";

            public void Execute(UIApplication app)
            {
                while (_owner._jobs.TryDequeue(out var job))
                {
                    try
                    {
                        job.Done.TrySetResult(job.Work(app));
                    }
                    catch (Exception error)
                    {
                        Log.Write("job failed: " + job.Name + ": " + error);
                        job.Done.TrySetException(error);
                    }
                }
            }
        }

        internal Task<object> Enqueue(string name, Func<UIApplication, object> work)
        {
            var job = new Job { Name = name, Work = work };
            _jobs.Enqueue(job);
            var raised = _event?.Raise();
            if (raised != null && raised != ExternalEventRequest.Accepted && raised != ExternalEventRequest.Pending)
                Log.Write("external event not accepted: " + raised);
            return job.Done.Task;
        }

        // ---------------------------------------------------------------- connect

        /// <summary>Run the installed MAS graph for the active document through Dynamo automation.</summary>
        internal object Connect(UIApplication app, string expectedKey, bool force)
        {
            var active = app.ActiveUIDocument?.Document;
            if (!IsProject(active))
                return new { status = "no_active_project" };
            var key = DocumentKey(active);
            if (expectedKey != null && key != expectedKey)
            {
                // Another document became active first; it gets its own request.
                lock (_pendingDocuments) _pendingDocuments.Remove(expectedKey);
                return new { status = "document_not_active" };
            }
            lock (_pendingDocuments)
            {
                if (!force && _connectedDocuments.Contains(key)) return new { status = "already_connected", document = active.Title };
            }
            // Dynamo for Revit stays attached to the document it started on, so the MAS client in
            // this Revit session serves that one project. Say so instead of claiming a connection.
            // Hot switch: Dynamo for Revit stays on the document it started on, so close it (the MAS
            // graph is a read client; nothing in the graph is saved) and start it again on this document.
            string boundTo;
            lock (_pendingDocuments) boundTo = _dynamoDocument;
            if (boundTo != null && boundTo != key && Settings.hot_switch)
            {
                var closed = DynamoRunner.Close(Settings.dynamo_dir);
                Log.Write("hot switch from " + boundTo + " to " + key + ": " + closed);
                lock (_pendingDocuments) { _dynamoDocument = null; _connectedDocuments.Clear(); _pendingDocuments.Remove(key); }
                if (closed == "closed" || closed == "not_open")
                {
                    // Dynamo finishes its shutdown on the UI thread after this job; start it again afterwards.
                    new Thread(() => { Thread.Sleep(4000); Enqueue("hot switch connect", a => Connect(a, null, true)); })
                        { IsBackground = true, Name = "BimMasLiveLink hot switch" }.Start();
                    return new { status = "switching", document = active.Title, previous = boundTo };
                }
            }
            lock (_pendingDocuments)
            {
                if (_dynamoDocument != null && _dynamoDocument != key)
                {
                    _pendingDocuments.Remove(key);
                    Log.Write("not connected " + active.Title + ": this Revit session's MAS link serves " + _dynamoDocument);
                    return new { status = "bound_to_other_project", document = active.Title, connected_path = _dynamoDocument,
                                 message = "This Revit session is linked to another project. Open this project in its own Revit window to link it." };
                }
            }
            var graph = Settings.GraphPath;
            if (!File.Exists(graph))
            {
                Log.Write("graph missing: " + graph);
                return new { status = "graph_missing", graph };
            }
            var watch = System.Diagnostics.Stopwatch.StartNew();
            foreach (var relative in Settings.preload_assemblies ?? Array.Empty<string>())
            {
                var assemblyPath = Path.Combine(Settings.app_root, relative);
                var name = Path.GetFileNameWithoutExtension(assemblyPath);
                var loaded = AppDomain.CurrentDomain.GetAssemblies().FirstOrDefault(item => item.GetName().Name == name);
                if (loaded == null && File.Exists(assemblyPath))
                {
                    Assembly.LoadFrom(assemblyPath);
                    Log.Write("preloaded " + assemblyPath);
                }
                else if (loaded != null && !string.Equals(loaded.Location, assemblyPath, StringComparison.OrdinalIgnoreCase))
                {
                    Log.Write("warning: " + name + " already loaded from " + loaded.Location + "; the MAS graph will refuse it");
                }
            }
            var outcome = DynamoRunner.Run(app, graph, Settings.dynamo_dir, Settings.dynamo_show_ui);
            watch.Stop();
            lock (_pendingDocuments)
            {
                _pendingDocuments.Remove(key);
                if (outcome.Ok) { _connectedDocuments.Add(key); _dynamoDocument ??= key; }
            }
            Log.Write($"connect {active.Title}: {(outcome.Ok ? "ok" : "failed")} in {watch.ElapsedMilliseconds} ms {outcome.Message}");
            if (outcome.Ok) EnsureGraphRuns(graph);
            return new { status = outcome.Ok ? "connecting" : "failed", message = outcome.Message, document = active.Title, elapsed_ms = watch.ElapsedMilliseconds };
        }

        /// <summary>The MAS graph is a Manual-run graph, and Dynamo may first ask whether to open a
        /// file from an untrusted location. Watch until the graph is open, then run it once.</summary>
        private void EnsureGraphRuns(string graph)
        {
            var deadline = DateTime.Now.AddMinutes(10);
            new Thread(() =>
            {
                while (DateTime.Now < deadline)
                {
                    Thread.Sleep(1500);
                    object state;
                    try
                    {
                        state = Enqueue("ensure graph run", app => DynamoRunner.RunOpenGraph(graph, Settings.dynamo_dir)).Result;
                    }
                    catch (Exception error)
                    {
                        Log.Write("ensure graph run failed: " + error.InnerException?.Message);
                        return;
                    }
                    var text = state as string;
                    if (text != null && text.StartsWith("ran:"))
                    {
                        // Confirm Dynamo really evaluated the graph (a run requested while Dynamo is
                        // still settling the opened file can be dropped); otherwise ask again.
                        var before = long.Parse(text.Substring(4));
                        Thread.Sleep(8000);
                        var after = Convert.ToInt64(Enqueue("evaluation count", app => DynamoRunner.EvaluationCount(Settings.dynamo_dir)).Result);
                        if (after > before)
                        {
                            Log.Write($"graph evaluated ({before} -> {after}): {graph}");
                            return;
                        }
                        Log.Write($"graph run not evaluated yet ({before} -> {after}); retrying");
                    }
                }
                Log.Write("graph not opened within 10 minutes (Dynamo trust prompt unanswered?)");
            }) { IsBackground = true, Name = "BimMasLiveLink graph run" }.Start();
        }

        private bool IsConnected(Document document)
        {
            lock (_pendingDocuments) return _connectedDocuments.Contains(DocumentKey(document));
        }

        internal void ForgetConnection(Document document)
        {
            lock (_pendingDocuments) _connectedDocuments.Remove(DocumentKey(document));
        }

        // ---------------------------------------------------------------- pipe API

        private void PipeServer(CancellationToken token)
        {
            while (!token.IsCancellationRequested)
            {
                try
                {
                    // One pipe per Revit process, so MAS can tell several running Revit sessions apart.
                    using var pipe = new NamedPipeServerStream(Settings.pipe_name + "." + Environment.ProcessId, PipeDirection.InOut, 4,
                        PipeTransmissionMode.Byte, PipeOptions.Asynchronous);
                    pipe.WaitForConnectionAsync(token).GetAwaiter().GetResult();
                    using var reader = new StreamReader(pipe, new UTF8Encoding(false), false, 4096, true);
                    using var writer = new StreamWriter(pipe, new UTF8Encoding(false), 4096, true) { AutoFlush = true };
                    var line = reader.ReadLine();
                    string reply;
                    try
                    {
                        reply = JsonSerializer.Serialize(Handle(line));
                    }
                    catch (Exception error)
                    {
                        reply = JsonSerializer.Serialize(new { status = "error", message = error.Message });
                    }
                    writer.WriteLine(reply);
                }
                catch (OperationCanceledException)
                {
                    return;
                }
                catch (Exception error)
                {
                    Log.Write("pipe error: " + error.Message);
                    Thread.Sleep(500);
                }
            }
        }

        private object LastSelection() { lock (_selectionLock) return _lastSelection; }

        private object Handle(string line)
        {
            using var request = JsonDocument.Parse(line ?? "{}");
            var root = request.RootElement;
            var action = root.TryGetProperty("action", out var a) ? a.GetString() : null;
            var path = root.TryGetProperty("path", out var p) ? p.GetString() : null;
            Log.Write("pipe request: " + action + " " + path);
            switch (action)
            {
                case "status":
                    // One queued status job at a time; while Revit's main thread is busy (a long Dynamo
                    // run, an analysis host call) the last answer is returned with busy=true, so MAS
                    // still shows the connected document instead of "Revit not running".
                    lock (_statusLock)
                        if (_statusTask == null || _statusTask.IsCompleted) _statusTask = Enqueue("status", app => new
                    {
                        status = "ready",
                        revit_version = app.Application.VersionNumber,
                        active_document = app.ActiveUIDocument?.Document?.Title,
                        active_path = app.ActiveUIDocument?.Document?.PathName,
                        app_root = Settings.app_root,
                        started = _startedAt.ToString("s"),
                        process_id = Environment.ProcessId,
                        documents = app.Application.Documents.Cast<Document>().Where(IsProject).Select(document => new
                        {
                            title = document.Title,
                            path = document.PathName,
                            active = document.Equals(app.ActiveUIDocument?.Document),
                            connected = IsConnected(document)
                        }).ToList(),
                        last_selection = LastSelection()
                    });
                    Task<object> pendingStatus;
                    lock (_statusLock) pendingStatus = _statusTask;
                    if (pendingStatus.Wait(TimeSpan.FromSeconds(3)))
                    {
                        lock (_statusLock) _lastStatus = pendingStatus.Result;
                        return pendingStatus.Result;
                    }
                    lock (_statusLock)
                    {
                        if (_lastStatus == null) return new { status = "busy", busy = true, process_id = Environment.ProcessId, last_selection = LastSelection() };
                        var cached = JsonSerializer.SerializeToNode(_lastStatus)!.AsObject();
                        cached["busy"] = true;
                        cached["last_selection"] = JsonSerializer.SerializeToNode(LastSelection());
                        return cached;
                    }
                case "selection":
                    // Answered from the pipe thread, so it works while Revit is busy.
                    return new { status = "ready", process_id = Environment.ProcessId, last_selection = LastSelection() };
                case "set_type_text_parameter":
                    // Bind a shared text parameter as a TYPE parameter of one category and set it on the
                    // types whose name contains each key (same result as editing Type Properties).
                    var spFile = root.GetProperty("shared_file").GetString();
                    var spName = root.GetProperty("name").GetString();
                    var spCategory = root.GetProperty("category").GetString();
                    var spValues = root.GetProperty("values").EnumerateObject().ToDictionary(x => x.Name, x => x.Value.GetString());
                    var spSave = root.TryGetProperty("save", out var sps) && sps.GetBoolean();
                    return Wait(Enqueue("set type parameter", app => SetTypeTextParameter(app, spFile, spName, spCategory, spValues, spSave)), 300);
                case "dynamo_model_view":
                    return Wait(Enqueue("dynamo model view", app => DynamoRunner.ModelView(Settings.dynamo_dir)), 30);
                case "app_background":
                    // Revit's own background colour (Options > Graphics), e.g. white for figure exports; returns the old one.
                    var bgR = (byte)root.GetProperty("r").GetInt32(); var bgG = (byte)root.GetProperty("g").GetInt32(); var bgB = (byte)root.GetProperty("b").GetInt32();
                    return Wait(Enqueue("app background", app =>
                    {
                        var old = app.Application.BackgroundColor;
                        app.Application.BackgroundColor = new Color(bgR, bgG, bgB);
                        return (object)new { status = "set", old = new[] { (int)old.Red, (int)old.Green, (int)old.Blue } };
                    }), 30);
                case "line_figure":
                    // Thesis figure: a new isometric 3D view, hidden-line, white background, no crop box, oriented from a
                    // compass direction at the whole model, exported as a high-resolution PNG. Changes no element.
                    var lfName = root.GetProperty("name").GetString();
                    var lfPath = root.GetProperty("path").GetString();
                    var lfPx = root.TryGetProperty("pixels", out var lfp) ? lfp.GetInt32() : 3200;
                    var lfDx = root.TryGetProperty("dx", out var ldx) ? ldx.GetDouble() : -1.0;
                    var lfDy = root.TryGetProperty("dy", out var ldy) ? ldy.GetDouble() : 1.0;
                    var lfDz = root.TryGetProperty("dz", out var ldz) ? ldz.GetDouble() : -0.7;
                    return Wait(Enqueue("line figure", app =>
                    {
                        var doc = app.ActiveUIDocument.Document;
                        BoundingBoxXYZ box = null;
                        foreach (var e in new FilteredElementCollector(doc).WhereElementIsNotElementType().OfClass(typeof(Wall)))
                        {
                            var b = e.get_BoundingBox(null); if (b == null) continue;
                            if (box == null) box = new BoundingBoxXYZ { Min = b.Min, Max = b.Max };
                            else { box.Min = new XYZ(Math.Min(box.Min.X, b.Min.X), Math.Min(box.Min.Y, b.Min.Y), Math.Min(box.Min.Z, b.Min.Z)); box.Max = new XYZ(Math.Max(box.Max.X, b.Max.X), Math.Max(box.Max.Y, b.Max.Y), Math.Max(box.Max.Z, b.Max.Z)); }
                        }
                        if (box == null) return new { status = "no_walls" };
                        View3D v3;
                        using (var t = new Transaction(doc, "BIM-MAS: line figure view"))
                        {
                            t.Start();
                            var vft = new FilteredElementCollector(doc).OfClass(typeof(ViewFamilyType)).Cast<ViewFamilyType>().First(x => x.ViewFamily == ViewFamily.ThreeDimensional);
                            v3 = new FilteredElementCollector(doc).OfClass(typeof(View3D)).Cast<View3D>().FirstOrDefault(v => !v.IsTemplate && v.Name == lfName) ?? View3D.CreateIsometric(doc, vft.Id);
                            if (v3.Name != lfName) v3.Name = lfName;
                            if (v3.ViewTemplateId != ElementId.InvalidElementId) v3.ViewTemplateId = ElementId.InvalidElementId;
                            var center = (box.Min + box.Max) / 2; var forward = new XYZ(lfDx, lfDy, lfDz).Normalize();
                            var eye = center - forward * (box.Max - box.Min).GetLength() * 2;
                            var up = forward.CrossProduct(XYZ.BasisZ).CrossProduct(forward).Normalize();
                            if (v3.IsLocked) v3.Unlock();
                            v3.SetOrientation(new ViewOrientation3D(eye, up, forward));
                            v3.DisplayStyle = DisplayStyle.HLR;
                            v3.CropBoxActive = false; v3.CropBoxVisible = false; v3.IsSectionBoxActive = false;
                            try { v3.SetBackground(ViewDisplayBackground.CreateGradient(new Color(255, 255, 255), new Color(255, 255, 255), new Color(255, 255, 255))); } catch (Exception) { }
                            foreach (var cat in new[] { BuiltInCategory.OST_Levels, BuiltInCategory.OST_Grids, BuiltInCategory.OST_Dimensions, BuiltInCategory.OST_SectionBox, BuiltInCategory.OST_Cameras })
                            { try { v3.SetCategoryHidden(new ElementId(cat), true); } catch (Exception) { } }
                            t.Commit();
                        }
                        app.ActiveUIDocument.Selection.SetElementIds(new List<ElementId>());
                        Directory.CreateDirectory(Path.GetDirectoryName(lfPath));
                        var options = new ImageExportOptions
                        {
                            ExportRange = ExportRange.SetOfViews, FilePath = Path.Combine(Path.GetDirectoryName(lfPath), Path.GetFileNameWithoutExtension(lfPath)),
                            HLRandWFViewsFileType = ImageFileType.PNG, ShadowViewsFileType = ImageFileType.PNG, ImageResolution = ImageResolution.DPI_600,
                            ZoomType = ZoomFitType.FitToPage, PixelSize = lfPx, FitDirection = FitDirectionType.Horizontal
                        };
                        options.SetViewsAndSheets(new List<ElementId> { v3.Id });
                        doc.ExportImage(options);
                        var written = Directory.GetFiles(Path.GetDirectoryName(lfPath), Path.GetFileNameWithoutExtension(lfPath) + "*.png").OrderByDescending(File.GetLastWriteTime).FirstOrDefault();
                        if (written != null && !string.Equals(written, lfPath, StringComparison.OrdinalIgnoreCase)) { File.Copy(written, lfPath, true); File.Delete(written); }
                        return (object)new { status = "exported", name = lfName, path = lfPath };
                    }), 300);
                case "orient_view":
                    // Point a 3D view from a compass direction (e.g. south-west) at the whole model (changes no element).
                    var ovName = root.GetProperty("name").GetString();
                    var ovDx = root.TryGetProperty("dx", out var odx) ? odx.GetDouble() : 1.0;
                    var ovDy = root.TryGetProperty("dy", out var ody) ? ody.GetDouble() : 1.0;
                    var ovDz = root.TryGetProperty("dz", out var odz) ? odz.GetDouble() : -0.7;
                    return Wait(Enqueue("orient view", app =>
                    {
                        var doc = app.ActiveUIDocument.Document;
                        var v3 = new FilteredElementCollector(doc).OfClass(typeof(View3D)).Cast<View3D>().FirstOrDefault(v => !v.IsTemplate && v.Name == ovName);
                        if (v3 == null) return new { status = "not_found", name = ovName };
                        BoundingBoxXYZ box = null;
                        foreach (var e in new FilteredElementCollector(doc).WhereElementIsNotElementType().OfClass(typeof(Wall)))
                        {
                            var b = e.get_BoundingBox(null); if (b == null) continue;
                            if (box == null) box = new BoundingBoxXYZ { Min = b.Min, Max = b.Max };
                            else { box.Min = new XYZ(Math.Min(box.Min.X, b.Min.X), Math.Min(box.Min.Y, b.Min.Y), Math.Min(box.Min.Z, b.Min.Z)); box.Max = new XYZ(Math.Max(box.Max.X, b.Max.X), Math.Max(box.Max.Y, b.Max.Y), Math.Max(box.Max.Z, b.Max.Z)); }
                        }
                        if (box == null) return new { status = "no_walls" };
                        var center = (box.Min + box.Max) / 2; var forward = new XYZ(ovDx, ovDy, ovDz).Normalize();
                        var eye = center - forward * (box.Max - box.Min).GetLength() * 2;
                        var up = forward.CrossProduct(XYZ.BasisZ).CrossProduct(forward).Normalize();
                        using (var t = new Transaction(doc, "BIM-MAS: orient view")) { t.Start(); if (v3.IsLocked) v3.Unlock(); v3.SetOrientation(new ViewOrientation3D(eye, up, forward)); if (root.TryGetProperty("flat", out var ofl) && ofl.GetBoolean()) v3.DisplayStyle = DisplayStyle.FlatColors; t.Commit(); }
                        app.ActiveUIDocument.Selection.SetElementIds(new List<ElementId>());  // no selection highlight in exports
                        return (object)new { status = "oriented", name = ovName };
                    }), 60);
                case "activate_view":
                    // Show a view by name in the Revit window (changes nothing in the model).
                    var avName = root.GetProperty("name").GetString();
                    return Wait(Enqueue("activate view", app =>
                    {
                        var uidoc = app.ActiveUIDocument;
                        var view = new FilteredElementCollector(uidoc.Document).OfClass(typeof(View)).Cast<View>()
                            .FirstOrDefault(v => !v.IsTemplate && v.Name == avName);
                        if (view == null) return new { status = "not_found", name = avName };
                        uidoc.ActiveView = view;
                        return (object)new { status = "active", name = avName };
                    }), 60);
                case "constrain_wall_tops":
                    // Walls with an unconnected top get a top constraint to the nearest level at or above their
                    // top, with the top offset that keeps the same height (geometry unchanged), then save.
                    return Wait(Enqueue("constrain wall tops", app => ConstrainWallTops(app)), 300);
                case "show_elements":
                    var uids = root.TryGetProperty("unique_ids", out var u) && u.ValueKind == JsonValueKind.Array
                        ? u.EnumerateArray().Select(x => x.GetString()).Where(x => !string.IsNullOrWhiteSpace(x)).Take(200).ToList()
                        : new List<string>();
                    if (uids.Count == 0) return new { status = "error", message = "unique_ids required" };
                    return Wait(Enqueue("show elements", app => ShowElements(app, uids)), 30);
                case "dynamo_figure":
                    // Figure view of the open MAS graph: background 3D preview off, zoom to fit.
                    double Num(string key) => root.TryGetProperty(key, out var n) && n.ValueKind == JsonValueKind.Number ? n.GetDouble() : 0;
                    var (fz, fx, fy) = (Num("zoom"), Num("x"), Num("y"));
                    return Wait(Enqueue("dynamo figure", app => DynamoRunner.FigureView(Settings.dynamo_dir, fz, fx, fy)), 30);
                case "connect":
                    return Wait(Enqueue("connect", app => Connect(app, null, true)), 300);
                case "configure":
                    // Point this Revit session at another installed copy (test runs, upgrades).
                    if (string.IsNullOrWhiteSpace(path) || !Directory.Exists(path))
                        return new { status = "error", message = "App root not found: " + path };
                    Settings.app_root = path;
                    lock (_pendingDocuments) { _connectedDocuments.Clear(); _pendingDocuments.Clear(); }
                    Log.Write("configured app_root=" + path);
                    return new { status = "configured", app_root = path };
                case "close_others":
                    return Wait(Enqueue("close others", app =>
                    {
                        var active = app.ActiveUIDocument?.Document;
                        var closed = new List<string>();
                        foreach (Document document in app.Application.Documents.Cast<Document>().ToList())
                        {
                            if (active != null && document.Equals(active)) continue;
                            if (document.IsLinked) continue;
                            closed.Add(document.Title);
                            document.Close(false);
                        }
                        return new { status = "closed", documents = closed };
                    }), 120);
                case "open":
                    if (string.IsNullOrWhiteSpace(path) || !File.Exists(path))
                        return new { status = "error", message = "Revit project file not found: " + path };
                    return Wait(Enqueue("open " + path, app =>
                    {
                        // Already open in this session: activate it and connect it again (MAS asks this
                        // when its Revit client dropped, e.g. after Dynamo was closed or restarted).
                        var open = app.Application.Documents.Cast<Document>().FirstOrDefault(d => IsProject(d) &&
                            string.Equals(d.PathName, path, StringComparison.OrdinalIgnoreCase));
                        var opened = app.OpenAndActivateDocument(path);
                        if (open == null) return new { status = "opened", document = opened.Document.Title };
                        ForgetConnection(opened.Document);
                        var again = Connect(app, null, true);
                        return new { status = "reconnected", document = opened.Document.Title, connect = again };
                    }), 600);
                case "new":
                    if (string.IsNullOrWhiteSpace(path))
                        return new { status = "error", message = "A target .rvt path is required." };
                    var template = root.TryGetProperty("template", out var t) ? t.GetString() : null;
                    return Wait(Enqueue("new " + path, app => CreateProject(app, path, template)), 600);
                case "create_sample":
                    // Synthetic sample for the public release: a new project with the listed MAS library
                    // materials and, when the spec has a wall type, four walls of that type; saved to "out".
                    if (string.IsNullOrWhiteSpace(path) || !File.Exists(path))
                        return new { status = "error", message = "Sample spec not found: " + path };
                    var sampleOut = root.TryGetProperty("out", out var so) ? so.GetString() : null;
                    return Wait(Enqueue("create sample", app => SampleBuilder.Create(app, path, sampleOut)), 600);
                case "material_payloads":
                    // Library materials with their MAS payload and visible metadata (for version sync).
                    return Wait(Enqueue("material payloads", app => MaterialPayloads(app.ActiveUIDocument?.Document)), 300);
                case "apply_material_updates":
                    // Apply a prepared list of material successors (name, metadata, payload) and save.
                    if (string.IsNullOrWhiteSpace(path) || !File.Exists(path))
                        return new { status = "error", message = "Update file not found: " + path };
                    return Wait(Enqueue("apply material updates", app => ApplyMaterialUpdates(app.ActiveUIDocument?.Document, path)), 600);
                case "find_parameters":
                    // Distinct text values of parameters whose name contains the given text (instances and types).
                    var needle = root.TryGetProperty("name_contains", out var nc) ? nc.GetString() : "";
                    return Wait(Enqueue("find parameters", app => FindParameters(app.ActiveUIDocument?.Document, needle)), 300);
                case "replace_parameter_text":
                    var pname = root.GetProperty("parameter").GetString();
                    var oldText = root.GetProperty("old").GetString();
                    var newText = root.GetProperty("new").GetString();
                    var saveDoc = root.TryGetProperty("save", out var sv) && sv.GetBoolean();
                    return Wait(Enqueue("replace parameter text", app =>
                        ReplaceParameterText(app.ActiveUIDocument?.Document, pname, oldText, newText, saveDoc)), 600);
                case "wall_layers":
                    return Wait(Enqueue("wall layers", app => WallLayers(app.ActiveUIDocument?.Document)), 120);
                case "set_layer_material":
                    // Same committed edit a user makes in Edit Type > Structure: swap one layer's material.
                    var typeId = root.TryGetProperty("type_unique_id", out var ti) ? ti.GetString() : null;
                    var layerIndex = root.TryGetProperty("layer_index", out var li) ? li.GetInt32() : -1;
                    var materialId = root.TryGetProperty("material_unique_id", out var mi) ? mi.GetString() : null;
                    return Wait(Enqueue("set layer material", app =>
                        SetLayerMaterial(app.ActiveUIDocument?.Document, typeId, layerIndex, materialId)), 120);
                case "host_inventory":
                    // Every used layered type (walls, floors, roofs, ...) and family type with material
                    // parameters, their layers, instances (with level) and the document's materials.
                    return Wait(Enqueue("host inventory", app => HostInventory(app.ActiveUIDocument?.Document)), 300);
                case "export_view_image":
                    // Record the model as Revit shows it: a 3D view exported as PNG (shaded, given size).
                    var viewName = root.TryGetProperty("view", out var vn) ? vn.GetString() : null;
                    var pixels = root.TryGetProperty("pixels", out var px) && px.ValueKind == JsonValueKind.Number ? px.GetInt32() : 2400;
                    return Wait(Enqueue("export view image", app => ExportViewImage(app.ActiveUIDocument?.Document, viewName, path, pixels)), 300);
                case "color_elements":
                    // Heat map in Revit: a separate shaded 3D view where each listed element gets its MAS colour
                    // (solid surface fill), exported as PNG. Only a view is added; nothing is saved.
                    if (string.IsNullOrWhiteSpace(path) || !File.Exists(path))
                        return new { status = "error", message = "Colour file not found: " + path };
                    return Wait(Enqueue("color elements", app => ColorElements(app.ActiveUIDocument?.Document, path)), 600);
                case "apply_variants":
                    // Material variants from a prepared file: duplicate a type, swap layer / parameter
                    // materials (thickness unchanged) and move the listed instances to the new type.
                    if (string.IsNullOrWhiteSpace(path) || !File.Exists(path))
                        return new { status = "error", message = "Variant file not found: " + path };
                    return Wait(Enqueue("apply variants", app => ApplyVariants(app.ActiveUIDocument?.Document, path)), 600);
                case "writeback_check":
                case "writeback_apply":
                case "writeback_restore":
                    // Optimization write-back (Writeback.cs): check, apply in one transaction, restore.
                    return Writeback(action, root);
                default:
                    return new { status = "error", message = "Unknown action: " + action };
            }
        }

        private static Type PayloadStorage()
        {
            var dll = Path.Combine(Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location), "COL.OfflineRevit218.NativePayload.R6.dll");
            var assembly = AppDomain.CurrentDomain.GetAssemblies().FirstOrDefault(item => item.GetName().Name == "COL.OfflineRevit218.NativePayload.R6")
                           ?? Assembly.LoadFrom(dll);
            return assembly.GetType("COL.OfflineRevit218.R6.StringPayloadStorage", true);
        }

        private static string ParameterText(Element element, BuiltInParameter id) => element.get_Parameter(id)?.AsString() ?? "";

        private static object MaterialPayloads(Document document)
        {
            if (!IsProject(document)) return new { status = "no_active_project" };
            var storage = PayloadStorage();
            var read = storage.GetMethod("ReadPayload");
            var rows = new List<object>();
            foreach (var material in new FilteredElementCollector(document).OfClass(typeof(Material)).Cast<Material>())
            {
                var raw = read.Invoke(null, new object[] { material })?.ToString();
                if (raw == null) continue;
                rows.Add(new
                {
                    unique_id = material.UniqueId, name = material.Name, payload = raw,
                    description = ParameterText(material, BuiltInParameter.ALL_MODEL_DESCRIPTION),
                    comments = ParameterText(material, BuiltInParameter.ALL_MODEL_INSTANCE_COMMENTS),
                    url = ParameterText(material, BuiltInParameter.ALL_MODEL_URL)
                });
            }
            return new { status = "ok", document = document.Title, path = document.PathName, materials = rows };
        }

        private static object ApplyMaterialUpdates(Document document, string updatePath)
        {
            if (!IsProject(document)) return new { status = "no_active_project" };
            using var json = JsonDocument.Parse(File.ReadAllText(updatePath));
            var write = PayloadStorage().GetMethod("WritePayload");
            var changed = new List<string>();
            using (var transaction = new Transaction(document, "BIM-MAS: material record successors"))
            {
                transaction.Start();
                foreach (var row in json.RootElement.GetProperty("materials").EnumerateArray())
                {
                    var material = document.GetElement(row.GetProperty("unique_id").GetString()) as Material
                                   ?? throw new InvalidOperationException("Material not found: " + row.GetProperty("unique_id").GetString());
                    material.Name = row.GetProperty("name").GetString();
                    foreach (var (key, id) in new[] { ("description", BuiltInParameter.ALL_MODEL_DESCRIPTION),
                                                      ("comments", BuiltInParameter.ALL_MODEL_INSTANCE_COMMENTS),
                                                      ("url", BuiltInParameter.ALL_MODEL_URL) })
                    {
                        var value = row.GetProperty(key).GetString() ?? "";
                        var parameter = material.get_Parameter(id);
                        if (parameter == null || parameter.IsReadOnly) throw new InvalidOperationException(key + " not writable");
                        if ((parameter.AsString() ?? "") != value && !parameter.Set(value)) throw new InvalidOperationException(key + " write failed");
                    }
                    write.Invoke(null, new object[] { material, row.GetProperty("payload").GetString() });
                    changed.Add(material.Name);
                }
                if (transaction.Commit() != TransactionStatus.Committed) throw new InvalidOperationException("Transaction failed");
            }
            if (json.RootElement.TryGetProperty("save", out var save) && save.GetBoolean() && !string.IsNullOrEmpty(document.PathName))
                document.Save();
            Log.Write($"material successors applied: {changed.Count} in {document.Title}");
            return new { status = "applied", count = changed.Count, materials = changed };
        }

        private static IEnumerable<Element> AllElements(Document document) =>
            new FilteredElementCollector(document).WhereElementIsNotElementType().ToElements()
                .Concat(new FilteredElementCollector(document).WhereElementIsElementType().ToElements());

        private static object FindParameters(Document document, string needle)
        {
            if (!IsProject(document)) return new { status = "no_active_project" };
            var counts = new Dictionary<string, int>();
            foreach (var element in AllElements(document))
                foreach (Parameter parameter in element.Parameters)
                {
                    var name = parameter.Definition?.Name ?? "";
                    if (parameter.StorageType != StorageType.String || name.IndexOf(needle ?? "", StringComparison.OrdinalIgnoreCase) < 0) continue;
                    var key = name + " = " + (parameter.AsString() ?? "");
                    counts[key] = counts.TryGetValue(key, out var n) ? n + 1 : 1;
                }
            return new { status = "ok", values = counts.OrderBy(item => item.Key).Select(item => new { value = item.Key, count = item.Value }).ToList() };
        }

        private static object ReplaceParameterText(Document document, string name, string oldText, string newText, bool save)
        {
            if (!IsProject(document)) return new { status = "no_active_project" };
            var changed = 0;
            using (var transaction = new Transaction(document, "BIM-MAS: parameter value sync"))
            {
                transaction.Start();
                foreach (var element in AllElements(document))
                    foreach (Parameter parameter in element.Parameters)
                    {
                        if (parameter.Definition?.Name != name || parameter.StorageType != StorageType.String || parameter.IsReadOnly) continue;
                        if ((parameter.AsString() ?? "") != oldText) continue;
                        if (!parameter.Set(newText)) throw new InvalidOperationException("Parameter write failed on " + element.Id);
                        changed++;
                    }
                if (transaction.Commit() != TransactionStatus.Committed) throw new InvalidOperationException("Transaction failed");
            }
            if (save && !string.IsNullOrEmpty(document.PathName)) document.Save();
            Log.Write($"parameter {name}: {changed} values '{oldText}' -> '{newText}'");
            return new { status = "replaced", count = changed };
        }

        private static IEnumerable<Parameter> MaterialParameters(Element element) =>
            element.Parameters.Cast<Parameter>().Where(p => p.StorageType == StorageType.ElementId && !p.IsReadOnly
                && p.Definition?.GetDataType() == SpecTypeId.Reference.Material);

        private static object HostInventory(Document document)
        {
            if (!IsProject(document)) return new { status = "no_active_project" };
            var instances = new FilteredElementCollector(document).WhereElementIsNotElementType()
                .Where(e => e.Category != null && e.GetTypeId() != ElementId.InvalidElementId).ToList();
            object Instance(Element e)
            {
                var box = e.get_BoundingBox(null);
                var level = document.GetElement(e.LevelId) as Level;
                return new { unique_id = e.UniqueId, level = level?.Name,
                    center = box == null ? null : new[] { (box.Min.X + box.Max.X) * 152.4, (box.Min.Y + box.Max.Y) * 152.4, (box.Min.Z + box.Max.Z) * 152.4 } };
            }
            var types = instances.GroupBy(e => e.GetTypeId()).Select(g =>
            {
                var type = document.GetElement(g.Key) as ElementType;
                if (type == null) return null;
                var structure = (type as HostObjAttributes)?.GetCompoundStructure();
                var layers = structure?.GetLayers().Select((layer, index) => new
                {
                    index, function = layer.Function.ToString(), width_mm = Math.Round(layer.Width * 304.8, 3),
                    material = (document.GetElement(layer.MaterialId) as Material)?.Name
                }).ToList();
                var parameters = MaterialParameters(type).Select(p => new
                {
                    name = p.Definition.Name, material = (document.GetElement(p.AsElementId()) as Material)?.Name
                }).ToList();
                if ((layers == null || layers.Count == 0) && parameters.Count == 0) return null;
                return new { name = type.Name, family = type.FamilyName, category = type.Category?.Name, unique_id = type.UniqueId,
                    layers, parameters, instances = g.Select(Instance).ToList() };
            }).Where(x => x != null).ToList();
            var materials = new FilteredElementCollector(document).OfClass(typeof(Material)).Cast<Material>()
                .Select(m => new { name = m.Name, unique_id = m.UniqueId }).ToList();
            return new { status = "ok", document = document.Title, types, materials };
        }

        private static object ExportViewImage(Document document, string viewName, string path, int pixels)
        {
            if (!IsProject(document)) return new { status = "no_active_project" };
            if (string.IsNullOrWhiteSpace(path)) return new { status = "error", message = "A target .png path is required." };
            var views = new FilteredElementCollector(document).OfClass(typeof(View3D)).Cast<View3D>().Where(v => !v.IsTemplate).ToList();
            var view = views.FirstOrDefault(v => v.Name == viewName) ?? views.FirstOrDefault(v => v.Name == "{3D}") ?? views.FirstOrDefault();
            if (view == null) return new { status = "error", message = "No 3D view in the document." };
            Directory.CreateDirectory(Path.GetDirectoryName(path));
            var options = new ImageExportOptions
            {
                ExportRange = ExportRange.SetOfViews, FilePath = Path.Combine(Path.GetDirectoryName(path), Path.GetFileNameWithoutExtension(path)),
                HLRandWFViewsFileType = ImageFileType.PNG, ShadowViewsFileType = ImageFileType.PNG, ImageResolution = ImageResolution.DPI_150,
                ZoomType = ZoomFitType.FitToPage, PixelSize = pixels, FitDirection = FitDirectionType.Horizontal
            };
            options.SetViewsAndSheets(new List<ElementId> { view.Id });
            document.ExportImage(options);
            var written = Directory.GetFiles(Path.GetDirectoryName(path), Path.GetFileNameWithoutExtension(path) + "*.png")
                .OrderByDescending(File.GetLastWriteTime).FirstOrDefault();
            if (written != null && !string.Equals(written, path, StringComparison.OrdinalIgnoreCase)) { File.Copy(written, path, true); File.Delete(written); }
            return new { status = "exported", view = view.Name, path };
        }

        private static object ColorElements(Document document, string path)
        {
            if (!IsProject(document)) return new { status = "no_active_project" };
            using var spec = JsonDocument.Parse(File.ReadAllText(path));
            var root = spec.RootElement;
            var viewName = root.TryGetProperty("view_name", out var vn) ? vn.GetString() : "MAS heat map";
            var solid = new FilteredElementCollector(document).OfClass(typeof(FillPatternElement)).Cast<FillPatternElement>()
                .FirstOrDefault(f => f.GetFillPattern().IsSolidFill);
            View3D view;
            var colored = 0;
            using (var transaction = new Transaction(document, "BIM-MAS: heat map view"))
            {
                transaction.Start();
                view = new FilteredElementCollector(document).OfClass(typeof(View3D)).Cast<View3D>().FirstOrDefault(v => !v.IsTemplate && v.Name == viewName);
                if (view == null)
                {
                    var family = new FilteredElementCollector(document).OfClass(typeof(ViewFamilyType)).Cast<ViewFamilyType>()
                        .First(t => t.ViewFamily == ViewFamily.ThreeDimensional);
                    view = View3D.CreateIsometric(document, family.Id);
                    view.Name = viewName;
                }
                if (root.TryGetProperty("eye", out var eye) && root.TryGetProperty("forward", out var fw))
                {
                    XYZ V(JsonElement a) => new XYZ(a[0].GetDouble(), a[1].GetDouble(), a[2].GetDouble());
                    var f = V(fw).Normalize(); var up = XYZ.BasisZ.CrossProduct(f).CrossProduct(f).Negate().Normalize();
                    view.SetOrientation(new ViewOrientation3D(V(eye), up, f));
                }
                view.DisplayStyle = DisplayStyle.ShadingWithEdges;
                view.AreAnnotationCategoriesHidden = true;  // no levels, grids or tags over the heat map
                view.DetailLevel = ViewDetailLevel.Fine;
                var transparency = root.TryGetProperty("transparency", out var tr) && tr.ValueKind == JsonValueKind.Number ? Math.Clamp(tr.GetInt32(), 0, 100) : 0;
                foreach (var item in root.GetProperty("colors").EnumerateObject())
                {
                    var element = document.GetElement(item.Name);
                    if (element == null) continue;
                    var hex = item.Value.GetString().TrimStart('#');
                    var color = new Color(Convert.ToByte(hex.Substring(0, 2), 16), Convert.ToByte(hex.Substring(2, 2), 16), Convert.ToByte(hex.Substring(4, 2), 16));
                    var o = new OverrideGraphicSettings().SetSurfaceForegroundPatternColor(color).SetSurfaceTransparency(transparency);
                    if (solid != null) o.SetSurfaceForegroundPatternId(solid.Id);
                    view.SetElementOverrides(element.Id, o);
                    colored++;
                }
                if (root.TryGetProperty("hide_uncolored", out var hu) && hu.GetBoolean())
                {
                    var keep = root.GetProperty("colors").EnumerateObject().Select(x => document.GetElement(x.Name)?.Id).Where(x => x != null).ToHashSet();
                    var hide = new FilteredElementCollector(document, view.Id).WhereElementIsNotElementType()
                        .Where(e => e.Category != null && e.Category.CategoryType == CategoryType.Model && !keep.Contains(e.Id) && e.CanBeHidden(view)).Select(e => e.Id).ToList();
                    if (hide.Count > 0) view.HideElements(hide);
                }
                transaction.Commit();
            }
            object exported = null;
            if (root.TryGetProperty("export_path", out var ep))
                exported = ExportViewImage(document, view.Name, ep.GetString(), root.TryGetProperty("pixels", out var px) ? px.GetInt32() : 2400);
            return new { status = "colored", view = view.Name, colored, exported };
        }

        private static object ApplyVariants(Document document, string path)
        {
            if (!IsProject(document)) return new { status = "no_active_project" };
            using var spec = JsonDocument.Parse(File.ReadAllText(path));
            var materials = new FilteredElementCollector(document).OfClass(typeof(Material)).Cast<Material>()
                .GroupBy(m => m.Name).ToDictionary(g => g.Key, g => g.First().Id);
            ElementId MaterialId(string name) => materials.TryGetValue(name, out var id) ? id
                : throw new InvalidOperationException("Material not in document: " + name);
            var done = new List<object>();
            using (var transaction = new Transaction(document, "BIM-MAS: material variants"))
            {
                transaction.Start();
                foreach (var v in spec.RootElement.GetProperty("variants").EnumerateArray())
                {
                    var source = document.GetElement(v.GetProperty("source_type").GetString()) as ElementType
                        ?? throw new InvalidOperationException("Type not found: " + v.GetProperty("source_type").GetString());
                    var name = v.GetProperty("name").GetString();
                    var existing = new FilteredElementCollector(document).OfClass(source.GetType()).Cast<ElementType>()
                        .FirstOrDefault(t => t.Name == name && t.Category?.Id == source.Category?.Id);
                    var type = existing ?? document.GetElement(source.Duplicate(name).Id) as ElementType;
                    if (v.TryGetProperty("layers", out var layers) && type is HostObjAttributes host)
                    {
                        var structure = host.GetCompoundStructure();
                        foreach (var layer in layers.EnumerateArray())
                            structure.SetMaterialId(layer.GetProperty("index").GetInt32(), MaterialId(layer.GetProperty("material").GetString()));
                        host.SetCompoundStructure(structure);
                    }
                    if (v.TryGetProperty("parameters", out var parameters))
                        foreach (var p in parameters.EnumerateArray())
                        {
                            var parameter = type.LookupParameter(p.GetProperty("name").GetString())
                                ?? throw new InvalidOperationException("Parameter not found: " + p.GetProperty("name").GetString());
                            parameter.Set(MaterialId(p.GetProperty("material").GetString()));
                        }
                    var moved = 0;
                    if (v.TryGetProperty("instances", out var ids))
                        foreach (var uid in ids.EnumerateArray())
                        {
                            var element = document.GetElement(uid.GetString());
                            if (element != null && element.GetTypeId() != type.Id) { element.ChangeTypeId(type.Id); moved++; }
                        }
                    done.Add(new { type = type.Name, unique_id = type.UniqueId, moved });
                }
                if (transaction.Commit() != TransactionStatus.Committed) throw new InvalidOperationException("Transaction failed");
            }
            var save = spec.RootElement.TryGetProperty("save", out var s) && s.GetBoolean();
            if (save && !string.IsNullOrEmpty(document.PathName)) document.Save();
            Log.Write($"material variants: {done.Count} types from {path}");
            return new { status = "applied", variants = done, saved = save };
        }

        private static object WallLayers(Document document)
        {
            if (!IsProject(document)) return new { status = "no_active_project" };
            var used = new FilteredElementCollector(document).OfClass(typeof(Wall)).Cast<Wall>()
                .Select(wall => wall.GetTypeId()).ToHashSet();
            var types = new FilteredElementCollector(document).OfClass(typeof(WallType)).Cast<WallType>()
                .Where(type => used.Contains(type.Id))
                .Select(type =>
                {
                    var structure = type.GetCompoundStructure();
                    var layers = structure == null ? new List<object>() : structure.GetLayers().Select((layer, index) =>
                    {
                        var material = document.GetElement(layer.MaterialId) as Material;
                        return (object)new { index, function = layer.Function.ToString(), material = material?.Name, material_unique_id = material?.UniqueId };
                    }).ToList();
                    return new { name = type.Name, unique_id = type.UniqueId, layers };
                }).ToList();
            var materials = new FilteredElementCollector(document).OfClass(typeof(Material)).Cast<Material>()
                .Select(material => new { name = material.Name, unique_id = material.UniqueId }).ToList();
            return new { status = "ok", document = document.Title, wall_types = types, materials };
        }

        private static object SetLayerMaterial(Document document, string typeUniqueId, int layerIndex, string materialUniqueId)
        {
            if (!IsProject(document)) return new { status = "no_active_project" };
            var type = document.GetElement(typeUniqueId ?? "") as HostObjAttributes;
            var material = document.GetElement(materialUniqueId ?? "") as Material;
            if (type == null || material == null) return new { status = "error", message = "Type or material not found." };
            var structure = type.GetCompoundStructure();
            if (structure == null || layerIndex < 0 || layerIndex >= structure.LayerCount)
                return new { status = "error", message = "Layer not found." };
            var before = (document.GetElement(structure.GetMaterialId(layerIndex)) as Material)?.Name;
            using (var transaction = new Transaction(document, "BIM-MAS Live Link: change layer material"))
            {
                transaction.Start();
                structure.SetMaterialId(layerIndex, material.Id);
                type.SetCompoundStructure(structure);
                transaction.Commit();
            }
            Log.Write($"layer material {type.Name}[{layerIndex}]: {before} -> {material.Name}");
            return new { status = "changed", type = type.Name, layer_index = layerIndex, before, after = material.Name };
        }

        private static object CreateProject(UIApplication app, string path, string template)
        {
            template = string.IsNullOrWhiteSpace(template) ? app.Application.DefaultProjectTemplate : template;
            if (string.IsNullOrWhiteSpace(template) || !File.Exists(template))
                return new { status = "error", message = "No Revit project template is configured." };
            if (File.Exists(path))
                return new { status = "error", message = "The target file already exists: " + path };
            Directory.CreateDirectory(Path.GetDirectoryName(path));
            var document = app.Application.NewProjectDocument(template);
            document.SaveAs(path, new SaveAsOptions { OverwriteExistingFile = false });
            document.Close(false);
            var opened = app.OpenAndActivateDocument(path);
            return new { status = "created", document = opened.Document.Title, path };
        }

        private static object Wait(Task<object> task, int seconds)
        {
            if (!task.Wait(TimeSpan.FromSeconds(seconds)))
                return new { status = "pending", message = "Revit is busy; the request is still queued." };
            return task.Result;
        }
    }

    [Transaction(TransactionMode.Manual)]
    public sealed class ConnectCommand : IExternalCommand
    {
        public Result Execute(ExternalCommandData commandData, ref string message, ElementSet elements)
        {
            var app = App.Instance;
            if (app == null) return Result.Failed;
            var outcome = app.Connect(commandData.Application, null, true);
            Log.Write("ribbon connect: " + JsonSerializer.Serialize(outcome));
            return Result.Succeeded;
        }
    }

    /// <summary>Runs a Dynamo graph through Dynamo for Revit's journal automation keys (reflection, no build-time dependency).</summary>
    internal static class DynamoRunner
    {
        internal readonly struct Outcome
        {
            public Outcome(bool ok, string message) { Ok = ok; Message = message; }
            public bool Ok { get; }
            public string Message { get; }
        }

        private static Assembly LoadDynamoRevit(string dynamoDir)
        {
            var loaded = AppDomain.CurrentDomain.GetAssemblies()
                .FirstOrDefault(item => item.GetName().Name == "DynamoRevitDS");
            if (loaded != null) return loaded;
            var path = Path.Combine(dynamoDir, "Revit", "DynamoRevitDS.dll");
            return Assembly.LoadFrom(path);
        }

        private static readonly HashSet<string> RanWorkspaces = new HashSet<string>();

        /// <summary>Runs the open MAS graph once per Dynamo workspace. Returns "waiting" until it is open.</summary>
        public static string RunOpenGraph(string graph, string dynamoDir)
        {
            var assembly = LoadDynamoRevit(dynamoDir);
            var dynamoType = assembly.GetType("Dynamo.Applications.DynamoRevit", true);
            var model = dynamoType.GetProperty("RevitDynamoModel", BindingFlags.Public | BindingFlags.Static)?.GetValue(null);
            if (model == null) return "waiting";
            var workspace = model.GetType().GetProperty("CurrentWorkspace")?.GetValue(model);
            if (workspace == null) return "waiting";
            var fileName = workspace.GetType().GetProperty("FileName")?.GetValue(workspace) as string;
            if (string.IsNullOrEmpty(fileName) || !string.Equals(Path.GetFullPath(fileName), Path.GetFullPath(graph), StringComparison.OrdinalIgnoreCase))
                return "waiting";
            // While Dynamo's untrusted-location prompt is open, runs are blocked; wait for the answer.
            var runSettings = workspace.GetType().GetProperty("RunSettings")?.GetValue(workspace);
            var runEnabled = runSettings?.GetType().GetProperty("RunEnabled")?.GetValue(runSettings) as bool?;
            if (runEnabled == false) return "waiting";
            var count = ReadCount(workspace);
            // Use the same command as Dynamo's Run button (the model's Run() alone is not picked
            // up by the scheduler while a Manual-mode graph waits in the UI).
            var viewModel = dynamoType.GetProperty("RevitDynamoViewModel", BindingFlags.Public | BindingFlags.Static)?.GetValue(null);
            var command = FindCommand(viewModel, "RunExpressionCommand") ?? FindCommand(viewModel, "ForceRunExpressionCommand");
            if (command != null && command.CanExecute(null))
            {
                command.Execute(null);
                return "ran:" + count;
            }
            var run = workspace.GetType().GetMethod("Run", Type.EmptyTypes);
            if (run == null) return "no_run_method";
            run.Invoke(workspace, null);
            return "ran:" + count;
        }

        private const string PreviewInputNode = "a5d1c0de5e1e4c7a9f3b6a2e0c4d8f11";
        private static string _previewShown;

        /// <summary>Set the MAS graph's selection input to one element and run only what changed
        /// (the two preview nodes; the MAS entry node keeps its cached result).</summary>
        public static object PreviewSelection(string graph, string dynamoDir, string uniqueId)
        {
            if (string.IsNullOrEmpty(uniqueId) || uniqueId == _previewShown) return new { status = "unchanged" };
            var assembly = LoadDynamoRevit(dynamoDir);
            var dynamoType = assembly.GetType("Dynamo.Applications.DynamoRevit", true);
            var model = dynamoType.GetProperty("RevitDynamoModel", BindingFlags.Public | BindingFlags.Static)?.GetValue(null);
            var workspace = model?.GetType().GetProperty("CurrentWorkspace")?.GetValue(model);
            var fileName = workspace?.GetType().GetProperty("FileName")?.GetValue(workspace) as string;
            if (string.IsNullOrEmpty(fileName) || !string.Equals(Path.GetFullPath(fileName), Path.GetFullPath(graph), StringComparison.OrdinalIgnoreCase))
                return new { status = "graph_not_open" };
            var nodes = (System.Collections.IEnumerable)workspace.GetType().GetProperty("Nodes").GetValue(workspace);
            object node = null;
            foreach (var item in nodes)
                if (item.GetType().GetProperty("GUID")?.GetValue(item)?.ToString().Replace("-", "") == PreviewInputNode) { node = item; break; }
            if (node == null) return new { status = "preview_node_missing" };
            // The commands are nested in Dynamo.Models.DynamoModel (DynamoCore), the base of RevitDynamoModel.
            var coreType = model.GetType();
            while (coreType != null && coreType.FullName != "Dynamo.Models.DynamoModel") coreType = coreType.BaseType;
            if (coreType == null) return new { status = "dynamo_model_type_not_found" };
            var coreAssembly = coreType.Assembly;
            var commandType = coreAssembly.GetType("Dynamo.Models.DynamoModel+UpdateModelValueCommand", true);
            var workspaceGuid = (Guid)workspace.GetType().GetProperty("Guid").GetValue(workspace);
            var nodeGuid = (Guid)node.GetType().GetProperty("GUID").GetValue(node);
            var command = Activator.CreateInstance(commandType, workspaceGuid, nodeGuid, "Code", "\"" + uniqueId + "\";");
            model.GetType().GetMethod("ExecuteCommand", new[] { coreAssembly.GetType("Dynamo.Models.DynamoModel+RecordableCommand", true) })
                .Invoke(model, new[] { command });
            var viewModel = dynamoType.GetProperty("RevitDynamoViewModel", BindingFlags.Public | BindingFlags.Static)?.GetValue(null);
            var run = FindCommand(viewModel, "RunExpressionCommand");
            if (run != null && run.CanExecute(null)) run.Execute(null);
            _previewShown = uniqueId;
            return new { status = "previewed", unique_id = uniqueId };
        }

        /// <summary>Background preview off and zoom to fit, for a clean screenshot of the graph.</summary>
        public static object ModelView(string dynamoDir)
        {
            // Dynamo shows only its 3D background preview of the model: preview on, background navigation on,
            // the node graph panned out of sight, camera fitted to the geometry.
            var assembly = LoadDynamoRevit(dynamoDir);
            var dynamoType = assembly.GetType("Dynamo.Applications.DynamoRevit", true);
            var viewModel = dynamoType.GetProperty("RevitDynamoViewModel", BindingFlags.Public | BindingFlags.Static)?.GetValue(null);
            if (viewModel == null) return new { status = "dynamo_not_open" };
            var done = new List<string>();
            var background = viewModel.GetType().GetProperty("BackgroundPreviewViewModel")?.GetValue(viewModel);
            var active = background?.GetType().GetProperty("Active");
            if (active != null && active.CanWrite) { active.SetValue(background, true); done.Add("background_preview_on"); }
            var space = viewModel.GetType().GetProperty("CurrentSpaceViewModel")?.GetValue(viewModel);
            foreach (var target in new[] { space, space?.GetType().GetProperty("Model")?.GetValue(space) })
            {
                if (target == null) continue;
                foreach (var (name, value) in new[] { ("X", -200000.0), ("Y", -200000.0) })
                {
                    var prop = target.GetType().GetProperty(name);
                    if (prop != null && prop.CanWrite) { prop.SetValue(target, Convert.ChangeType(value, prop.PropertyType)); done.Add(target.GetType().Name + "." + name); }
                }
            }
            var navigate = viewModel.GetType().GetProperty("CanNavigateBackground");
            if (navigate != null && navigate.CanWrite) { navigate.SetValue(viewModel, true); done.Add("navigate_background"); }
            foreach (var name in new[] { "FitViewCommand", "ZoomToFitViewCommand" })
            {
                var command = FindCommand(viewModel, name);
                if (command != null && command.CanExecute(null)) { command.Execute(null); done.Add(name); break; }
            }
            return new { status = "ok", done };
        }

        public static object FigureView(string dynamoDir, double zoom = 0, double x = 0, double y = 0)
        {
            var assembly = LoadDynamoRevit(dynamoDir);
            var dynamoType = assembly.GetType("Dynamo.Applications.DynamoRevit", true);
            var viewModel = dynamoType.GetProperty("RevitDynamoViewModel", BindingFlags.Public | BindingFlags.Static)?.GetValue(null);
            if (viewModel == null) return new { status = "dynamo_not_open" };
            var done = new List<string>();
            var background = viewModel.GetType().GetProperty("BackgroundPreviewViewModel")?.GetValue(viewModel);
            var active = background?.GetType().GetProperty("Active");
            if (active != null && active.CanWrite) { active.SetValue(background, false); done.Add("background_preview_off"); }
            if (zoom > 0)
            {
                // Explicit camera (canvas units): screen = canvas * zoom + (x, y).
                var space = viewModel.GetType().GetProperty("CurrentSpaceViewModel")?.GetValue(viewModel);
                foreach (var target in new[] { space, space?.GetType().GetProperty("Model")?.GetValue(space) })
                {
                    if (target == null) continue;
                    foreach (var (name, value) in new[] { ("Zoom", zoom), ("X", x), ("Y", y) })
                    {
                        var prop = target.GetType().GetProperty(name);
                        if (prop != null && prop.CanWrite) { prop.SetValue(target, Convert.ChangeType(value, prop.PropertyType)); done.Add(target.GetType().Name + "." + name); }
                    }
                }
                return new { status = "ok", done };
            }
            foreach (var name in new[] { "FitViewCommand", "ZoomToFitViewCommand" })
            {
                var command = FindCommand(viewModel, name);
                if (command != null && command.CanExecute(null)) { command.Execute(null); done.Add(name); break; }
            }
            return new { status = "ok", done };
        }

        /// <summary>Close Dynamo (for a hot switch to another document). The MAS graph is only read, so its
        /// unsaved flag is cleared first to avoid the save prompt. Returns closed, not_open or a reason.</summary>
        public static string Close(string dynamoDir)
        {
            var assembly = LoadDynamoRevit(dynamoDir);
            var dynamoType = assembly.GetType("Dynamo.Applications.DynamoRevit", true);
            var model = dynamoType.GetProperty("RevitDynamoModel", BindingFlags.Public | BindingFlags.Static)?.GetValue(null);
            var viewModel = dynamoType.GetProperty("RevitDynamoViewModel", BindingFlags.Public | BindingFlags.Static)?.GetValue(null);
            if (model == null && viewModel == null) return "not_open";
            foreach (var space in (model?.GetType().GetProperty("Workspaces")?.GetValue(model) as System.Collections.IEnumerable) ?? Array.Empty<object>())
            {
                var flag = space.GetType().GetProperty("HasUnsavedChanges");
                if (flag != null && flag.CanWrite) flag.SetValue(space, false);
            }
            var exit = FindCommand(viewModel, "ExitCommand");
            if (exit != null && exit.CanExecute(null)) { exit.Execute(null); return "closed"; }
            var shutdown = model?.GetType().GetMethod("ShutDown", new[] { typeof(bool) });
            if (shutdown != null) { shutdown.Invoke(model, new object[] { false }); return "closed"; }
            return "no_close_command";
        }

        private static System.Windows.Input.ICommand FindCommand(object viewModel, string name)
        {
            if (viewModel == null) return null;
            var direct = viewModel.GetType().GetProperty(name)?.GetValue(viewModel) as System.Windows.Input.ICommand;
            if (direct != null) return direct;
            var home = viewModel.GetType().GetProperty("HomeSpaceViewModel")?.GetValue(viewModel);
            var settings = home?.GetType().GetProperty("RunSettingsViewModel")?.GetValue(home);
            return settings?.GetType().GetProperty(name)?.GetValue(settings) as System.Windows.Input.ICommand;
        }

        private static long ReadCount(object workspace)
        {
            var value = workspace?.GetType().GetProperty("EvaluationCount")?.GetValue(workspace);
            return value == null ? -1 : Convert.ToInt64(value);
        }

        public static object EvaluationCount(string dynamoDir)
        {
            var assembly = LoadDynamoRevit(dynamoDir);
            var dynamoType = assembly.GetType("Dynamo.Applications.DynamoRevit", true);
            var model = dynamoType.GetProperty("RevitDynamoModel", BindingFlags.Public | BindingFlags.Static)?.GetValue(null);
            var workspace = model?.GetType().GetProperty("CurrentWorkspace")?.GetValue(model);
            return ReadCount(workspace);
        }

        public static Outcome Run(UIApplication app, string graph, string dynamoDir, bool showUi)
        {
            try
            {
                var assembly = LoadDynamoRevit(dynamoDir);
                var dynamoType = assembly.GetType("Dynamo.Applications.DynamoRevit", true);
                var dataType = assembly.GetType("Dynamo.Applications.DynamoRevitCommandData", true);
                var data = Activator.CreateInstance(dataType);
                dataType.GetProperty("Application").SetValue(data, app);
                var journal = new Dictionary<string, string>
                {
                    ["dynPath"] = graph,
                    ["dynPathExecute"] = "True",
                    ["dynShowUI"] = showUi ? "True" : "False",
                    ["dynAutomation"] = "False",
                    ["dynForceManualRun"] = "False",
                    ["dynModelShutDown"] = "False",
                    ["dynPathCheckExisting"] = "True",
                };
                var journalProperty = dataType.GetProperty("JournalData");
                if (journalProperty.PropertyType.IsAssignableFrom(typeof(Dictionary<string, string>)))
                    journalProperty.SetValue(data, journal);
                else
                    journalProperty.SetValue(data, Activator.CreateInstance(journalProperty.PropertyType, journal));
                var dynamo = Activator.CreateInstance(dynamoType);
                var execute = dynamoType.GetMethod("ExecuteCommand", new[] { dataType });
                var result = execute.Invoke(dynamo, new[] { data });
                return new Outcome(Equals(result?.ToString(), "Succeeded"), "Dynamo ExecuteCommand: " + result);
            }
            catch (TargetInvocationException error)
            {
                return new Outcome(false, error.InnerException?.ToString() ?? error.ToString());
            }
            catch (Exception error)
            {
                return new Outcome(false, error.ToString());
            }
        }
    }
}
