"""Deferred native dialogs; reads do not capture, capture does not analyze."""
from copy import deepcopy
from decimal import Decimal
from pathlib import Path
import uuid


def _forms():
    import clr
    clr.AddReference('System.Windows.Forms');clr.AddReference('System.Drawing')
    import System.Windows.Forms as forms
    from System.Drawing import Point,Size
    return forms,Point,Size


def _capture_preflight(callback,scope):
    preflight=getattr(callback,'preflight',None)
    if not callable(preflight):raise ValueError('ORIGINAL_CAPTURE_PENDING_INTENT_PREFLIGHT_REQUIRED')
    preflight(deepcopy(scope))


def _capture_predecessor(producer, shown, current):
    shown_head = shown.get('accepted_model') or shown.get('saved_snapshot') or {}
    current_head = current.get('accepted_model') or current.get('saved_snapshot') or {}
    pin = current_head.get('model_head_sha256')
    producer.need(pin == shown_head.get('model_head_sha256'), 'MODEL_SELECTION_CHANGED_REFRESH_PREVIEW')
    return pin


def choose_tool():
    forms,Point,Size=_forms();form=forms.Form();form.Text='MAS | Current project'
    form.ClientSize=Size(440,528);form.StartPosition=forms.FormStartPosition.CenterScreen
    form.AutoScaleMode=forms.AutoScaleMode.Font;form.AutoScroll=True
    selected={'action':'cancel'}
    for index,(action,label) in enumerate((('connect','Connect current model'),
            ('capture_model','Select scope & Analyze'),('analyze_model','Analyze accepted model'),
            ('read_saved_assessment','Open analysis & report'),('library','Materials in MAS desktop'),
            ('capture_building_facades','Capture facade quantity'),
            ('continue_capture','Continue original capture'),('cancel','Close'))):
        button=forms.Button();button.Text=label;button.Location=Point(20,18+index*56);button.Size=Size(400,44);button.TabIndex=index
        def choose(sender,event,value=action):selected['action']=value;form.Close()
        button.Click+=choose;form.Controls.Add(button)
        if action=='cancel':button.DialogResult=forms.DialogResult.Cancel;form.CancelButton=button
    try:form.ShowDialog();return selected['action']
    finally:form.Dispose()


