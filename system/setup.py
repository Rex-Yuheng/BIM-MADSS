"""Public customer Setup caller; the original installer owns every install effect."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import sys
import uuid


def relative(value):
    if (type(value) is not str or not value or '\\' in value or ':' in value
            or value.startswith('/') or '..' in value.split('/')
            or PurePosixPath(value).as_posix() != value):
        raise ValueError('SETUP_BUNDLE_RELATIVE_PATH_REQUIRED')
    return value


def pinned(root, ref):
    path = root / relative(ref['relative_path'])
    raw = path.read_bytes()
    if len(raw) != ref['bytes'] or hashlib.sha256(raw).hexdigest() != ref['sha256']:
        raise ValueError('SETUP_SOFTWARE_FILE_CHANGED:' + ref['relative_path'])
    return path, raw


def write_new(path, value):
    with path.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())


def prepare_request(*, bundle_root, descriptor, app_root, data_root, requests_root):
    if descriptor.get('schema_version') != 'mas-customer-setup/1.0':
        raise ValueError('SETUP_SOFTWARE_DESCRIPTOR_REQUIRED')
    for value in (app_root, data_root, requests_root):
        if not Path(value).is_absolute():
            raise ValueError('SETUP_ABSOLUTE_LOCAL_DIRECTORY_REQUIRED')
    source = Path(bundle_root) / relative(descriptor['payload_directory'])
    pinned(Path(bundle_root), descriptor['installer_ref'])
    pinned(source, descriptor['manifest_ref'])
    request = dict(schema_version='mas-customer-setup-request/1.0', operation_id=uuid.uuid4().hex,
        bundle_root=str(Path(bundle_root).resolve()), source_root=str(source.resolve()),
        manifest_ref=descriptor['manifest_ref'], installer_ref=descriptor['installer_ref'],
        app_root=str(Path(app_root)), data_root=str(Path(data_root)),
        configuration_refs=descriptor['configuration_refs'])
    requests = Path(requests_root)
    requests.mkdir(parents=True, exist_ok=True)
    # A caller must continue its earlier request, never silently begin a second
    # installation after losing the first response.
    for previous in requests.glob('*.json'):
        if previous.name.endswith('.result.json'):
            continue
        old = json.loads(previous.read_bytes())
        if old.get('schema_version') == request['schema_version'] and (
                os.path.normcase(os.path.abspath(old['app_root'])) == os.path.normcase(os.path.abspath(request['app_root']))):
            raise ValueError('SETUP_EXISTING_REQUEST_USE_RECOVER:' + str(previous))
    path = requests / (request['operation_id'] + '.json')
    write_new(path, request)
    return path


def execute_request(path, *, action, bundle_root, descriptor, loader=None):
    request = json.loads(Path(path).read_bytes())
    if request.get('schema_version') != 'mas-customer-setup-request/1.0' or action not in ('install', 'recover'):
        raise ValueError('SETUP_EXACT_INSTALLATION_REQUEST_REQUIRED')
    # A pending request is data, never an authority to choose executable code.
    expected = dict(bundle_root=str(Path(bundle_root).resolve()),
                    source_root=str((Path(bundle_root) / relative(descriptor['payload_directory'])).resolve()),
                    manifest_ref=descriptor['manifest_ref'], installer_ref=descriptor['installer_ref'],
                    configuration_refs=descriptor['configuration_refs'])
    if any(request.get(key) != value for key, value in expected.items()):
        raise ValueError('SETUP_REQUEST_SOFTWARE_BINDING_CHANGED')
    code, raw = pinned(Path(bundle_root), descriptor['installer_ref'])
    previous = None
    module_name = 'mas_customer_original_installer'
    if loader is None:
        spec = importlib.util.spec_from_file_location('mas_customer_original_installer', code)
        module = importlib.util.module_from_spec(spec)
        previous = sys.modules.get(module_name)
        sys.modules[module_name] = module
    else:
        module = loader(code, raw)
    try:
        if loader is None:
            exec(compile(raw, str(code), 'exec'), module.__dict__)
        result = module.install_fresh(**{key: request[key] for key in (
            'source_root', 'manifest_ref', 'app_root', 'data_root', 'configuration_refs', 'operation_id')}, action=action)
    finally:
        if loader is None:
            if previous is None:
                sys.modules.pop(module_name, None)
            else:
                sys.modules[module_name] = previous
    # Each observation is retained; the original actor determines committed,
    # partial or unknown state, rather than this caller inferring it from exit.
    result_path = Path(path).parent / (request['operation_id'] + '.' + uuid.uuid4().hex[:12] + '.result.json')
    write_new(result_path, {'request_path': str(path), 'action': action, 'original_installer_result': result})
    return {'request_path': str(path), 'result_path': str(result_path), 'original_installer_result': result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    new = sub.add_parser('install')
    new.add_argument('--app-root', required=True)
    new.add_argument('--data-root', required=True)
    new.add_argument('--requests-root', required=True)
    new.add_argument('--descriptor', default=str(Path(__file__).with_name('SETUP.json')))
    resume = sub.add_parser('recover')
    resume.add_argument('--request', required=True)
    args = parser.parse_args()
    descriptor_path = Path(args.descriptor).resolve() if args.action == 'install' else Path(__file__).with_name('SETUP.json')
    descriptor = json.loads(descriptor_path.read_bytes())
    if args.action == 'install':
        request = prepare_request(bundle_root=descriptor_path.parent,
            descriptor=descriptor, app_root=args.app_root,
            data_root=args.data_root, requests_root=args.requests_root)
        print(json.dumps({'status': 'INSTALLATION_REQUEST_RETAINED', 'request_path': str(request)}), flush=True)
    else:
        request = Path(args.request).resolve()
    print(json.dumps(execute_request(request, action=args.action, bundle_root=descriptor_path.parent,
                                   descriptor=descriptor), ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
