"""Bounded Report commands on the existing API and serial original Owner."""
import asyncio
import json
import re
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request as HttpRequest, build_opener

from fastapi import HTTPException, Request
from fastapi.responses import Response
from .assessment_command import _NoRedirect
from .agents.report_task import OPERATION, parse_command


def forward_original(raw, action):
    from application_endpoints_r1 import current_owner_endpoint
    value = json.loads(raw)
    if action == 'operation':
        if (type(value) is not dict or set(value) != {'expected_owner_pid', 'expected_owner_session_id', 'operation', 'command', 'action'}
                or value['operation'] != OPERATION or value['action'] not in ('read', 'release')
                or type(value['expected_owner_pid']) is not int or value['expected_owner_pid'] <= 0
                or type(value['expected_owner_session_id']) is not str
                or re.fullmatch('[a-f0-9]{32}', value['expected_owner_session_id']) is None):
            raise ValueError('EXACT_ORIGINAL_REPORT_OPERATION_REQUIRED')
        parse_command(value['command'])
        path = '/project-lifecycle/operation-read'
    else:
        parse_command(value)
        if action not in ('run', 'read'):
            raise ValueError('REPORT_EXPLICIT_ACTION_REQUIRED')
        path = '/assessment/report' + ('/read' if action == 'read' else '')
    request = HttpRequest(current_owner_endpoint()['base_url'] + path, data=raw,
                          headers={'Content-Type': 'application/json', 'Accept': 'application/json'}, method='POST')
    try:
        response = build_opener(ProxyHandler({}), _NoRedirect()).open(request, timeout=50)
    except HTTPError as error:
        response = error
    with response:
        body = response.read(32 * 1024 * 1024 + 1)
        if len(body) > 32 * 1024 * 1024 or response.headers.get_content_type() != 'application/json' or type(json.loads(body)) is not dict:
            raise ValueError('BOUNDED_ORIGINAL_REPORT_RESPONSE_REQUIRED')
        return response.code, body


def install_routes(app):
    async def forward(request, action):
        if request.query_params or request.headers.get('content-type', '').split(';')[0].strip() != 'application/json':
            raise HTTPException(422, 'REPORT_CLOSED_JSON_COMMAND_REQUIRED')
        raw = await request.body()
        if not 0 < len(raw) <= 16384:
            raise HTTPException(422, 'REPORT_BOUNDED_COMMAND_REQUIRED')
        try:
            status, body = await asyncio.to_thread(forward_original, raw, action)
        except (ValueError, KeyError, TypeError) as error:
            raise HTTPException(422, str(error)) from error
        return Response(body, status_code=status, media_type='application/json', headers={'Cache-Control': 'no-store'})

    @app.post('/api/assessment/report')
    async def run(request: Request):
        return await forward(request, 'run')

    @app.post('/api/assessment/report/read')
    async def read(request: Request):
        return await forward(request, 'read')

    @app.post('/api/assessment/report/operation')
    async def operation(request: Request):
        return await forward(request, 'operation')

    app.openapi_schema = None
    return app
