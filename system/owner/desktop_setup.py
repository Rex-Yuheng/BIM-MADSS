"""Original-installer post-commit prerequisites and recoverable desktop shortcut."""
from pathlib import Path
import base64, hashlib, json, os, re, shutil, subprocess, uuid

def _pwsh_executable():
    configured = os.environ.get("MAS_PWSH_EXE") or shutil.which("pwsh.exe")
    path = Path(configured or "C:/Program Files/PowerShell/7/pwsh.exe")
    if not path.is_absolute() or path.name.lower() != "pwsh.exe" or not path.is_file():
        raise ValueError("STABLE_POWERSHELL_7_EXECUTABLE_REQUIRED")
    return str(path)
ENTRY = 'desktop/MAS.exe'
CATALOGUE_PIN = {'bytes': 1232, 'sha256': '85d5b99ea250a61a6ba357dac7be5601886a2e4522261a2f9e9f5050ce104081'}
SCRIPT_PIN = {'bytes': 6965, 'sha256': '11031d92ec78f1f4cfef06e55609b96df231fffc4f8b975dfafbc7442f10efa5'}

def _pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def _checked(file, expected):
    raw = file.read_bytes()
    if _pin(raw) != expected:
        raise ValueError('DESKTOP_INSTALLER_SELECTED_BYTES_CHANGED:' + file.name)
    return raw

def verify_package():
    """Verify this selected installer extension before the original App transaction."""
    root = Path(__file__).resolve().parent
    catalogue = json.loads(_checked(root / 'desktop_prerequisites.json', CATALOGUE_PIN))
    if catalogue.get('schema_version') != 'mas-desktop-installer-prerequisites/1.0':
        raise ValueError('DESKTOP_PREREQUISITES_CATALOGUE_REQUIRED')
    _checked(root / 'desktop_setup.ps1', SCRIPT_PIN)
    for row in catalogue['packages']:
        name = row['relative_path']
        if name.startswith('/') or '\\' in name or ':' in name or '..' in name.split('/'):
            raise ValueError('DESKTOP_PREREQUISITE_RELATIVE_PATH_REQUIRED')
        _checked(root / name, {key: row[key] for key in ('bytes', 'sha256')})
    return catalogue

def _run(request):
    root = Path(__file__).resolve().parent
    script = _checked(root / 'desktop_setup.ps1', SCRIPT_PIN).decode('utf-8')
    encoded = base64.b64encode(script.encode('utf-16-le')).decode('ascii')
    result = subprocess.run([_pwsh_executable(), '-NoLogo', '-NoProfile', '-NonInteractive', '-WindowStyle', 'Hidden',
        '-EncodedCommand', encoded], input=json.dumps(request, ensure_ascii=False),
        capture_output=True, text=True, encoding='utf-8', errors='strict')
    value = json.loads(result.stdout)
    if result.returncode or value.get('status') == 'failed_or_unknown':
        raise RuntimeError(value.get('reason', 'DESKTOP_SETUP_PROCESS_OUTCOME_UNKNOWN'))
    return value

def _event(directory, installation_id, operation_id, kind, value):
    directory.mkdir(parents=True, exist_ok=True)
    records = sorted(directory.glob('*.json'))
    packet = {'schema_version': 'mas-original-desktop-setup-event/1.0', 'installation_id': installation_id,
        'operation_id': operation_id, 'sequence': len(records), 'kind': kind, 'value': value}
    with (directory / (str(len(records)).zfill(3) + '.json')).open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(packet, stream, sort_keys=True, ensure_ascii=False, separators=(',', ':'))
        stream.write('\n'); stream.flush(); os.fsync(stream.fileno())

def _same_path(left, right):
    return os.path.normcase(os.path.abspath(left)) == os.path.normcase(os.path.abspath(right))

