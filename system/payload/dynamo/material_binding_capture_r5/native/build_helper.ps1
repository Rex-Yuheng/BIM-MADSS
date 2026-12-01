param([Parameter(Mandatory = $true)][string]$RevitApiReference)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

# Source/build only. No Revit or output assembly is loaded into this process.
if ($PSVersionTable.PSEdition -ne 'Core' -or $PSVersionTable.PSVersion.Major -ne 7 -or $PSVersionTable.PSVersion.PreReleaseLabel) { throw 'STABLE_POWERSHELL_7_REQUIRED' }
if ([Runtime.InteropServices.RuntimeInformation]::FrameworkDescription -notmatch '^\.NET 10\.') {
    throw 'NET10_COMPILER_HOST_REQUIRED'
}
$assemblyName = 'MAS.Revit2026.NativePayloadStorage.R5'
$artifactPath = Join-Path $PSScriptRoot ($assemblyName + '.dll')
$recordPath = Join-Path $PSScriptRoot 'BUILD_R5.json'
if ((Test-Path -LiteralPath $artifactPath) -or (Test-Path -LiteralPath $recordPath)) {
    throw 'IMMUTABLE_R5_BUILD_ALREADY_EXISTS_USE_NEW_SUCCESSOR'
}
$workspace = (Get-Item -LiteralPath $PSScriptRoot).Parent.Parent.Parent.Parent.Parent.Parent.FullName
$sourcePath = Join-Path $PSScriptRoot 'PayloadString.cs'
$compilerPaths = @((Join-Path $PSHOME 'Microsoft.CodeAnalysis.dll'),
                   (Join-Path $PSHOME 'Microsoft.CodeAnalysis.CSharp.dll'))