def open_model_capture(session, *, catalogue, endpoint, directory, capture_callback, analysis_path=None, scope_kind=None):
    producer=session.modules['capture_selection'];transport=session.modules['material_library_transport']
    forms,Point,Size=_forms();form=forms.Form();form.Text='MAS | Select scope & Analyze'
    form.ClientSize=Size(980,760);form.StartPosition=forms.FormStartPosition.CenterScreen
    form.AutoScaleMode=forms.AutoScaleMode.Font;form.AutoScroll=True
    state={'result':None,'preview':None,'native_preview':None,'owner':None,'floor_choices':{},'floor_rows':[],
           'stale_drafts':set(),
           'loading':False}
    def add(kind,text,x,y,w,h):
        value=kind();value.Text=text;value.Location=Point(x,y);value.Size=Size(w,h);form.Controls.Add(value);return value
    document_label=add(forms.Label,'Current Revit document',18,14,940,28)
    add(forms.Label,'Assessment scope',18,52,220,24)
    mode=add(forms.ComboBox,'',18,80,300,32);mode.DropDownStyle=forms.ComboBoxStyle.DropDownList
    for value in ('Selected elements','Entire building','Exterior walls'):mode.Items.Add(value)
    mode.SelectedIndex=0
    add(forms.Label,'Inventory source',338,52,360,24)
    source=add(forms.ComboBox,'',338,80,400,32);source.DropDownStyle=forms.ComboBoxStyle.DropDownList
    for value in ('Current Revit selection / groups','Display document model inventory'):source.Items.Add(value)
    source.SelectedIndex=0;source.Enabled=False
    refresh=add(forms.Button,'Refresh preview',758,78,200,36)
    counts=add(forms.Label,'',18,126,940,48)
    listed=add(forms.TextBox,'',18,180,940,240);listed.Multiline=True;listed.ReadOnly=True;listed.ScrollBars=forms.ScrollBars.Vertical
    add(forms.Label,'Native Floor instance',18,430,440,24)
    floor_instance=add(forms.ComboBox,'',18,454,560,32);floor_instance.DropDownStyle=forms.ComboBoxStyle.DropDownList
    add(forms.Label,'Component function',598,430,340,24)
    floor_role=add(forms.ComboBox,'',598,454,360,32);floor_role.DropDownStyle=forms.ComboBoxStyle.DropDownList
    floor_roles=[role for role in producer.FLOOR_FUNCTIONS if role in catalogue['main_components']]
    for value in floor_roles:floor_role.Items.Add(value.title())
    floor_role.Enabled=False
    adopt=add(forms.Button,'Use declared material-slot functions',18,492,380,34)
    confirm=add(forms.CheckBox,'I confirm the displayed inventory is the complete one-building scope for this assessment.',18,530,940,38)
    confirm.Visible=False
    add(forms.Label,'Analysis path',18,584,180,28)
    path=add(forms.ComboBox,'',198,580,340,32);path.DropDownStyle=forms.ComboBoxStyle.DropDownList
    for value in ('Path A | Quick feedback','Path B | Scenario assessment'):path.Items.Add(value)
    path.SelectedIndex=0
    if analysis_path is not None:
        if analysis_path not in ('A','B'):raise ValueError('EXPLICIT_NATIVE_ANALYSIS_PATH_REQUIRED')
        path.SelectedIndex=1 if analysis_path=='B' else 0;path.Enabled=False
    status=add(forms.Label,'Review functions and native glazing groups. Background objects are geometry only.',18,620,940,52)
    analyze=add(forms.Button,'Analyze selected elements',18,694,360,44);analyze.Enabled=False
    accept=add(forms.Button,'Accept model only',398,694,320,44);accept.Enabled=False
    close=add(forms.Button,'Close',758,694,200,44)
    def choices():return ('entire_building' if mode.SelectedIndex==1 else 'selected_elements',
        'document_exterior_walls' if mode.SelectedIndex==2 else 'document_inventory' if source.SelectedIndex==1 else 'selection')
    def update_enabled(sender=None,event=None):
        analyze.Enabled=(state['preview'] is not None and state['preview']['status']=='available' and not state['stale_drafts']
            and (mode.SelectedIndex!=1 or confirm.Checked))
        accept.Enabled=analyze.Enabled
    def render_preview():
        owner=state['owner']
        preview=producer.apply_floor_functions(state['native_preview'],owner_scope=owner['assessment_scope'],catalogue=catalogue,
            accepted_model=owner.get('accepted_model'),function_choices=state['floor_choices'])
        state['preview']=preview
        document_label.Text='Document: '+preview['selection']['document']['title']
        counts.Text=str(preview['assessment_unit_count'])+' assessment units | '+', '.join(
            key.replace('_',' ').title()+': '+str(value) for key,value in preview['category_counts'].items())+(
            '\r\n'+str(preview['scientific_native_count'])+' physical contributions · '+str(preview['background_count'])+
            ' background objects (not assessed) · '+str(preview['object_count'])+' native objects')
        lines=[]
        grouped={uid for group in preview['selection'].get('glazing_groups',[]) for uid in group['instance_ids']}
        for row in preview['selection']['objects']:
            function=row.get('floor_function');component=row['component_id']
            if row['identity']['unique_id'] in grouped:continue
            if component is None and not function:continue
            label='Floor function pending | Confirm again' if function and function['binding'] is None else (
                component.replace('_',' ').title() if component else 'Unsupported native category')
            if function and function['binding'] is not None:label+=' | Explicit native Floor function'
            if row['identity']['unique_id'] in state['stale_drafts']:label+=' | Proposed function expired'
            lines.append(row.get('display_name',row['identity']['name'])+' | '+label)
        for group in preview['selection'].get('glazing_groups',[]):
            lines.append(group['display_name']+' | Window glazing | '+str(len(group['instance_ids']))+
                ' native panels | '+group['status'])
        if preview['background_count']:lines.append('Background geometry: '+str(preview['background_count'])+' objects; excluded from scientific assessment.')
        lines.extend('Gap | '+row['reason_code']+' | Element '+str(row['element_id']) for row in preview['selection']['selection_gaps'])
        listed.Text='\r\n'.join(lines)
    def show_floor_role():
        index=int(floor_instance.SelectedIndex)
        floor_role.Enabled=index>=0
        component=None
        if index>=0:
            uid=state['floor_rows'][index]['identity']['unique_id']
            row=next(row for row in state['preview']['selection']['objects'] if row['identity']['unique_id']==uid)
            if row.get('floor_function'):component=row['component_id']
        floor_role.SelectedIndex=floor_roles.index(component) if component in floor_roles else -1
    def change_floor_instance(sender,event):
        if state['loading']:return
        state['loading']=True
        try:show_floor_role()
        finally:state['loading']=False
    def choose_floor_role(sender,event):
        if state['loading'] or floor_role.SelectedIndex<0:return
        row=state['floor_rows'][int(floor_instance.SelectedIndex)];uid=row['identity']['unique_id']
        scope=producer.model_scope(state['native_preview'],state['owner']['assessment_scope'],catalogue)
        state['floor_choices'][uid]=producer.floor_function_choice(scope,row,floor_roles[int(floor_role.SelectedIndex)],catalogue)
        state['stale_drafts'].discard(uid)
        confirm.Checked=False
        render_preview();update_enabled()
    def adopt_slot_functions(sender,event):
        if state['loading'] or state['native_preview'] is None:return
        scope=producer.model_scope(state['native_preview'],state['owner']['assessment_scope'],catalogue)
        for row in state['floor_rows']:
            component=row.get('material_slot_function')
            if component not in floor_roles:continue
            uid=row['identity']['unique_id']
            state['floor_choices'][uid]=producer.floor_function_choice(scope,row,component,catalogue)
            state['stale_drafts'].discard(uid)
        confirm.Checked=False;render_preview();change_floor_instance(None,None);update_enabled()
        status.Text='Declared material-slot functions adopted for this preview. Review the scope before accepting or analyzing.'
    adopt.Click+=adopt_slot_functions
    def refresh_preview(sender=None,event=None):
        if state['loading']:return
        state['loading']=True;analyze.Enabled=False;accept.Enabled=False;confirm.Checked=False
        try:
            kind,origin=choices()
            owner=transport.descriptor(endpoint)
            preview=producer.inspect_model_selection(session,catalogue=catalogue,scope_kind=kind,inventory_source=origin)
            scope=producer.model_scope(preview,owner['assessment_scope'],catalogue)
            prior_owner=state['owner']
            if prior_owner is not None and prior_owner['assessment_scope']!=owner['assessment_scope']:
                state['floor_choices']={};state['stale_drafts']=set()
            state.update(owner=owner,native_preview=preview)
            state['floor_rows']=[row for row in preview['selection']['objects'] if row.get('floor_function_type') is not None]
            drafts=state['floor_choices'];state['floor_choices']={}
            state['stale_drafts'].intersection_update(row['identity']['unique_id'] for row in preview['selection']['objects'])
            for row in preview['selection']['objects']:
                uid=row['identity']['unique_id'];draft=drafts.get(uid)
                if draft is None:continue
                if draft['scope']!=scope:continue
                if row.get('floor_function_type') is not None and draft==producer.floor_function_choice(scope,row,draft['component_id'],catalogue):
                    state['floor_choices'][uid]=draft
                else:state['stale_drafts'].add(uid)
            render_preview()
            floor_instance.Items.Clear()
            for row in state['floor_rows']:
                floor_instance.Items.Add(row.get('display_name',row['identity']['name'])+' | Suggested: '+
                    (row.get('material_slot_function') or 'explicit choice required').replace('_',' ').title())
            floor_instance.Enabled=bool(state['floor_rows'])
            adopt.Enabled=any(row.get('material_slot_function') in floor_roles for row in state['floor_rows'])
            if state['floor_rows']:floor_instance.SelectedIndex=0
            show_floor_role()
            status.Text=('No exterior walls found in this document.' if origin=='document_exterior_walls' and preview['status']=='selection_required' else 'Select model instances or groups in Revit, then refresh. An empty selection never collects the document.'
                if preview['status']=='selection_required' else 'The displayed scope exceeds the existing native capture budget; nothing will be truncated or submitted.'
                if preview['status']!='available' else 'Review this exact inventory. Geometry is accepted first; one original analysis follows, with local gaps.')
            if state['stale_drafts']:status.Text='A proposed Floor function expired. Confirm that instance again or choose a different Revit selection.'
        except Exception as error:
            state['preview']=None;floor_instance.Enabled=False;floor_role.Enabled=False;status.Text=str(error)
        finally:state['loading']=False;update_enabled()
    def change_scope(sender,event):
        if state['loading']:return
        state['loading']=True
        if mode.SelectedIndex!=1:source.SelectedIndex=1 if mode.SelectedIndex==2 else 0
        source.Enabled=mode.SelectedIndex==1;confirm.Visible=mode.SelectedIndex==1
        analyze.Text='Analyze entire building' if mode.SelectedIndex==1 else 'Analyze exterior walls' if mode.SelectedIndex==2 else 'Analyze selected elements'
        state['loading']=False;refresh_preview()
    def perform(sender,event,analyze_requested=True):
        analyze.Enabled=False;accept.Enabled=False;attempted=False
        try:
            preview=state['preview'];need_preview=preview is not None and preview['status']=='available' and not state['stale_drafts']
            if not need_preview:raise ValueError('REFRESH_AND_REVIEW_MODEL_SCOPE_PREVIEW')
            owner=transport.descriptor(endpoint);owner_scope=deepcopy(owner['assessment_scope'])
            producer.need(all(owner[key]==state['owner'][key] for key in ('assessment_scope','owner_pid','transport_instance_id')),
                'MODEL_SELECTION_CHANGED_REFRESH_PREVIEW')
            accepted=owner.get('accepted_model')
            predecessor=_capture_predecessor(producer,state['owner'],owner)
            scope=producer.model_scope(preview,owner_scope,catalogue);_capture_preflight(capture_callback,scope)
            intent={'schema_version':'mas-model-acceptance-intent/1.0',
                'predecessor_model_head_sha256':predecessor}
            packet=producer.prepare_model_capture(session,selection=preview,owner_scope=owner_scope,catalogue=catalogue,
                acceptance_intent=intent,confirmed_building=confirm.Checked,facade_publication=owner.get('building_quantity_publication'),
                accepted_model=accepted,function_choices=state['floor_choices'])
            identity={key:owner[key] for key in ('owner_pid','transport_instance_id')}
            path_id=('B' if path.SelectedIndex==1 else 'A') if analyze_requested else None
            attempted=True;status.Text='Accepting model only.' if path_id is None else 'Accepting geometry, then continuing the original analysis.'
            state['result']=capture_callback(packet,owner_identity=identity,analysis_path=path_id);form.Close()
        except Exception as error:
            if attempted:
                state['result']=dict(status='CAPTURE_ANALYZE_OUTCOME_UNKNOWN',reason=str(error),
                    pending_capture_receipts=deepcopy(getattr(error,'pending_capture_receipts',None)),new_capture_retried=False)
                form.Close()
            elif str(error) in ('MODEL_SELECTION_CHANGED_REFRESH_PREVIEW','MODEL_SELECTION_CHANGED_DURING_CAPTURE',
                                'FLOOR_FUNCTION_CHOICE_CHANGED_REFRESH_PREVIEW','FLOOR_FUNCTION_REQUIRES_NATIVE_FLOOR_AND_TYPE',
                                'FLOOR_FUNCTION_OUTSIDE_DISPLAYED_PREVIEW'):
                refresh_preview()
                if state['preview'] is not None and not state['stale_drafts']:
                    status.Text='Selection or scope changed. Preview refreshed; review it and Analyze again.'
            else:status.Text=str(error);update_enabled()
    mode.SelectedIndexChanged+=change_scope;source.SelectedIndexChanged+=change_scope
    refresh.Click+=refresh_preview;confirm.CheckedChanged+=update_enabled;analyze.Click+=perform
    accept.Click+=lambda sender,event:perform(sender,event,False)
    floor_instance.SelectedIndexChanged+=change_floor_instance;floor_role.SelectedIndexChanged+=choose_floor_role
    close.Click+=lambda sender,event:form.Close()
    try:
        if scope_kind is not None:
            if scope_kind not in ('selected_elements','entire_building'):raise ValueError('EXPLICIT_NATIVE_SCOPE_REQUIRED')
            mode.SelectedIndex=1 if scope_kind=='entire_building' else 0
        refresh_preview();form.ShowDialog()
        return state['result'] if state['result'] is not None else dict(status='CLOSED_WITHOUT_ANALYSIS',model_writes=0,analysis_started=False)
    finally:form.Dispose()


