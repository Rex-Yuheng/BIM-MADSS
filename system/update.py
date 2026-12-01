"""Public MAS update caller. Continue a lost reply with the saved request."""
from pathlib import Path,PurePosixPath
import argparse,hashlib,importlib.util,json,os,sys,uuid

def relative(value):
    if type(value) is not str or not value or '\\' in value or ':' in value or value.startswith('/') or '..' in value.split('/') or PurePosixPath(value).as_posix()!=value:
        raise ValueError('UPDATE_BUNDLE_RELATIVE_PATH_REQUIRED')
    return value

def pinned(root,ref):
    if type(ref) is not dict or set(ref)!={'relative_path','bytes','sha256'}:raise ValueError('UPDATE_EXACT_CODE_REF_REQUIRED')
    path=root/relative(ref['relative_path']);raw=path.read_bytes()
    if len(raw)!=ref['bytes'] or hashlib.sha256(raw).hexdigest()!=ref['sha256']:raise ValueError('UPDATE_BUNDLE_FILE_CHANGED:'+ref['relative_path'])
    return path,raw

def write_new(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    native=str(path.absolute())
    if os.name=='nt' and not native.startswith('\\\\?\\'):native='\\\\?\\'+native
    with Path(native).open('x',encoding='utf-8',newline='\n') as stream:
        json.dump(value,stream,ensure_ascii=False,indent=2);stream.write('\n');stream.flush();os.fsync(stream.fileno())

def file_ref(path):
    path=Path(path).resolve();raw=path.read_bytes()
    return dict(path=str(path),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())

def load_actor(bundle_root,descriptor):
    code,raw=pinned(Path(bundle_root),descriptor['updater_ref'])
    spec=importlib.util.spec_from_file_location('mas_customer_original_update',code)
    module=importlib.util.module_from_spec(spec)
    exec(compile(raw,str(code),'exec'),module.__dict__)
    return module

def selection(bundle_root,descriptor):
    if descriptor.get('schema_version')!='mas-customer-setup/1.0':raise ValueError('UPDATE_PUBLIC_SOFTWARE_DESCRIPTOR_REQUIRED')
    root=Path(bundle_root).resolve();source=root/relative(descriptor['payload_directory'])
    pinned(root,descriptor['updater_ref']);pinned(source,descriptor['manifest_ref'])
    return dict(bundle_root=str(root),source_root=str(source.resolve()),manifest_ref=descriptor['manifest_ref'],
                updater_ref=descriptor['updater_ref'],configuration_refs=descriptor['configuration_refs'])

def prepare_request(*,bundle_root,descriptor,app_root,data_root,requests_root):
    for path in (app_root,data_root,requests_root):
        if not Path(path).is_absolute():raise ValueError('UPDATE_ABSOLUTE_LOCAL_ROOT_REQUIRED')
    chosen=selection(bundle_root,descriptor);actor=load_actor(bundle_root,descriptor)
    prior=actor.describe_existing(app_root=app_root,data_root=data_root)
    requests=Path(requests_root);requests.mkdir(parents=True,exist_ok=True)
    for path in requests.glob('*.json'):
        if path.name.endswith('.result.json'):continue
        old=json.loads(path.read_bytes())
        if old.get('schema_version')=='mas-customer-update-request/1.0' and old.get('app_root')==str(Path(app_root)) and old.get('before_instance_ref')==prior['before_instance_ref']:
            status=actor.operation_status(**{k:old[k] for k in ('source_root','manifest_ref','app_root','data_root','configuration_refs',
                'operation_id','expected_installation_id','before_instance_ref')})
            if status['status'] in ('ROLLED_BACK_CLOSED','REJECTED_PREWRITE_CLOSED'):continue
            raise ValueError('UPDATE_ORIGINAL_REQUEST_EXISTS_USE_RECOVER:'+str(path))
    request=dict(schema_version='mas-customer-update-request/1.0',operation_id=uuid.uuid4().hex,
                 **chosen,app_root=str(Path(app_root)),data_root=str(Path(data_root)),**prior)
    path=requests/(request['operation_id']+'.json');write_new(path,request);return path

def execute_request(path,*,action,bundle_root,descriptor):
    request=json.loads(Path(path).read_bytes())
    expected={'schema_version','operation_id','bundle_root','source_root','manifest_ref','updater_ref','app_root','data_root',
              'configuration_refs','expected_installation_id','before_instance_ref'}
    if type(request) is not dict or set(request)!=expected or request['schema_version']!='mas-customer-update-request/1.0' or action not in ('update','recover'):
        raise ValueError('UPDATE_EXACT_ORIGINAL_REQUEST_REQUIRED')
    chosen=selection(bundle_root,descriptor)
    if any(request[k]!=v for k,v in chosen.items()):raise ValueError('UPDATE_ORIGINAL_SOFTWARE_SELECTION_CHANGED')
    actor=load_actor(bundle_root,descriptor)
    primary=None
    try:
        result=actor.update_existing(**{k:request[k] for k in ('source_root','manifest_ref','app_root','data_root','configuration_refs',
            'operation_id','expected_installation_id','before_instance_ref')},action=action)
    except Exception as error:
        primary=error
        result=getattr(error,'original_update_observation',dict(status='UNKNOWN',operation_id=request['operation_id'],
            primary_error=dict(type=type(error).__name__,message=str(error)),original_request_retained=True))
    observation=Path(path).parent/(request['operation_id']+'.'+uuid.uuid4().hex[:12]+'.result.json')
    write_new(observation,dict(request_path=str(path),action=action,original_updater_result=result))
    if primary is not None and result['status']!='REFUSED_BEFORE_PAYLOAD':raise primary
    return dict(request_path=str(path),result_path=str(observation),original_updater_result=result)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--descriptor',default=str(Path(__file__).with_name('SETUP.json')))
    commands=p.add_subparsers(dest='action',required=True)
    start=commands.add_parser('update')
    for name in ('app-root','data-root','requests-root'):start.add_argument('--'+name,required=True)
    resume=commands.add_parser('recover');resume.add_argument('--request',required=True)
    settle=commands.add_parser('settle-prewrite');settle.add_argument('--request',required=True)
    settle.add_argument('--original-descriptor',required=True);settle.add_argument('--failure-observation')
    a=p.parse_args();descriptor_path=Path(a.descriptor).resolve();descriptor=json.loads(descriptor_path.read_bytes())
    if a.action=='settle-prewrite':
        actor=load_actor(descriptor_path.parent,descriptor)
        result=actor.settle_prewrite_failure(original_request_ref=file_ref(a.request),
            original_descriptor_ref=file_ref(a.original_descriptor),selected_bundle_descriptor_ref=file_ref(descriptor_path),
            failure_observation_ref=file_ref(a.failure_observation) if a.failure_observation else None)
        request=json.loads(Path(a.request).read_bytes())
        observation=Path(a.request).parent/(request['operation_id']+'.'+uuid.uuid4().hex[:12]+'.settlement.result.json')
        write_new(observation,dict(original_request_ref=file_ref(a.request),new_original_owner_settlement=result))
        print(json.dumps(dict(result_path=str(observation),new_original_owner_settlement=result)),flush=True)
        return
    if a.action=='update':
        request=prepare_request(bundle_root=descriptor_path.parent,descriptor=descriptor,app_root=a.app_root,data_root=a.data_root,requests_root=a.requests_root)
        print(json.dumps(dict(status='ORIGINAL_UPDATE_REQUEST_RETAINED',request_path=str(request))),flush=True)
    else:request=Path(a.request).resolve()
    result=execute_request(request,action=a.action,bundle_root=descriptor_path.parent,descriptor=descriptor)
    print(json.dumps(result,ensure_ascii=False),flush=True)
    if result['original_updater_result']['status']=='REFUSED_BEFORE_PAYLOAD':raise SystemExit(2)

if __name__=='__main__':main()
