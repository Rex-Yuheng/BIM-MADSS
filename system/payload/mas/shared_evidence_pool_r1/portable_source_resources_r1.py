"""Original-ref transport only. Independent Source/NR/issuer authority is separate."""
from pathlib import Path
from .batch_contract import canonical,document,need,sha,digest,text

def _content(raw):return {'bytes':len(raw),'sha256':sha(raw)}
def _ref(ref,*,original=False):
    need(type(ref) is dict,'PORTABLE_SOURCE_EXACT_REF_REQUIRED')
    fields=set(ref)
    need(fields in ({'path','bytes','sha256'},{'relative_path','bytes','sha256'}) if original else fields=={'bytes','sha256'},
         'PORTABLE_SOURCE_EXACT_REF_REQUIRED')
    need(type(ref['bytes']) is int and ref['bytes']>0,'PORTABLE_SOURCE_POSITIVE_BYTE_COUNT_REQUIRED');digest(ref['sha256'])
    if original:text(ref['path'] if 'path' in ref else ref['relative_path'])

def verify_resource_index(raw,*,selected_index_ref,selected_package_ref,required_refs,objects):
    _ref(selected_index_ref);_ref(selected_package_ref)
    need(_content(raw)==selected_index_ref,'PORTABLE_SOURCE_SELECTED_INDEX_CHANGED')
    index=document(raw)
    need(set(index)=={'schema_version','library_package_ref','resources','bindings'} and index['schema_version']=='mas-portable-source-resource-index/1.0',
         'PORTABLE_SOURCE_CLOSED_INDEX_REQUIRED')
    need(index['library_package_ref']==selected_package_ref,'PORTABLE_SOURCE_SELECTED_PACKAGE_CHANGED')
    need(type(required_refs) is list and required_refs and type(index['resources']) is list and index['resources']
         and type(index['bindings']) is list and index['bindings'],'PORTABLE_SOURCE_INDEPENDENT_COMPLETE_SELECTION_REQUIRED')
    expected={}
    for ref in required_refs:
        _ref(ref,original=True);key=canonical(ref);need(key not in expected,'PORTABLE_SOURCE_DUPLICATE_SELECTION');expected[key]=ref
    resources={}
    for item in index['resources']:
        need(type(item) is dict and set(item)=={'relative_path','bytes','sha256'},'PORTABLE_SOURCE_EXACT_RESOURCE_REQUIRED')
        _ref({k:item[k] for k in ('bytes','sha256')});h=item['sha256']
        need(h not in resources and item['relative_path']=='o/'+h,'PORTABLE_SOURCE_DUPLICATE_OR_ALIASED_RESOURCE');resources[h]=item
    need(set(objects)=={'o/'+h for h in resources},'PORTABLE_SOURCE_EXACT_RESOURCE_INVENTORY_REQUIRED')
    for h,item in resources.items():need(type(objects['o/'+h]) is bytes and _content(objects['o/'+h])=={k:item[k] for k in ('bytes','sha256')},'PORTABLE_SOURCE_ORIGINAL_BYTES_CHANGED')
    resolved={};used=set()
    for binding in index['bindings']:
        need(type(binding) is dict and set(binding)=={'original_ref','resource_sha256'},'PORTABLE_SOURCE_EXACT_BINDING_REQUIRED')
        ref=binding['original_ref'];_ref(ref,original=True);key=canonical(ref);h=binding['resource_sha256']
        need(key in expected and key not in resolved and h in resources,'PORTABLE_SOURCE_EXACT_UNIQUE_SELECTED_REF_REQUIRED')
        need(all(ref[k]==resources[h][k] for k in ('bytes','sha256')),'PORTABLE_SOURCE_ORIGINAL_REF_CONTENT_CHANGED')
        resolved[key]=objects['o/'+h];used.add(h)
    need(set(resolved)==set(expected) and used==set(resources),'PORTABLE_SOURCE_COMPLETE_SELECTED_CLOSURE_REQUIRED')
    return resolved