def wait_for_original_analysis(read_original, *, guard, is_terminal, initial_outcome):
    """Keep native execution attached; a close detaches, never cancels/reposts work."""
    import threading
    import time
    forms,Point,Size=_forms();form=forms.Form();form.Text='MAS | Original analysis in progress'
    form.ClientSize=Size(660,210);form.StartPosition=forms.FormStartPosition.CenterScreen
    form.AutoScaleMode=forms.AutoScaleMode.Font
    label=forms.Label();label.Text='Waiting for the original analysis. Saved actual values may already be visible on Web.'
    label.Location=Point(18,18);label.Size=Size(624,64);form.Controls.Add(label)
    note=forms.Label();note.Text='Close progress keeps the original operation pending. It does not cancel or repeat analysis.'
    note.Location=Point(18,86);note.Size=Size(624,48);form.Controls.Add(note)
    close=forms.Button();close.Text='Close progress';close.Location=Point(422,150);close.Size=Size(220,42);form.Controls.Add(close);form.CancelButton=close
    timer=forms.Timer();timer.Interval=200
    state={'outcome':initial_outcome,'worker':None,'done':None,'value':None,'error':None,'closing':False,'next_read':0.0}
    def request_close(sender=None,event=None):
        state['closing']=True;close.Enabled=False
        if state['worker'] is not None and not state['done'].is_set():
            label.Text='Finishing the current status read. The original analysis remains owned and is not cancelled.'
            if event is not None:event.Cancel=True
        else:form.Close()
    def tick(sender,event):
        worker=state['worker']
        if worker is not None:
            if not state['done'].is_set():return
            worker.join();state['worker']=None
            try:
                guard()
                if state['error'] is not None:raise state['error']
                state['outcome']=state['value']
                if is_terminal(state['outcome']):timer.Stop();form.Close();return
            except Exception as error:
                state['error']=error;timer.Stop();form.Close();return
            state['next_read']=time.monotonic()+1.0
            label.Text='Original operation is still pending or unknown. No new analysis request has been sent.'
        if state['closing']:timer.Stop();form.Close();return
        if state['worker'] is None and time.monotonic()>=state['next_read']:
            try:guard()
            except Exception as error:state['error']=error;timer.Stop();form.Close();return
            state['done']=threading.Event();state['value']=None;state['error']=None
            def network_read():
                try:state['value']=read_original()
                except Exception as error:state['error']=error
                finally:state['done'].set()
            state['worker']=threading.Thread(target=network_read,name='MAS original analysis status read',daemon=False)
            state['worker'].start()
    def closing(sender,event):
        if state['worker'] is not None and not state['done'].is_set():request_close(sender,event)
        else:state['closing']=True;timer.Stop()
    close.Click+=request_close;form.FormClosing+=closing;timer.Tick+=tick
    try:
        timer.Start();form.ShowDialog()
        # FormClosing prevents disposal while an original HTTP read is in flight.
        if state['worker'] is not None:
            state['worker'].join();guard()
            if state['value'] is not None:state['outcome']=state['value']
        if state['error'] is not None:raise state['error']
        return state['outcome']
    finally:timer.Stop();timer.Dispose();form.Dispose()


