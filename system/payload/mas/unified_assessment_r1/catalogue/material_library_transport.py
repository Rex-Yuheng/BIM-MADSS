"""Native library reads over the existing retained original-Owner protocol."""
import json
import os
from copy import deepcopy
from pathlib import Path
import re
import time
import uuid
from urllib.error import URLError

from . import canonical_binding_transport as retained




def _endpoint(endpoint):
    if not endpoint.startswith("http://127.0.0.1:") or not endpoint.endswith("/material-pipeline/library"):
        raise ValueError("ORIGINAL_LOCAL_MATERIAL_LIBRARY_ENDPOINT_REQUIRED")


def descriptor(endpoint):
    _endpoint(endpoint)
    _, value = retained._exchange(endpoint)
    if value.get("status") != "available" or not value.get("assessment_scope"):
        raise ValueError(value.get("reason", "CURRENT_PROJECT_LIBRARY_SCOPE_UNAVAILABLE"))
    return value


def read_choices(*, endpoint, scope, query, operation_id, directory, replay):
    _endpoint(endpoint)
    if not re.fullmatch(r"[0-9a-f]{32}", operation_id):
        raise ValueError("NATIVE_LIBRARY_READ_OPERATION_ID_REQUIRED")
    command = {"assessment_scope": scope, "library_query": query}
    intent_path = Path(directory) / (operation_id + ".library-read.intent.json")
    result_path = Path(directory) / (operation_id + ".library-read.result.json")
    intent = None
    try:
        replay()
        intent, created = retained._intent(command, endpoint=endpoint, intent_path=intent_path,
                                            operation_id=operation_id)
        base = {**command, "request_id": intent["request_id"],
                "transport_instance_id": intent["transport_instance_id"]}
        if result_path.exists():
            # These are display choices only; import performs its own fresh exact source guard.
            value = json.loads(result_path.read_bytes())
        else:
            if created:
                retained._exchange(endpoint, {**base, "action": "submit"})
            consumption = uuid.uuid4().hex
            while True:
                status, value = retained._exchange(endpoint, {**base, "action": "continue",
                                                               "consumption_id": consumption})
                if status != 202:
                    break
                if value.get("request_id") != base["request_id"] or value.get("transport_instance_id") != base["transport_instance_id"]:
                    raise ValueError("LIBRARY_READ_ORIGINAL_OPERATION_CHANGED")
                time.sleep(0.25)
            if (value.get("schema_version") != "mas-canonical-material-library-read/1.0"
                    or value.get("assessment_scope") != scope or value.get("query") != query
                    or not value.get("pool_id")):
                raise ValueError("LIBRARY_READ_SCOPE_OR_QUERY_CHANGED")
            raw = retained._canonical(value) + b"\n"
            with result_path.open("xb") as output:
                if output.write(raw) != len(raw):
                    raise OSError("LIBRARY_READ_RESULT_SHORT_WRITE")
                output.flush()
                os.fsync(output.fileno())
        replay()
        if (value.get("schema_version") != "mas-canonical-material-library-read/1.0"
                or value.get("assessment_scope") != scope or value.get("query") != query):
            raise ValueError("LIBRARY_SAVED_DISPLAY_QUERY_CHANGED")
        try:
            cleanup = retained._exchange(endpoint, {**base, "action": "release"})[1]
        except Exception as error:
            # The exact primary response is already durable. A failed release
            # must not turn it into an unknown read or submit another request.
            cleanup = {"status": "unknown", "action": "release", "reason": str(error),
                       "exception_type": type(error).__name__,
                       "request_id": base["request_id"],
                       "transport_instance_id": base["transport_instance_id"]}
        return value, cleanup
    except retained.CanonicalReadUnavailable as error:
        error.intent = intent
        raise
    except (URLError, TimeoutError, OSError) as error:
        raise retained.CanonicalReadUnavailable("LIBRARY_READ_PENDING_CONTINUE_ORIGINAL_REQUEST", intent) from error


# Native ZIP intake is transport, not another importer or data store.
NATIVE_PACKAGE_LIMIT = 64 * 1024 * 1024
NATIVE_PACKAGE_RESPONSE_LIMIT = 16 * 1024 * 1024