def finish(app_root, operation_id, catalogue, *, runner=None):
    """Continue only this original post-commit step; never repeat uncertain installers."""
    runner = _run if runner is None else runner
    phase = 'installed_binding'
    try:
        app = Path(app_root).resolve()
        if not re.fullmatch('[0-9a-f]{32}', operation_id):
            raise ValueError('ORIGINAL_INSTALLER_OPERATION_ID_REQUIRED')
        instance = json.loads((app / 'standalone_r1/installation_instance.json').read_bytes())
        installation_id = str(uuid.UUID(instance['installation_id']))
        if not _same_path(instance['root_layout']['app_root']['path'], app):
            raise ValueError('DESKTOP_SETUP_OTHER_INSTALLATION_ROOT')
        manifest_ref = instance['release_artifact']['manifest']
        manifest = json.loads(_checked(app / manifest_ref['relative_path'], {key: manifest_ref[key] for key in ('bytes', 'sha256')}))
        matches = [row for row in manifest['members'] if row['relative_path'] == ENTRY]
        if len(matches) != 1 or manifest['source_origin'] != instance['source_origin']:
            raise ValueError('EXACT_INSTALLED_DESKTOP_ENTRY_REQUIRED')
        target = app / ENTRY
        _checked(target, {key: matches[0][key] for key in ('bytes', 'sha256')})
        runtime_rows = [row for row in manifest['members'] if row['relative_path'] == 'desktop/MAS.runtimeconfig.json']
        if len(runtime_rows) != 1:
            raise ValueError('EXACT_INSTALLED_DESKTOP_RUNTIMECONFIG_REQUIRED')
        runtime = json.loads(_checked(target.parent / 'MAS.runtimeconfig.json',
            {key: runtime_rows[0][key] for key in ('bytes', 'sha256')}))['runtimeOptions']
        frameworks = runtime.get('frameworks', [runtime['framework']] if 'framework' in runtime else [])
        desktop = [row for row in frameworks if row['name'] == 'Microsoft.WindowsDesktop.App']
        if len(desktop) != 1 or not re.fullmatch(r'10\.0\.\d+', desktop[0]['version']):
            raise ValueError('DECLARED_NET10_DESKTOP_RUNTIME_REQUIRED')
        request = {'action': 'detect', 'minimum_desktop_runtime': desktop[0]['version']}
        events = app / '.mas-setup/desktop-setup' / operation_id
        if not events.resolve().is_relative_to(app):
            raise ValueError('INSTALLER_DESKTOP_EVENT_SCOPE_REQUIRED')
        previous = [json.loads(file.read_bytes()) for file in sorted(events.glob('*.json'))]
        if any(row['installation_id'] != installation_id or row['operation_id'] != operation_id for row in previous):
            raise ValueError('DESKTOP_SETUP_ORIGINAL_OPERATION_CHANGED')
        phase = 'prerequisites'
        observed = runner(request)
        # BIM-MAS copy: never install system prerequisites or write a Desktop
        # shortcut. Only report what is present; everything stays in C:\BIM-MAS.
        return {'status': 'available', 'shortcut': None, 'prerequisites': observed,
                'bim_mas_copy': 'prerequisite_install_and_desktop_shortcut_skipped'}
        for kind in ('dotnet', 'webview2'):
            if observed[kind]['available']:
                continue
            if any(row['kind'] == 'prerequisite_intent' and row['value']['kind'] == kind for row in previous):
                return {'status': 'waiting', 'phase': phase, 'reason': 'ORIGINAL_PREREQUISITE_ATTEMPT_REQUIRES_RECONCILIATION',
                    'prerequisite': kind, 'same_original_operation_retained': True}
            package = next(row for row in catalogue['packages'] if row['kind'] == kind)
            file = Path(__file__).resolve().parent / package['relative_path']
            _checked(file, {key: package[key] for key in ('bytes', 'sha256')})
            value = {'action': 'install-prerequisite', 'kind': kind, 'path': str(file), 'sha256': package['sha256']}
            _event(events, installation_id, operation_id, 'prerequisite_intent', value)
            outcome = runner(value)
            _event(events, installation_id, operation_id, 'prerequisite_return', {'kind': kind, 'receipt': outcome})
            observed = runner(request)
            if not observed[kind]['available']:
                return {'status': 'waiting', 'phase': phase, 'reason': 'DESKTOP_PREREQUISITE_NOT_YET_AVAILABLE',
                    'prerequisite': kind, 'installer_receipt': outcome, 'same_original_operation_retained': True}
        phase = 'shortcut'
        name = 'MAS.lnk'
        before = runner({'action': 'inspect-shortcut', 'name': name})
        preserved = None
        if before['exists'] and not _same_path(before['target'], target):
            preserved = before['path']
            name = 'MAS - ' + installation_id[:8] + '.lnk'
            before = runner({'action': 'inspect-shortcut', 'name': name})
            if before['exists'] and not _same_path(before['target'], target):
                raise ValueError('UNRELATED_INSTALLATION_SHORTCUT_REFUSED')
        if before['exists'] and _same_path(before['working_directory'], app) and before.get('arguments', '') == '':
            return {'status': 'available', 'shortcut': before, 'unchanged': True, 'prerequisites': observed,
                    'unrelated_shortcut_preserved': preserved}
        value = {'action': 'write-shortcut', 'name': name, 'target': str(target), 'app_root': str(app),
            'backup_root': str(app / '.mas-setup/desktop-shortcuts'), 'before_sha256': before['sha256']}
        _event(events, installation_id, operation_id, 'shortcut_intent', value)
        outcome = runner(value)
        _event(events, installation_id, operation_id, 'shortcut_return', outcome)
        return {'status': 'available', 'shortcut_receipt': outcome, 'prerequisites': observed,
            'unrelated_shortcut_preserved': preserved}
    except Exception as error:
        # App publication is already committed; a shell/prerequisite failure cannot relabel it.
        return {'status': 'failed_or_unknown', 'phase': phase, 'reason': str(error),
            'exception_type': type(error).__name__, 'same_original_operation_retained': True,
            'original_software_commit_unchanged': True}
