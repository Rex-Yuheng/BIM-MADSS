import {request as httpRequest} from 'node:http';
import {agentRunProxyRoute, agentRunRequestGuard, parseAgentRunBody, AGENT_RUN_BODY_LIMIT} from './agent-run-model.mjs';

// Match the API response bound; the existing command-body bound remains separate.
export const AGENT_RUN_RESPONSE_LIMIT = 64 * 1024 * 1024;

// Installed only behind the admitted display source-custody wrapper. The fixed
// original API service keeps owner qualification and original Store ownership.
export function proxyAgentRunRequest(req, res, route, {expectedHost, request = httpRequest} = {}) {
  return new Promise(done => {
    let forwarded = false, settled = false;
    const finish = () => { if (!settled) { settled = true; done(); } };
    res.once('finish', finish); res.once('close', finish);
    const fail = (status, reason) => {
      if (res.writableEnded || res.destroyed) { finish(); return; }
      if (res.headersSent) { res.destroy(); finish(); return; }
      const raw = Buffer.from(JSON.stringify({status: 'unavailable', reason, write_outcome: forwarded && req.method === 'POST' ? 'unknown' : 'not_started'}));
      res.writeHead(status, {'Content-Type': 'application/json; charset=utf-8', 'Content-Length': raw.length, 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff'}); res.end(raw);
    };
    let exact;
    try { exact = agentRunProxyRoute(req.url); }
    catch (error) { fail(422, error.message); return; }
    if (!exact || !route?.agentRun || exact.path !== route.path || exact.method !== route.method || exact.operation !== route.operation) { fail(422, 'AGENT_RUN_EXACT_PROXY_ROUTE_REQUIRED'); return; }
    const denied = agentRunRequestGuard(req, expectedHost, exact);
    if (denied) { fail(denied.status, denied.reason); return; }
    const send = body => {
      let upstream;
      try {
        forwarded = true;
        upstream = request({hostname: '127.0.0.1', port: 44919, path: exact.path, method: exact.method, headers: {accept: 'application/json', ...(req.headers.origin ? {origin: req.headers.origin} : {}), ...(body ? {'content-type': 'application/json', 'content-length': body.length} : {})}}, response => {
          const chunks = []; let bytes = 0;
          response.on('data', chunk => { bytes += chunk.length; if (bytes > AGENT_RUN_RESPONSE_LIMIT) { response.destroy(); fail(503, 'AGENT_RUN_API_RESPONSE_TOO_LARGE'); } else chunks.push(chunk); });
          response.on('error', () => fail(503, 'AGENT_RUN_API_RESPONSE_UNCONFIRMED'));
          response.on('end', () => {
            if (bytes > AGENT_RUN_RESPONSE_LIMIT || res.writableEnded || res.destroyed) return;
            if (!response.headers['content-type']?.startsWith('application/json')) { fail(503, 'AGENT_RUN_API_JSON_REQUIRED'); return; }
            const raw = Buffer.concat(chunks);
            res.writeHead(response.statusCode, {'Content-Type': 'application/json; charset=utf-8', 'Content-Length': raw.length, 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff'}); res.end(raw);
          });
        });
        upstream.setTimeout(exact.method === 'GET' ? 5000 : 185000, () => upstream.destroy(Error('AGENT_RUN_API_TIMEOUT')));
        upstream.on('error', () => fail(503, 'AGENT_RUN_API_OUTCOME_UNCONFIRMED'));
        req.once('aborted', () => upstream.destroy()); upstream.end(body);
      } catch { fail(503, 'AGENT_RUN_API_OUTCOME_UNCONFIRMED'); }
    };
    if (exact.method === 'GET') { send(); return; }
    const chunks = []; let size = 0;
    req.on('data', chunk => { size += chunk.length; if (size > AGENT_RUN_BODY_LIMIT) fail(413, 'AGENT_RUN_COMMAND_TOO_LARGE'); else chunks.push(chunk); });
    req.once('end', () => {
      if (size > AGENT_RUN_BODY_LIMIT || res.writableEnded || res.destroyed) return;
      if (size !== Number(req.headers['content-length'])) { fail(422, 'AGENT_RUN_COMMAND_LENGTH_MISMATCH'); return; }
      const body = Buffer.concat(chunks);
      try { parseAgentRunBody(body.toString('utf8'), exact.operation); }
      catch (error) { fail(422, error.message); return; }
      send(body);
    });
    req.once('error', () => fail(422, 'AGENT_RUN_COMMAND_READ_FAILED'));
  });
}