def open_building_facades(session,*,catalogue,endpoint,directory,source_guard,capture_callback):
    producer=session.modules['capture_selection'];transport=session.modules['material_library_transport']
    try:
        owner=transport.descriptor(endpoint);scope=deepcopy(owner['assessment_scope'])
        _capture_preflight(capture_callback,scope)
        template=owner.get('building_facade_capture_scope_template')
        producer.need(type(template) is dict and set(template)=={'project_id','assessment_session_id','scenario_id','method_id'}
            and all(type(value) is str and value for value in template.values()),'SELECTED_BUILDING_FACADE_CAPTURE_SCOPE_UNAVAILABLE')
        identity={key:owner.get(key) for key in ('owner_pid','transport_instance_id')}
        import re
        producer.need(type(identity['owner_pid']) is int and identity['owner_pid']>0
            and type(identity['transport_instance_id']) is str and re.fullmatch('[0-9a-f]{32}',identity['transport_instance_id']),
            'BUILDING_FACADE_ORIGINAL_OWNER_IDENTITY_UNAVAILABLE')
    except Exception as error:
        return dict(status='BUILDING_FACADE_CAPTURE_UNAVAILABLE',reason=str(error),error_type=type(error).__name__,
            pending_capture_receipts=deepcopy(getattr(error,'pending_capture_receipts',None)),model_writes=0,analysis_started=False)
    forms,Point,Size=_forms();form=forms.Form();form.Text='MAS | Capture building facades'
    form.ClientSize=Size(960,540);form.StartPosition=forms.FormStartPosition.CenterScreen
    state={'result':None,'selection':None}
    def add(kind,text,x,y,w,h):
        value=kind();value.Text=text;value.Location=Point(x,y);value.Size=Size(w,h);form.Controls.Add(value);return value
    add(forms.Label,'Project · '+scope['project_id'],18,16,920,26)
    heading=add(forms.Label,'Revit exterior walls',18,46,920,26)
    source=add(forms.ComboBox,'',18,78,350,28);source.DropDownStyle=forms.ComboBoxStyle.DropDownList
    source.Items.Add('Exterior walls in this document');source.Items.Add('Walls selected in Revit')
    listed=add(forms.TextBox,'',18,118,920,112)
    listed.Multiline=True;listed.ReadOnly=True;listed.ScrollBars=forms.ScrollBars.Vertical
    add(forms.Label,producer.FACADE_METHOD_STATEMENT,18,237,920,48)
    method=add(forms.ComboBox,'',18,288,520,28);method.DropDownStyle=forms.ComboBoxStyle.DropDownList
    contracts=session.modules['contracts']
    methods=(None,contracts.GROSS_FACADE_METHOD,contracts.LEVEL_FACADE_METHOD)
    for label in ('Strict rectangular facade','Gross scaffold work envelope','Level-constrained scaffold work envelope'):
        method.Items.Add(label)
    method.SelectedIndex=0
    confirm=add(forms.CheckBox,'I confirm these walls cover the entire facade scope.',18,326,920,42)
    independent=add(forms.CheckBox,'Independent selected-wall scope: exclude other walls; installation quotes exclude the separate scaffold package.',18,370,920,28)
    def change_scope(sender,event):
        confirm.Checked=False
        confirm.Text=('I confirm this selected wall is the complete independent scope, excluding every other wall.' if independent.Checked
            else 'I confirm these walls cover the entire facade scope.')
        if independent.Checked:method.SelectedIndex=0
        method.Enabled=not independent.Checked
    independent.CheckedChanged+=change_scope
    status=add(forms.Label,'',18,410,920,44)
    capture=add(forms.Button,'Capture confirmed building facades',18,470,420,44);capture.Enabled=False
    close=add(forms.Button,'Close',738,470,200,44)
    def confirmed(sender,event):capture.Enabled=bool(confirm.Checked and state['selection'] is not None)
    def discover(sender,event):
        confirm.Checked=False;independent.Checked=False;independent.Enabled=False
        confirm.Enabled=False;capture.Enabled=False;state['selection']=None
        listed.Text='';heading.Text='Revit exterior walls'
        automatic=source.SelectedIndex==0
        try:
            selection=producer.inspect_building_facade_selection(session,catalogue=catalogue,
                inventory_source='document_inventory' if automatic else 'selection')
            state['selection']=selection
            rows=selection['selection'];count=len(rows['walls'])
            heading.Text=rows['document']['title']+' · '+str(count)+(' exterior walls found' if automatic else ' selected walls')
            lines=[row['name'] for row in rows['walls']]
            context=rows.get('geometry_only_context',[])
            if context:lines+=['','Geometry only']+[row['name'] for row in context]
            listed.Text='\r\n'.join(lines);confirm.Enabled=True
            independent.Enabled=not automatic and count==1
            status.Text='Review the inventory before saving facade quantities.'
        except Exception as error:
            status.Text=('No supported exterior walls were found in this Revit document.'
                         if str(error)=='NO_SUPPORTED_EXTERIOR_WALLS_IN_DOCUMENT' else str(error))
    def perform(sender,event):
        capture.Enabled=False;attempted=False
        try:
            _capture_preflight(capture_callback,scope)
            packet=producer.prepare_building_facade_capture(session,selection=state['selection'],owner_scope=scope,
                scope_template=template,catalogue=catalogue,confirmed_complete=confirm.Checked is True,
                independent_selected_wall=independent.Checked is True,facade_measurement_method=methods[method.SelectedIndex])
            source_guard(packet);attempted=True
            state['result']=capture_callback(packet,owner_identity=deepcopy(identity));form.Close()
        except Exception as error:
            if attempted:
                state['result']=dict(status='CAPTURE_ACTION_OUTCOME_UNKNOWN',reason=str(error),error_type=type(error).__name__,
                    effects=deepcopy(getattr(error,'effects',None)),pending_capture_receipts=deepcopy(getattr(error,'pending_capture_receipts',None)),
                    new_capture_retried=False,analysis_started=False)
                form.Close()
            elif getattr(error,'pending_capture_receipts',None) is not None:
                state['result']=dict(status='CAPTURE_ORIGINAL_OPERATION_PENDING',reason=str(error),
                    pending_capture_receipts=deepcopy(error.pending_capture_receipts),new_capture_retried=False,analysis_started=False)
                form.Close()
            else:status.Text=str(error);capture.Enabled=bool(confirm.Checked)
    confirm.CheckedChanged+=confirmed;capture.Click+=perform;close.Click+=lambda sender,event:form.Close()
    source.SelectedIndexChanged+=discover;source.SelectedIndex=0
    try:
        form.ShowDialog()
        return state['result'] if state['result'] is not None else dict(status='CLOSED_WITHOUT_CAPTURE',model_writes=0,analysis_started=False)
    finally:form.Dispose()