$runtimeReference = Join-Path $PSHOME 'ref/System.Runtime.dll'
$sdkPath = [IO.Path]::GetFullPath($RevitApiReference)
$held = [Collections.Generic.List[IO.FileStream]]::new()
$pins = [Collections.Generic.List[object]]::new()
function Read-HeldInput([string]$Path, [string]$Kind) {
    $full = [IO.Path]::GetFullPath($Path)
    $part = Get-Item -LiteralPath $full
    if (($part.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { throw 'BUILD_INPUT_REPARSE_REFUSED' }
    for ($item = $part.Directory; $null -ne $item; $item = $item.Parent) {
        if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { throw 'BUILD_INPUT_REPARSE_REFUSED' }
    }
    $stream = [IO.FileStream]::new($full, [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]::Read)
    $held.Add($stream)
    $memory = [IO.MemoryStream]::new()
    try { $stream.CopyTo($memory); $raw = $memory.ToArray() } finally { $memory.Dispose() }
    $stream.Position = 0
    $pin = [ordered]@{kind = $Kind; origin_path = $full; bytes = $raw.Length;
        sha256 = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($raw)).ToLowerInvariant()}
    if ($full.StartsWith($workspace + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
        $pin.relative_path = [IO.Path]::GetRelativePath($workspace, $full).Replace('\', '/')
    }
    $pins.Add($pin)
    return ,$raw
}
try {
    $sourceRaw = Read-HeldInput $sourcePath 'helper_source'
    $sdkRaw = Read-HeldInput $sdkPath 'original_RevitAPI_metadata_reference'
    $sdkPin = $pins[$pins.Count - 1]
    if ($sdkPin.bytes -ne 35119960 -or $sdkPin.sha256 -cne 'b5562d65186f0aadb5b5b578eb6f8a06d62869e6cfcde688b1248442b1939285') {
        throw 'EXACT_ORIGINAL_REVIT_26_5_REFERENCE_REQUIRED'
    }
    $runtimeRaw = Read-HeldInput $runtimeReference 'net10_reference_assembly'
    if ([Reflection.AssemblyName]::GetAssemblyName($runtimeReference).Version.Major -ne 10) { throw 'NET10_REFERENCE_REQUIRED' }
    foreach ($compilerPath in $compilerPaths) { $null = Read-HeldInput $compilerPath 'Roslyn_compiler'; Add-Type -LiteralPath $compilerPath }
    $source = [Text.UTF8Encoding]::new($false, $true).GetString($sourceRaw)
    $syntax = [Microsoft.CodeAnalysis.CSharp.CSharpSyntaxTree]::ParseText($source)
    $references = [Microsoft.CodeAnalysis.MetadataReference[]]@(
        [Microsoft.CodeAnalysis.MetadataReference]::CreateFromFile($runtimeReference),
        [Microsoft.CodeAnalysis.MetadataReference]::CreateFromFile($sdkPath))
    $options = [Microsoft.CodeAnalysis.CSharp.CSharpCompilationOptions]::new(
        [Microsoft.CodeAnalysis.OutputKind]::DynamicallyLinkedLibrary).WithDeterministic($true).WithOptimizationLevel(
        [Microsoft.CodeAnalysis.OptimizationLevel]::Release).WithPlatform([Microsoft.CodeAnalysis.Platform]::AnyCpu)
    $compilation = [Microsoft.CodeAnalysis.CSharp.CSharpCompilation]::Create($assemblyName,
        [Microsoft.CodeAnalysis.SyntaxTree[]]@($syntax), $references, $options)
    $output = [IO.MemoryStream]::new()
    try {
        $emitted = $compilation.Emit($output)
        if (-not $emitted.Success) { throw ($emitted.Diagnostics | ForEach-Object ToString | Out-String) }
        $artifact = $output.ToArray()
    } finally { $output.Dispose() }
    # PE metadata only: verify the two closed SDK calls and entry points without
    # loading the helper or RevitAPI into this build process.
    $metadataStream = [IO.MemoryStream]::new($artifact, $false)
    $pe = [Reflection.PortableExecutable.PEReader]::new($metadataStream)
    try {
        $metadata = [Reflection.Metadata.PEReaderExtensions]::GetMetadataReader($pe)
        $definition = $metadata.GetAssemblyDefinition()
        if ($metadata.GetString($definition.Name) -cne $assemblyName -or $definition.Version.ToString() -cne '1.0.0.5') { throw 'UNIQUE_R5_ASSEMBLY_IDENTITY_REQUIRED' }
        $moduleVersionId = $metadata.GetGuid($metadata.GetModuleDefinition().Mvid).ToString()
        $methods = @($metadata.MethodDefinitions | ForEach-Object {
            $method = $metadata.GetMethodDefinition($_)
            [ordered]@{name = $metadata.GetString($method.Name); generic_parameters = $method.GetGenericParameters().Count;
                attributes = $method.Attributes.ToString(); signature_hex = [Convert]::ToHexString($metadata.GetBlobBytes($method.Signature)).ToLowerInvariant()}
        })
        if ($methods.Count -ne 2 -or ($methods.name -join ',') -cne 'SetPayload,GetPayload' -or
            @($methods | Where-Object generic_parameters -ne 0).Count -ne 0) { throw 'TWO_NONGENERIC_UNIQUE_METHODS_REQUIRED' }
        $calls = @(for ($row = 1; $row -le [Reflection.Metadata.Ecma335.MetadataReaderExtensions]::GetTableRowCount(
                $metadata, [Reflection.Metadata.Ecma335.TableIndex]::MethodSpec); $row++) {
            $spec = $metadata.GetMethodSpecification([Reflection.Metadata.Ecma335.MetadataTokens]::MethodSpecificationHandle($row))
            $member = $metadata.GetMemberReference([Reflection.Metadata.MemberReferenceHandle]$spec.Method)
            $type = $metadata.GetTypeReference([Reflection.Metadata.TypeReferenceHandle]$member.Parent)
            [ordered]@{method = $metadata.GetString($member.Name); declaring_type = $metadata.GetString($type.Namespace) + '.' + $metadata.GetString($type.Name);
                generic_instantiation_hex = [Convert]::ToHexString($metadata.GetBlobBytes($spec.Signature)).ToLowerInvariant()}
        })
        if ($calls.Count -ne 2 -or ($calls.method -join ',') -cne 'Set,Get' -or
            @($calls | Where-Object { $_.declaring_type -cne 'Autodesk.Revit.DB.ExtensibleStorage.Entity' -or $_.generic_instantiation_hex -cne '0a010e' }).Count -ne 0) {
            throw 'COMPILED_ENTITY_SET_GET_STRING_CALLS_REQUIRED'
        }
        $assemblyReferences = @($metadata.AssemblyReferences | ForEach-Object {
            $reference = $metadata.GetAssemblyReference($_)
            [ordered]@{name = $metadata.GetString($reference.Name); version = $reference.Version.ToString()}
        })
    } finally { $pe.Dispose(); $metadataStream.Dispose() }
    $unexpected = @([AppDomain]::CurrentDomain.GetAssemblies() | Where-Object {
        $_.GetName().Name -in @($assemblyName, 'RevitAPI')
    })
    if ($unexpected.Count -ne 0) { throw 'BUILD_MUST_NOT_LOAD_HELPER_OR_REVIT' }
    $destination = [IO.FileStream]::new($artifactPath, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write, [IO.FileShare]::None)
    try { $destination.Write($artifact); $destination.Flush($true) } finally { $destination.Dispose() }
    $record = [ordered]@{schema_version = 'mas-native-payload-helper-build/1.0-source'; source_only = $true;
        build_kind = 'PowerShell_net10_host_Roslyn_explicit_compilation_not_dotnet_SDK10';
        compiler_host = [ordered]@{process_path = [Environment]::ProcessPath; PowerShell_version = $PSVersionTable.PSVersion.ToString();
            framework_description = [Runtime.InteropServices.RuntimeInformation]::FrameworkDescription;
            Roslyn_CSharp_assembly = [Microsoft.CodeAnalysis.CSharp.CSharpCompilation].Assembly.FullName};
        target_framework = '.NETCoreApp,Version=v10.0'; deterministic = $true; platform = 'AnyCpu';
        assembly_name = $assemblyName; assembly_full_name = $assemblyName + ', Version=1.0.0.5, Culture=neutral, PublicKeyToken=null';
        namespace = 'MAS.Revit2026.NativePayloadStorage.R5'; type_name = 'MAS.Revit2026.NativePayloadStorage.R5.PayloadString';
        module_version_id = $moduleVersionId; artifact = [ordered]@{
            relative_path = [IO.Path]::GetRelativePath($workspace, $artifactPath).Replace('\', '/'); bytes = $artifact.Length;
            sha256 = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($artifact)).ToLowerInvariant()};
        input_pins = @($pins); metadata_public_entry_methods = $methods; metadata_closed_generic_calls = $calls; assembly_references = $assemblyReferences;
        build_inputs_held_with_FileShare_Read = $true; helper_assembly_loaded = $false; RevitAPI_assembly_loaded = $false;
        Host_executed = $false; actual_PythonNET_to_helper_binder_verified = $false; real_regression = 'coordinator_Revit_Manual_Run_required'}
    $recordRaw = [Text.UTF8Encoding]::new($false).GetBytes(($record | ConvertTo-Json -Depth 12) + "`n")
    $recordFile = [IO.FileStream]::new($recordPath, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write, [IO.FileShare]::None)
    try { $recordFile.Write($recordRaw); $recordFile.Flush($true) } finally { $recordFile.Dispose() }
    $record | Select-Object build_kind,assembly_full_name,module_version_id,artifact,metadata_closed_generic_calls,helper_assembly_loaded,RevitAPI_assembly_loaded | ConvertTo-Json -Depth 8 -Compress
} finally { foreach ($stream in $held) { $stream.Dispose() } }
