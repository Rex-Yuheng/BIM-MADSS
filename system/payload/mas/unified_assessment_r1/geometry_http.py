"""Exact-hash geometry transport from the original published byte cache."""
import hashlib
import json
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def read_geometry(sha256, *, detail=False):
    from application_endpoints_r1 import current_owner_endpoint
    from standalone_core import loopback_http_opener
    kind = 'details' if detail else 'geometry'
    request = Request(current_owner_endpoint()["base_url"] + '/assessment/' + kind + '/' + sha256 + '.json',
        headers={"Accept": "application/json"}, method="GET")
    try:
        response = loopback_http_opener(_NoRedirect()).open(request, timeout=5)
    except HTTPError as error:
        response = error
    with response:
        raw = response.read(32 * 1024 * 1024 + 1)
        if len(raw) > 32 * 1024 * 1024 or response.headers.get_content_type() != "application/json":
            raise ValueError("BOUNDED_ORIGINAL_GEOMETRY_JSON_REQUIRED")
        if response.code == 200 and hashlib.sha256(raw).hexdigest() != sha256:
            raise ValueError("ORIGINAL_GEOMETRY_CONTENT_HASH_MISMATCH")
        if type(json.loads(raw)) is not dict:
            raise ValueError("ORIGINAL_GEOMETRY_OBJECT_REQUIRED")
        return response.code, raw