class NativePackageIntake:
    """One explicit upload, then status/recovery of that original request only."""
    def __init__(self, *, endpoint, scope, directory, replay):
        import hashlib
        _endpoint(endpoint)
        self.endpoint = endpoint
        self.base = endpoint.removesuffix('/material-pipeline/library') + '/material-pipeline/data-packages'
        self.scope = {key: scope[key] for key in ('project_id', 'assessment_session_id')}
        if any(type(value) is not str or not value for value in self.scope.values()):
            raise ValueError('NATIVE_PACKAGE_CURRENT_PROJECT_SESSION_REQUIRED')
        self.directory, self.replay = Path(directory), replay
        self.key = hashlib.sha256(retained._canonical(self.scope)).hexdigest()
        self.current_path = self.directory / ('native-package-current-' + self.key + '.json')
        self.current = self._read(self.current_path) if self.current_path.exists() else None
        if self.current is not None:
            self._current_intent()

    def _read(self, path, limit=1024 * 1024):
        import stat
        for part in (path, *path.parents):
            info = part.lstat()
            if part.is_symlink() or getattr(info, 'st_file_attributes', 0) & 0x400:
                raise ValueError('NATIVE_PACKAGE_LOCAL_INTENT_REPARSE_REFUSED')
        before = path.lstat()
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > limit:
            raise ValueError('NATIVE_PACKAGE_LOCAL_INTENT_ORDINARY_BOUNDED_FILE_REQUIRED')
        with path.open('rb') as source:
            raw = source.read(limit + 1)
            signature = lambda value: (value.st_dev,value.st_ino,value.st_size,value.st_mtime_ns,value.st_nlink)
            if signature(before) != signature(os.fstat(source.fileno())) or signature(before) != signature(path.lstat()):
                raise ValueError('NATIVE_PACKAGE_LOCAL_INTENT_CHANGED')
        value = json.loads(raw.decode('utf-8'))
        if type(value) is not dict:
            raise ValueError('NATIVE_PACKAGE_LOCAL_INTENT_OBJECT_REQUIRED')
        return value

    def _create(self, path, value):
        raw = retained._canonical(value) + b'\n'
        with path.open('xb') as output:
            if output.write(raw) != len(raw):
                raise OSError('NATIVE_PACKAGE_LOCAL_INTENT_SHORT_WRITE')
            output.flush();os.fsync(output.fileno())

    def _checkpoint(self, value):
        # Local continuation metadata only. Preserve every prior pointer before
        # the atomic replacement; package bytes remain with the original source
        # and the original Owner/pool, never this local continuation index.
        value = {**value, 'scope': self.scope}
        if self.current_path.exists():
            previous = self._read(self.current_path)
            self._create(self.directory / ('native-package-' + self.key + '.' + uuid.uuid4().hex + '.previous.json'), previous)
        temporary = self.directory / ('native-package-' + self.key + '.' + uuid.uuid4().hex + '.next.json')
        self._create(temporary, value)
        os.replace(temporary, self.current_path)
        self.current = value

    def _current_intent(self):
        import hashlib
        current = self.current
        request_id = (current or {}).get('request_id')
        if current.get('scope') != self.scope or request_id in ('capabilities','recover') or not re.fullmatch('[A-Za-z0-9_-]{1,96}',request_id or ''):
            raise ValueError('NATIVE_PACKAGE_RETAINED_PROJECT_REQUEST_CHANGED')
        intent = self._read(self.directory / (request_id + '.native-package.intent.json'))
        if (intent.get('schema_version') != 'mas-native-package-intent/1.0' or intent.get('request_id') != request_id
                or intent.get('scope') != self.scope or hashlib.sha256(retained._canonical(intent)).hexdigest() != current.get('intent_sha256')):
            raise ValueError('NATIVE_PACKAGE_RETAINED_ORIGINAL_INTENT_CHANGED')
        if current.get('state') in ('registered','rejected'):
            filename=current.get('response_file','')
            if not re.fullmatch(re.escape(request_id)+r'\.[0-9a-f]{32}\.native-package\.response\.json',filename):
                raise ValueError('NATIVE_PACKAGE_EXACT_ORIGINAL_RESPONSE_LOCATOR_REQUIRED')
            response=self._read(self.directory / filename,NATIVE_PACKAGE_RESPONSE_LIMIT)
            if (hashlib.sha256(retained._canonical(response)).hexdigest()!=current.get('response_sha256')
                    or self._outcome(response.get('value') or {},intent)!=current['state']):
                raise ValueError('NATIVE_PACKAGE_ORIGINAL_TERMINAL_RESPONSE_CHANGED')
        return intent

    @property
    def pending(self):
        return self.current is not None and self.current.get('state') not in ('registered','rejected')

    def _owner_scope(self):
        self.replay()
        owner = descriptor(self.endpoint)
        if any(owner['assessment_scope'].get(key) != value for key,value in self.scope.items()):
            raise ValueError('NATIVE_PACKAGE_CURRENT_PROJECT_SESSION_CHANGED')
        return owner

    def _exchange(self, suffix='', command=None, raw_command=None, owner_operation=False):
        import http.client
        from urllib.parse import urlsplit
        address = urlsplit(self.endpoint.removesuffix('/material-pipeline/library') + '/project-lifecycle/operation-read'
            if owner_operation else self.base + suffix)
        if (address.scheme != 'http' or address.hostname != '127.0.0.1' or address.username or address.password
                or address.query or address.fragment or not address.port):
            raise ValueError('NATIVE_PACKAGE_ORIGINAL_LOCAL_ENDPOINT_REQUIRED')
        if command is not None and raw_command is not None:
            raise ValueError('NATIVE_PACKAGE_ONE_ORIGINAL_COMMAND_REQUIRED')
        raw = raw_command if raw_command is not None else None if command is None else retained._canonical(command)
        connection = http.client.HTTPConnection(address.hostname,address.port,timeout=50)
        try:
            self.replay()
            connection.request('GET' if raw is None else 'POST',address.path,body=raw,
                headers={'Accept':'application/json',**({} if raw is None else {'Content-Type':'application/json'})})
            response = connection.getresponse()
            data = response.read(NATIVE_PACKAGE_RESPONSE_LIMIT + 1)
            if len(data) > NATIVE_PACKAGE_RESPONSE_LIMIT or response.getheader('Content-Type','').split(';')[0].strip() != 'application/json':
                raise ValueError('NATIVE_PACKAGE_BOUNDED_ORIGINAL_JSON_RESPONSE_REQUIRED')
            value = json.loads(data.decode('utf-8'))
            if type(value) is not dict:
                raise ValueError('NATIVE_PACKAGE_ORIGINAL_OBJECT_RESPONSE_REQUIRED')
            self.replay()
            return response.status,value
        finally:
            connection.close()

    def capabilities(self):
        self._owner_scope()
        status,value = self._exchange('/capabilities')
        if (status != 200 or value.get('schema_version') != 'mas-user-data-package-capabilities/1.1'
                or value.get('collection') != 'canonical_material' or type(value.get('max_package_bytes')) is not int
                or not 0 < value['max_package_bytes'] <= NATIVE_PACKAGE_LIMIT):
            raise ValueError('NATIVE_PACKAGE_ORIGINAL_CAPABILITIES_UNAVAILABLE')
        return value

    def _outcome(self,value,intent):
        exact = (value.get('schema_version') == 'mas-user-data-package-status/1.1'
            and value.get('request_id') == intent['request_id']
            and all(value.get(key) == expected for key,expected in self.scope.items())
            and value.get('collection') == 'canonical_material')
        original = value.get('shared_import') or {}
        registered = (exact and value.get('status') == 'registered' and value.get('registration_status') == 'registered'
            and value.get('shared_import_status') == 'committed' and value.get('project_binding_status') == 'bound'
            and ((intent.get('archive_sha256') is not None and original.get('archive_sha256') == intent['archive_sha256'])
                or intent.get('selected_original_operation') is True and re.fullmatch('[a-f0-9]{64}',original.get('archive_sha256',''))))
        rejected = exact and value.get('status') == 'rejected' and value.get('no_operation') is True
        return 'registered' if registered else 'rejected' if rejected else 'pending'

    def _observe(self, status, value):
        import hashlib
        intent = self._current_intent()
        outcome = self._outcome(value,intent)
        response_file = intent['request_id'] + '.' + uuid.uuid4().hex + '.native-package.response.json'
        self._create(self.directory / response_file, {'http_status':status,'value':value})
        self._checkpoint({**self.current,'state':outcome,'response_file':response_file,
            'response_sha256':hashlib.sha256(retained._canonical({'http_status':status,'value':value})).hexdigest()})
        return {'outcome':outcome,'response':value,'request_id':intent['request_id'],'http_status':status}

    def start(self, path):
        import base64
        import hashlib
        import stat
        if self.pending:
            raise ValueError('Read or recover the original import before choosing another ZIP.')
        capabilities = self.capabilities()
        if capabilities.get('import_available') is not True:
            raise ValueError('The original package importer is unavailable. ' + '; '.join(capabilities.get('missing_requirements',[])))
        path = Path(path)
        if not path.is_absolute() or path.suffix.lower() != '.zip' or ':' in path.name or any(ord(char) < 32 for char in path.name):
            raise ValueError('Choose one ordinary ZIP file.')
        for part in (path,*path.parents):
            state = part.lstat()
            if part.is_symlink() or getattr(state,'st_file_attributes',0) & 0x400:
                raise ValueError('NATIVE_PACKAGE_SOURCE_REPARSE_REFUSED')
        before = path.lstat()
        limit = capabilities['max_package_bytes']
        if type(limit) is not int or not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or not 0 < before.st_size <= limit:
            raise ValueError('Choose a nonempty ZIP up to the original importer size limit (64 MiB).')
        with path.open('rb') as source:
            raw = source.read(limit + 1)
            signature = lambda value:(value.st_dev,value.st_ino,value.st_size,value.st_mtime_ns,value.st_nlink)
            if len(raw) != before.st_size or signature(before) != signature(os.fstat(source.fileno())) or signature(before) != signature(path.lstat()):
                raise ValueError('NATIVE_PACKAGE_SOURCE_CHANGED_DURING_READ')
            request_id = uuid.uuid4().hex
            command = {'schema_version':'mas-user-data-package-upload/1.1','request_id':request_id,**self.scope,
                'filename':path.name,'package_base64':base64.b64encode(raw).decode('ascii')}
        payload = retained._canonical(command)
        intent = {'schema_version':'mas-native-package-intent/1.0','request_id':request_id,'scope':self.scope,
            'filename':path.name,'archive_bytes':len(raw),'archive_sha256':hashlib.sha256(raw).hexdigest(),
            'original_command_sha256':hashlib.sha256(payload).hexdigest()}
        self._create(self.directory / (request_id + '.native-package.intent.json'),intent)
        self._checkpoint({'request_id':request_id,'intent_sha256':hashlib.sha256(retained._canonical(intent)).hexdigest(),
            'state':'pending','forward_attempted':True})
        # Exactly one upload. Timeout/disconnect leaves the durable intent
        # pending. Only explicit status or recovery can follow this point.
        return self._observe(*self._exchange(raw_command=payload))

    def status(self):
        if self.current is None:
            raise ValueError('Select an original import or import a ZIP first.')
        self._owner_scope()
        intent = self._current_intent()
        return self._observe(*self._exchange('/' + intent['request_id']))

    def recover(self):
        if not self.pending:
            raise ValueError('No original pending import is selected.')
        self._owner_scope()
        intent = self._current_intent()
        command = {'schema_version':'mas-user-data-package-recovery/1.1','request_id':intent['request_id'],**self.scope}
        return self._observe(*self._exchange('/recover',command))

    def select_original(self, row):
        import hashlib
        if self.pending:
            raise ValueError('Read or recover the retained original import first.')
        request_id = row.get('request_id')
        archive = row.get('archive_sha256')
        if (any(row.get(key) != value for key,value in self.scope.items()) or request_id in ('capabilities','recover') or not re.fullmatch('[A-Za-z0-9_-]{1,96}',request_id or '')
                or archive is not None and not re.fullmatch('[a-f0-9]{64}',archive)):
            raise ValueError('Choose an exact original import in this project session.')
        intent_path = self.directory / (request_id + '.native-package.intent.json')
        if intent_path.exists():
            intent = self._read(intent_path)
        else:
            intent = {'schema_version':'mas-native-package-intent/1.0','request_id':request_id,'scope':self.scope,
                'filename':row.get('filename'),'archive_sha256':archive,'selected_original_operation':True}
            self._create(intent_path,intent)
        self._checkpoint({'request_id':request_id,'intent_sha256':hashlib.sha256(retained._canonical(intent)).hexdigest(),'state':'pending'})
        self._current_intent()