class PortableSourceResources:
    """One bounded immutable selection, using existing native custody and broker."""
    def __init__(self,*,selection,resource_root,native,broker,resources,receiving_ref=None):
        need(type(selection) is dict and set(selection)=={'index_ref','library_package_ref','required_refs'},'PORTABLE_SOURCE_INDEPENDENT_SELECTION_REQUIRED')
        _ref(selection['index_ref']);_ref(selection['library_package_ref'])
        self.selection=selection;self._directories=[]
        root=Path(resource_root)/selection['index_ref']['sha256']
        for directory in (Path(resource_root),root,root/'o'):
            resources.enter_context(broker.file_lease());held=native.HeldDirectory(directory);resources.callback(held.close);self._directories.append(held)
        need({p.name for p in root.iterdir()}==({'index.json','o'} if receiving_ref is None else {'index.json','o','receiving.json'}),'PORTABLE_SOURCE_EXACT_RELEASE_DIRECTORY_REQUIRED')
        def read(path,pin):
            with broker.file_lease():
                held=native.HeldFile(path,pin,create=False)
                try:return held.read_metadata(pin['bytes'])
                finally:held.close()
        raw=read(root/'index.json',selection['index_ref']);index=document(raw)
        need(type(index.get('resources')) is list,'PORTABLE_SOURCE_RESOURCE_INVENTORY_REQUIRED')
        objects={}
        for item in index['resources']:
            need(type(item) is dict and set(item)=={'relative_path','bytes','sha256'} and item['relative_path']=='o/'+digest(item['sha256']),
                 'PORTABLE_SOURCE_EXACT_RESOURCE_LOCATOR_REQUIRED')
            need(item['relative_path'] not in objects,'PORTABLE_SOURCE_DUPLICATE_RESOURCE')
            _ref({k:item[k] for k in ('bytes','sha256')})
            resources.enter_context(broker.raw_bytes(item['bytes']))
            objects[item['relative_path']]=read(root/'o'/item['sha256'],{k:item[k] for k in ('bytes','sha256')})
        need({p.name for p in (root/'o').iterdir()}=={p.split('/')[1] for p in objects},'PORTABLE_SOURCE_EXACT_RESOURCE_INVENTORY_REQUIRED')
        self._resolved=verify_resource_index(raw,selected_index_ref=selection['index_ref'],selected_package_ref=selection['library_package_ref'],required_refs=selection['required_refs'],objects=objects)
        if receiving_ref is not None:
            # The independently selected Root bridge may bind this index. Keep
            # it outside the index hash DAG; never let the index authenticate it.
            _ref(receiving_ref,original=True)
            resources.enter_context(broker.raw_bytes(receiving_ref['bytes']))
            self._resolved[canonical(receiving_ref)]=read(root/'receiving.json',{k:receiving_ref[k] for k in ('bytes','sha256')})
    def read(self,ref):
        for directory in self._directories:directory.replay()
        key=canonical(ref);need(key in self._resolved,'PORTABLE_SOURCE_UNSELECTED_ORIGINAL_REF')
        return self._resolved[key]

def bind_portable_resources(*,authority,service,resources,selection,receiving_ref):
    """Only original authenticated installation layout selects the physical read root."""
    from normal_entry_pool_bridge_r1 import installation_instance_and_profile
    from installation_instance import resolve_installation_layout
    from .owner_lifetime import _fixed_native_ports
    record,profile=installation_instance_and_profile()
    runtime_root=Path(__file__).resolve().parents[2]
    layout=resolve_installation_layout(record,profile,runtime_root)
    need(authority is service.pipeline_authority,'PORTABLE_SOURCE_ORIGINAL_OWNER_REQUIRED')
    native,_=_fixed_native_ports(service)
    return PortableSourceResources(selection=selection,resource_root=layout['resource_root'],native=native,broker=service.shared_broker,resources=resources,receiving_ref=receiving_ref)