def choose_original_capture(directory):
    forms,_,_=_forms();dialog=forms.OpenFileDialog()
    dialog.Title='Continue an original capture';dialog.InitialDirectory=str(Path(directory).resolve())
    dialog.Filter='Original capture submissions (*.submission.json)|*.submission.json'
    dialog.Multiselect=False;dialog.CheckFileExists=True
    try:return Path(str(dialog.FileName)) if dialog.ShowDialog()==forms.DialogResult.OK else None
    finally:dialog.Dispose()


def open_capture(session,*,catalogue,endpoint,directory,source_guard,capture_callback):
    producer=session.modules['capture_selection'];transport=session.modules['material_library_transport']
    try:
        owner=transport.descriptor(endpoint);scope=deepcopy(owner['assessment_scope'])
        _capture_preflight(capture_callback,scope)
        selection=producer.inspect_current_selection(session,catalogue=catalogue)
    except (ValueError,RuntimeError) as error:
        return dict(status='CAPTURE_SELECTION_UNAVAILABLE',reason=str(error),
            pending_capture_receipts=deepcopy(getattr(error,'pending_capture_receipts',None)),model_writes=0,analysis_started=False)
    if selection.get('status')!='available':return selection
    document=selection['snapshot']['target']['document_unique_id']
    producer.need(scope.get('native_document_unique_id') in (None,document),'CURRENT_OWNER_NATIVE_DOCUMENT_SCOPE_MISMATCH')
    scope['native_document_unique_id']=document
    producer.need(scope.get('catalogue_ref')==catalogue['selected_ref'],'CURRENT_OWNER_SELECTED_CATALOGUE_MISMATCH')
    forms,Point,Size=_forms();form=forms.Form();form.Text='MAS | Capture current selection'
    form.ClientSize=Size(1000,575);form.StartPosition=forms.FormStartPosition.CenterScreen
    state=dict(releases=[],views={},options=[],pending=None,result=None,package=None)
    def add(kind,text,x,y,w,h):
        control=kind();control.Text=text;control.Location=Point(x,y);control.Size=Size(w,h);form.Controls.Add(control);return control
    add(forms.Label,'Project: '+scope['project_id'],16,12,965,26)
    add(forms.Label,'Selected component: '+selection['snapshot']['state']['wall']['name'],16,42,965,26)
    add(forms.Label,'Accepted release',16,83,130,26)
    releases=add(forms.ComboBox,'',150,79,830,30);releases.DropDownStyle=forms.ComboBoxStyle.DropDownList
    controls={};labels={r['slot_id']:r['display_name'] for r in catalogue['material_slots']}
    for index,material in enumerate(selection['snapshot']['materials']):
        slot=material['payload']['canonical_slot_id'];width=material['layer']['width']['si']
        shown=format(Decimal(width['lexeme'])*Decimal(1000),'.2f')+' mm'
        add(forms.Label,labels[slot]+' | '+material['layer']['material']['name']+' | '+shown,16,127+index*60,965,23)
        combo=add(forms.ComboBox,'',16,150+index*60,965,28);combo.DropDownStyle=forms.ComboBoxStyle.DropDownList;controls[slot]=combo
    status=add(forms.TextBox,'Choose the accepted release used by these stored material bindings.',16,398,965,95)
    status.Multiline=True;status.ReadOnly=True
    capture=add(forms.Button,'Capture current selection',16,516,280,40);capture.Enabled=False
    resume=add(forms.Button,'Continue library read',316,516,250,40);resume.Enabled=False
    close=add(forms.Button,'Close',780,516,200,40)
    def show_options():
        state['options']=producer.matching_options(selection,library_views=state['views'],assessment_scope=scope,package_ref=state['package'])
        for row in state['options']:
            combo=controls[row['canonical_slot_id']];combo.Items.Clear()
            for binding in row['options']:combo.Items.Add(binding['qualified_Use_ref']['use_id'])
            if len(row['options'])==1:combo.SelectedIndex=0
        available=all(row['options'] for row in state['options']);capture.Enabled=available
        status.Text=('Verify the listed uses. Capture saves the observed state; Analyze remains a separate Web action.' if available
            else 'A stored physical material/profile has no eligible use in this release. Choose its exact release or bind accepted library materials first.')
    def read_remaining():
        releases.Enabled=False;capture.Enabled=False;resume.Enabled=False
        try:
            if state['package'] is None:
                if state['pending'] is None:state['pending']=dict(query={'schema_version':'mas-material-library-releases-query/1.0'},operation_id=uuid.uuid4().hex)
                pending=state['pending'];value,_=transport.read_choices(endpoint=endpoint,scope=scope,query=pending['query'],operation_id=pending['operation_id'],directory=directory,replay=session.replay)
                state['pending']=None;state['releases']=value['releases'];releases.Items.Clear()
                for release in state['releases']:releases.Items.Add(release['label'])
                status.Text='Choose an accepted release.' if state['releases'] else 'No accepted release is available. Open Materials in MAS desktop to import a material ZIP or use an existing library.'
            else:
                for material in selection['snapshot']['materials']:
                    slot=material['payload']['canonical_slot_id']
                    if slot in state['views']:continue
                    if state['pending'] is None:state['pending']=dict(query=dict(schema_version='mas-material-library-query/1.0',package_ref=state['package'],canonical_slot_id=slot),operation_id=uuid.uuid4().hex)
                    pending=state['pending'];status.Text='Reading exact accepted material uses...';form.Refresh()
                    value,_=transport.read_choices(endpoint=endpoint,scope=scope,query=pending['query'],operation_id=pending['operation_id'],directory=directory,replay=session.replay)
                    state['views'][slot]=value;state['pending']=None
                show_options()
            releases.Enabled=True
        except Exception as error:
            status.Text=str(error);resume.Enabled=state['pending'] is not None and 'EXPLICIT_FRESH_OPERATION_REQUIRED' not in str(error)
    def release_selected(sender,event):
        index=int(releases.SelectedIndex)
        if index<0:return
        state['package']=deepcopy(state['releases'][index]['package_ref']);state['views']={};state['options']=[]
        for combo in controls.values():combo.Items.Clear()
        read_remaining()
    def perform(sender,event):
        capture.Enabled=False;attempted=False
        try:
            _capture_preflight(capture_callback,scope)
            chosen={row['canonical_slot_id']:row['options'][int(controls[row['canonical_slot_id']].SelectedIndex)]['qualified_Use_ref']['use_id']
                for row in state['options'] if int(controls[row['canonical_slot_id']].SelectedIndex)>=0}
            current=producer.inspect_current_selection(session,catalogue=catalogue)
            plan=producer.prepare_capture_plan(selection,current_selection=current,options=state['options'],selected_uses=chosen,assessment_scope=scope,catalogue=catalogue)
            source_guard(plan);attempted=True
            state['result']=capture_callback(plan,building_quantity_publication=deepcopy(owner.get('building_quantity_publication')))
            form.Close()
        except Exception as error:
            if attempted:
                state['result']=dict(status='CAPTURE_ACTION_OUTCOME_UNKNOWN',reason=str(error),error_type=type(error).__name__,
                    effects=deepcopy(getattr(error,'effects',None)),pending_capture_receipts=deepcopy(getattr(error,'pending_capture_receipts',None)),
                    new_capture_retried=False,analysis_started=False)
                form.Close()
            elif getattr(error,'pending_capture_receipts',None) is not None:
                state['result']=dict(status='CAPTURE_ORIGINAL_OPERATION_PENDING',reason=str(error),
                    pending_capture_receipts=deepcopy(error.pending_capture_receipts),new_capture_retried=False,analysis_started=False)
                form.Close()
            else:status.Text=str(error);capture.Enabled=True
    releases.SelectedIndexChanged+=release_selected;capture.Click+=perform
    resume.Click+=lambda sender,event:read_remaining();close.Click+=lambda sender,event:form.Close()
    form.Shown+=lambda sender,event:read_remaining()
    try:
        form.ShowDialog()
        return state['result'] if state['result'] is not None else dict(status='CLOSED_WITHOUT_CAPTURE',model_writes=0,
            analysis_started=False,pending_library_read=deepcopy(state['pending']))
    finally:form.Dispose()