class NativeLibrarySelection:
    """Explicit adoption/detachment through the original retained Owner writer."""
    def __init__(self, *, endpoint, scope, directory, replay):
        self.intake = NativePackageIntake(endpoint=endpoint, scope=scope, directory=directory, replay=replay)
        self.path = self.intake.directory / ('native-library-current-' + self.intake.key + '.json')
        self.current = self.intake._read(self.path) if self.path.exists() else None
        if self.current is not None:
            self._validate()

    @property
    def pending(self):
        return self.current is not None and self.current.get('phase') != 'released'

    def _validate(self):
        import hashlib
        value = self.current
        command = value.get('command') or {}
        owner = value.get('continuation') or {}
        if (value.get('schema_version') != 'mas-native-library-selection-intent/1.0'
                or any(command.get(key) != expected for key, expected in self.intake.scope.items())
                or command.get('schema_version') != 'mas-shared-library-command/1.0'
                or command.get('action') not in ('use_existing', 'remove_from_project')
                or not re.fullmatch('[a-f0-9]{32}', command.get('request_id', ''))
                or value.get('original_command_sha256') != hashlib.sha256(retained._canonical(command)).hexdigest()
                or type(owner.get('expected_owner_pid')) is not int or owner['expected_owner_pid'] <= 0
                or not re.fullmatch('[a-f0-9]{32}', owner.get('expected_owner_session_id', ''))):
            raise ValueError('NATIVE_LIBRARY_ORIGINAL_SELECTION_INTENT_CHANGED')
        return command

    def _checkpoint(self, value):
        if self.path.exists():
            self.intake._create(self.intake.directory / ('native-library-' + self.intake.key + '.' + uuid.uuid4().hex + '.previous.json'),
                self.intake._read(self.path))
        temporary = self.intake.directory / ('native-library-' + self.intake.key + '.' + uuid.uuid4().hex + '.next.json')
        self.intake._create(temporary, value)
        os.replace(temporary, self.path)
        self.current = value

    def capabilities(self):
        management = self.intake.capabilities().get('library_management')
        if (type(management) is not dict or management.get('schema_version') != 'mas-shared-library-management/1.0'
                or management.get('project_id') != self.intake.scope['project_id']
                or type(management.get('libraries')) is not list):
            raise ValueError('NATIVE_LIBRARY_PROJECT_MANAGEMENT_UNAVAILABLE')
        return management

    def _envelope(self, action):
        return {**self.current['continuation'], 'operation': 'pipeline_library_manage',
            'command': self._validate(), 'action': action}

    def _observe(self, status, response):
        command = self._validate()
        exact = (response.get('schema_version') == 'mas-shared-library-operation/1.0'
            and all(response.get(key) == command[key] for key in
                ('request_id', 'project_id', 'assessment_session_id', 'action', 'release_ref'))
            and response.get('original_command_sha256') == self.current['original_command_sha256']
            and response.get('owning_store') == 'original' and response.get('retry_authorized') is False
            and response.get('operation_outcome') == 'settled')
        terminal = exact and (response.get('status') == 'completed' and response.get('no_operation') is False
            and type(response.get('original_operation_ref')) is dict
            or response.get('status') == 'rejected' and response.get('no_operation') is True)
        self._checkpoint({**self.current, 'phase': 'terminal' if terminal else 'pending',
            'http_status': status, 'response': response})
        if terminal:
            return self.read()
        return {'outcome': 'unknown', 'response': response, 'http_status': status, 'release_acknowledged': False}

    def start(self, management, row, *, action='use_existing'):
        import hashlib
        if self.pending or self.intake.pending:
            raise ValueError('Read the original pending library/import operation before another action.')
        fresh = self.capabilities()
        if (action not in ('use_existing', 'remove_from_project')
                or management.get('project_library_binding_ref') != fresh['project_library_binding_ref']
                or row not in fresh['libraries'] or row.get('actions', {}).get(action) is not True):
            raise ValueError('Refresh and explicitly select an available library action.')
        owner = self.intake._owner_scope()
        command = {'schema_version': 'mas-shared-library-command/1.0', 'request_id': uuid.uuid4().hex,
            **self.intake.scope, 'action': action, 'release_ref': deepcopy(row['release_ref']),
            'expected_project_library_binding_ref': deepcopy(fresh['project_library_binding_ref'])}
        intent = {'schema_version': 'mas-native-library-selection-intent/1.0', 'command': command,
            'original_command_sha256': hashlib.sha256(retained._canonical(command)).hexdigest(), 'phase': 'pending',
            'continuation': {'expected_owner_pid': owner['owner_pid'], 'expected_owner_session_id': owner['transport_instance_id']}}
        self._checkpoint(intent)
        self._validate()
        return self._observe(*self.intake._exchange('/library', command))

    def read(self):
        if self.current is None:
            raise ValueError('No original library selection operation is retained.')
        self._validate()
        if self.current['phase'] == 'released':
            return {'outcome': self.current['response']['status'], 'response': self.current['response'], 'release_acknowledged': True}
        if self.current['phase'] != 'terminal':
            return self._observe(*self.intake._exchange(command=self._envelope('read'), owner_operation=True))
        status, value = self.intake._exchange(command=self._envelope('release'), owner_operation=True)
        if status == 200 and value.get('status') == 'released' and value.get('request_id') == self.current['command']['request_id']:
            self._checkpoint({**self.current, 'phase': 'released', 'release_response': value})
            return {'outcome': self.current['response']['status'], 'response': self.current['response'], 'release_acknowledged': True}
        return {'outcome': self.current['response']['status'], 'response': self.current['response'],
            'release_acknowledged': False, 'cleanup_response': value}
