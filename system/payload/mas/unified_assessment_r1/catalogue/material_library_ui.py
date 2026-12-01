"""Explicit modal Revit library selection on the original native UI callback."""
import copy
import uuid
import re
from decimal import Decimal
from .canonical_capture import material_caption


def visible_text(value, default='Unknown'):
    text=str(value).strip() if value is not None else ''
    return default if not text or re.search(r'sha256|[0-9a-f]{32,}',text,re.I) else text


def material_presentation(row, choice, metadata):
    """Use cached display facts only; internal refs never become visible labels."""
    identity=row['record_ref']['permanent_id']
    name=visible_text(material_caption(metadata,permanent_id=identity,
        fallback=visible_text(row.get('display_label'),'Unknown material name')),'Unknown material name')
    width=metadata['registered_thickness']
    thickness=width['display_value']+' mm' if width['status']=='available' else 'Unknown thickness'
    def shown(fact):
        return visible_text(fact.get('value')) if fact.get('status')=='available' else 'Unknown (multiple declared values)' if fact.get('status')=='ambiguous' else 'Unknown'
    name_widths=re.findall(r'(?<![\d.])([0-9]+(?:[.,][0-9]+)?)\s*mm\b',name,re.I)
    repeated_width=width['status']=='available' and any(Decimal(value.replace(',','.'))==Decimal(width['value']) for value in name_widths)
    label=(name if identity in name else visible_text(identity)+' | '+name)+((' | '+thickness) if not repeated_width and not (name_widths and width['status']!='available') else '')
    lines=[visible_text(identity)+' · Source facts','Material record version: '+visible_text(row['record_ref'].get('record_version'))]
    if metadata['name']['status']!='available':lines.append('Material name: '+shown(metadata['name']))
    if width['status']!='available':lines.append('Registered thickness: '+shown(width))
    elif name_widths and not repeated_width:lines.append('Thickness discrepancy: source label '+', '.join(name_widths)+' mm; registered '+thickness)
    datasets=metadata['environment_datasets']
    if not datasets:
        lines.append('ENV dataset: Unknown')
    for index,environment in enumerate(datasets):
        prefix='ENV' if len(datasets)==1 else 'ENV '+str(index+1)
        lines.extend((prefix+' dataset UUID: '+shown(environment['dataset_uuid']),
            prefix+' dataset version: '+shown(environment['dataset_version']),prefix+' declared unit: '+shown(environment['declared_unit'])))
    lines.append('Service billing unit: '+shown(metadata['declared_unit']))
    for spec in metadata['specifications']:
        if spec['status']!='available' and spec['label'] in ('Density','Fire class','Material family'):continue
        if spec['status']=='available' and str(spec['value'])==name:continue
        lines.append(spec['label']+': '+shown(spec)+((' '+spec['unit']) if spec['status']=='available' and spec.get('unit') else ''))
    if row.get('evidence_maturity')=='user_provided':lines.append('Evidence: User-provided; not independently verified.')
    if choice['source_binding'] is None:lines.append('Source binding: Unavailable; review the exact imported record and permitted Use.')
    return {'label':label,'details':'\r\n'.join(lines)}


def selected_details(state, index):
    return state['presentations'][index]['details'] if 0<=index<len(state['presentations']) else 'Select a material to inspect its source facts.'


