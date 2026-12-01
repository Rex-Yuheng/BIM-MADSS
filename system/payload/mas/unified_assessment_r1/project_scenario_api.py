"""Forward selection and exact retained reads to the same original Owner."""
import asyncio
import json
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request as HttpRequest, build_opener
from fastapi import HTTPException, Request
from fastapi.responses import Response
from .assessment_command import _NoRedirect
from .project_scenario import SELECTION

KEYS = {'schema_version','request_id','project_id','assessment_session_id','method_ref','economic_profile_ref'}


def forward_original(raw, *, read_operation=False):
    from application_endpoints_r1 import current_owner_endpoint
    value = json.loads(raw)
    if read_operation:
        if (type(value) is not dict or set(value) != {'expected_owner_pid','expected_owner_session_id','operation','command','action'}
                or value['operation'] != 'unified_assessment_capture' or value['action'] not in ('read','release')
                or type(value['expected_owner_pid']) is not int or value['expected_owner_pid'] <= 0
                or type(value['expected_owner_session_id']) is not str or not value['expected_owner_session_id']):
            raise ValueError('EXACT_PROJECT_SCENARIO_ORIGINAL_OPERATION_READ_REQUIRED')
        command = value['command'];path = '/project-lifecycle/operation-read'
    else:
        command = value;path = '/assessment/scenario'
    if type(command) is not dict or set(command) != KEYS or command.get('schema_version') != SELECTION:
        raise ValueError('CLOSED_PROJECT_SCENARIO_SELECTION_REQUIRED')
    request = HttpRequest(current_owner_endpoint()['base_url'] + path, data=raw,
        headers={'Content-Type':'application/json','Accept':'application/json'},method='POST')
    try:
        response = build_opener(ProxyHandler({}),_NoRedirect()).open(request,timeout=50)
    except HTTPError as error:
        response = error
    with response:
        body = response.read(32*1024*1024+1)
        if len(body)>32*1024*1024 or response.headers.get_content_type()!='application/json' or type(json.loads(body)) is not dict:
            raise ValueError('BOUNDED_ORIGINAL_PROJECT_SCENARIO_RESPONSE_REQUIRED')
        return response.code,body


def install_routes(app):
    if any(getattr(route,'path',None) in ('/api/assessment/scenario','/api/assessment/scenario/operation') for route in app.router.routes):
        raise ValueError('PROJECT_SCENARIO_ROUTES_ALREADY_INSTALLED')
    async def forwarded(request,read_operation):
        if request.query_params or request.headers.get('content-type','').split(';')[0].strip()!='application/json':
            raise HTTPException(422,'PROJECT_SCENARIO_CLOSED_JSON_COMMAND_REQUIRED')
        raw=await request.body()
        if not 0<len(raw)<=16384:raise HTTPException(422,'PROJECT_SCENARIO_BOUNDED_COMMAND_REQUIRED')
        try:
            status,body=await asyncio.to_thread(forward_original,raw,read_operation=read_operation)
        except ValueError as error:
            raise HTTPException(422,str(error)) from error
        return Response(body,status_code=status,media_type='application/json',headers={'Cache-Control':'no-store'})
    @app.post('/api/assessment/scenario')
    async def select(request:Request):return await forwarded(request,False)
    @app.post('/api/assessment/scenario/operation')
    async def read(request:Request):return await forwarded(request,True)
    app.openapi_schema=None
    return app