def open_existing_library(session, *, endpoint, directory):
    """Choose project adoption explicitly; reads never replace another release."""
    import clr
    clr.AddReference('System.Windows.Forms');clr.AddReference('System.Drawing')
    from System.Drawing import Point, Size
    from System.Windows.Forms import Form,FormStartPosition,Label,ListBox,Button,TextBox,ScrollBars,AutoScaleMode
    transport=session.modules['material_library_transport'];owner=transport.descriptor(endpoint)
    client=transport.NativeLibrarySelection(endpoint=endpoint,scope=owner['assessment_scope'],directory=directory,replay=session.replay)
    form=Form();form.Text='MAS | Project libraries';form.ClientSize=Size(1060,520)
    form.StartPosition=FormStartPosition.CenterScreen;form.AutoScaleMode=AutoScaleMode.Font;form.AutoScroll=True
    def add(kind,text,x,y,w,h):
        control=kind();control.Text=text;control.Location=Point(x,y);control.Size=Size(w,h);form.Controls.Add(control);return control
    add(Label,'Select an exact release. Using a release adds it to this project; other active releases stay selected.',16,16,1028,44)
    releases=add(ListBox,'',16,70,1028,230);releases.HorizontalScrollbar=True
    use=add(Button,'Use selected release',16,316,230,40)
    remove=add(Button,'Remove selected from project',258,316,270,40)
    refresh=add(Button,'Refresh libraries',540,316,210,40)
    read=add(Button,'Read original action',762,316,282,40)
    status=add(TextBox,'Read the available and active releases.',16,372,1028,82)
    status.Multiline=True;status.ReadOnly=True;status.ScrollBars=ScrollBars.Vertical
    close=add(Button,'Close',844,470,200,36)
    state={'management':None,'rows':[],'outcome':None,'busy':False}
    def controls(sender=None,event=None):
        index=int(releases.SelectedIndex);row=state['rows'][index] if 0<=index<len(state['rows']) else {}
        use.Enabled=not state['busy'] and not client.pending and row.get('actions',{}).get('use_existing') is True
        remove.Enabled=not state['busy'] and not client.pending and row.get('actions',{}).get('remove_from_project') is True
        refresh.Enabled=not state['busy'];read.Enabled=not state['busy'] and client.pending
    def refresh_rows(sender=None,event=None):
        try:
            management=client.capabilities();state['management']=management;state['rows']=management['libraries'];releases.Items.Clear()
            for row in state['rows']:
                ref=row['release_ref'];releases.Items.Add(visible_text(ref['package_id'])+' | '+visible_text(ref['package_version'])+' | '+('In project' if row['project_status']=='in_use' else 'Available' if row['status']=='available' else 'Retired'))
            status.Text=('An original project-library action is pending. Read it before another action.' if client.pending
                else 'Choose a release and an explicit action. Removing it detaches this project binding and preserves reference data and history.')
        except Exception as error:status.Text=visible_text(str(error),'The project-library read is unavailable.')
        finally:controls()
    def act(action=None):
        state['busy']=True;controls();status.Text='Waiting for the original project-library action. An unknown response keeps the same request.';form.Refresh()
        try:
            index=int(releases.SelectedIndex)
            if action is not None and not 0<=index<len(state['rows']):raise ValueError('Select an exact library release first.')
            observed=client.read() if action is None else client.start(state['management'],state['rows'][index],action=action)
            state['outcome']=observed
            if observed['release_acknowledged']:refresh_rows()
            response=observed['response'];status.Text=('Project-library action completed. Assess explicitly to update dependent results.'
                if observed['outcome']=='completed' else 'Project-library action rejected: '+visible_text(response.get('reason'))
                if observed['outcome']=='rejected' else 'The original project-library action remains unconfirmed. Read original action; do not submit it again.')
            if not observed['release_acknowledged']:status.Text+=' Original action custody remains pending; read it before another action.'
        except Exception as error:status.Text=visible_text(str(error),'The original action response is unavailable.')+(' Read original action; do not submit again.' if client.pending else '')
        finally:state['busy']=False;controls()
    releases.SelectedIndexChanged+=controls;refresh.Click+=refresh_rows
    use.Click+=lambda sender,event:act('use_existing');remove.Click+=lambda sender,event:act('remove_from_project')
    read.Click+=lambda sender,event:act();close.Click+=lambda sender,event:form.Close()
    form.Shown+=refresh_rows
    try:
        form.ShowDialog()
        return {'status':'PROJECT_LIBRARY_SELECTION_CLOSED','outcome':state['outcome'],'pending_library_action':client.pending,'model_writes':0}
    finally:form.Dispose()


def open_library(session, *, catalogue, endpoint, directory, source_guard, open_desktop=None):
    """Materials have one user entry: the installed MAS desktop."""
    if not callable(open_desktop):
        raise ValueError('MATERIALS_USE_INSTALLED_MAS_DESKTOP')
    session.replay()
    open_desktop()
    return {'status':'MATERIALS_DESKTOP_ACTIVATED','model_writes':0,'analysis_started':False}
