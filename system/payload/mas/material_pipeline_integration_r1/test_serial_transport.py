"""Physical loopback fixture of the actual Parent serial transport/journal.

The fixed production listener is never started. A fixture wire adapter binds an
ephemeral loopback port, retains the exact Source Host header, and delegates to
the real MaterialPipelineHttpServer.respond. No Parent transport/service/journal
function is patched. FakeOriginal supplies only legacy publication values; all
new save/queue/drain/transaction/readback/cache methods are actual Source.
"""
from __future__ import annotations

from concurrent.futures import Future
import hashlib
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import sys
import threading
import time
import unittest
import uuid

from material_pipeline_r1.resources import ResourceLimits, SharedResourceBroker
from .journal import OriginalStoreOptimizationJournal, canonical, digest
from .service import MaterialPipelineOwnerService
from .test_journal import FixtureAuthority, FixtureEntry
from .transport import MaterialPipelineHttpServer, drain_one_on_owner

INPUT_SHA256 = 'b' * 64
SAVE_ROUTE = '/material-pipeline/diagnostics/save'
READ_ROUTE = '/material-pipeline/diagnostics/' + INPUT_SHA256


class FakeOriginal:
    """Legacy read-only publication seam, never a new pipeline implementation."""
    fixture_only = True

    def __init__(self):
        self.authority, self.reason = None, 'EXPLICIT_LEGACY_FIXTURE_NOT_A_CURRENT_OWNER'
        self.public_runs, self.public_events = {}, {}
        self.public_preparations, self.public_start_dispositions = {}, {}
        self.collection_reads, self.context_reads, self.business_calls = [], [], []

    def read_collection(self):
        assert threading.current_thread() is threading.main_thread()
        self.collection_reads.append(threading.get_ident())
        return {'schema_version': 'mas-current-design-collection-read/0.1-source',
                'status': 'unavailable', 'maximum_walls': 3, 'walls': [],
                'default_wall_unique_id': None, 'fixture_only': True}

    @property
    def context_value(self):
        assert threading.current_thread() is threading.main_thread()
        self.context_reads.append(threading.get_ident())
        return {'schema_version': 'explicit-legacy-context-fixture/1.0',
                'status': 'unavailable', 'fixture_only': True}

    def handle(self, operation, payload):
        self.business_calls.append(operation)
        raise AssertionError('NO_LEGACY_BUSINESS_OR_SCIENTIFIC_CALL_ALLOWED')

    def publish_completed_agent_operation(self, *args):
        raise AssertionError('PIPELINE_COMPLETION_MUST_USE_ACTUAL_PARENT_IMPLEMENTATION')


class SerialTransportTests(unittest.TestCase):
    def setUp(self):
        self.main_thread = threading.get_ident()
        root = Path(os.environ['SERIAL_TRANSPORT_ARTIFACT_ROOT']).resolve()
        root.mkdir(parents=True, exist_ok=True)
        # Short leaf under the same authorized root: Windows MAX_PATH must not
        # turn a retained observation filename into a second, masking failure.
        self.artifact = root / ('case-' + digest(self._testMethodName)[:8] + '-' + uuid.uuid4().hex[:8])
        self.artifact.mkdir()
        self.entry = FixtureEntry()  # One already-open synthetic records/operations connection.
        self.authority = FixtureAuthority(self.entry)
        self.journal = OriginalStoreOptimizationJournal._fixture(existing_original_entry=self.entry,
            authority=self.authority, capability=self.authority.capability)
        self.broker = SharedResourceBroker(ResourceLimits(workers=1, queue=2))
        self.addCleanup(self.entry.db.close)
        self.addCleanup(self.broker.close)
        self.original = FakeOriginal()
        self.service = MaterialPipelineOwnerService._fixture(original=self.original, authority=self.authority,
            journals_by_input={INPUT_SHA256: self.journal}, shared_broker=self.broker)
        self.server = MaterialPipelineHttpServer()
        self.server.fixture_only = True  # Only the transport completion's explicit fixture label.
        self.report = {'schema_version': 'explicit-serial-lifecycle-diagnostic-fixture/1.0',
            'fixture_only': True, 'scientific_ready': False, 'project_runtime_admission_created': False,
            'missing': ['replacement_expenditure_price_source', 'exact_main_discount_context']}
        self.service.publish_lifecycle_diagnostic(input_sha256=INPUT_SHA256, diagnostic=self.report)
        self.server.publish_pipeline(self.service)
        self.sql, self.http, self.queue_returns, self.drains, self.client_threads = [], [], [], [], []
        self.client_results = []
        self.observer = threading.Condition()
        self.entry.db.set_trace_callback(lambda statement: self.sql.append({
            'thread': threading.get_ident(), 'statement': statement}))
        self.tables_before = self.entry.db.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()
        self.code_pins = {}
        for function in (MaterialPipelineHttpServer.respond, MaterialPipelineHttpServer._queue_agent_command,
                         MaterialPipelineOwnerService.handle, MaterialPipelineOwnerService.publish_completed_agent_operation,
                         OriginalStoreOptimizationJournal.save_lifecycle_diagnostic,
                         OriginalStoreOptimizationJournal.read_lifecycle_operation, drain_one_on_owner):
            path = Path(function.__code__.co_filename).resolve()
            raw = path.read_bytes()
            self.code_pins[function.__qualname__] = {'path': path.as_posix(), 'line': function.__code__.co_firstlineno,
                'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
        self.wire, self.wire_thread = None, None
        self._start_fixture_wire()

    def _start_fixture_wire(self):
        source, case = self.server, self
        queue_code = MaterialPipelineHttpServer._queue_agent_command.__code__

        class WireHandler(BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'

            def log_message(self, *_):
                pass

            def reply(self, status, raw):
                self.send_response(status)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self.send_header('Content-Length', str(len(raw)))
                self.send_header('Connection', 'close')
                self.send_header('Cache-Control', 'no-store')
                self.end_headers()
                self.close_connection = True
                if self.command != 'HEAD':
                    self.wfile.write(raw)
                with case.observer:
                    case.http.append({'thread': threading.get_ident(), 'method': self.command,
                        'path': self.path, 'status': status, 'response_bytes': len(raw),
                        'response_sha256': hashlib.sha256(raw).hexdigest()})
                    case.observer.notify_all()

            def dispatch(self):
                # Observe the actual unmodified inherited method's returned
                # Future on each HTTP thread; no wrapper/fake of that method.
                def profile(frame, event, value):
                    if event == 'return' and frame.f_code is queue_code and isinstance(value, Future):
                        with case.observer:
                            case.queue_returns.append({'future': value, 'thread': threading.get_ident()})
                            case.observer.notify_all()
                sys.setprofile(profile)
                try:
                    source.respond(self)
                finally:
                    sys.setprofile(None)

            do_GET = do_HEAD = do_POST = dispatch

        self.wire = ThreadingHTTPServer(('127.0.0.1', 0), WireHandler)
        self.wire.daemon_threads = True
        self.wire_thread = threading.Thread(target=self.wire.serve_forever,
            name='explicit-material-pipeline-loopback-fixture', daemon=True)
        self.wire_thread.start()
        self.assertIsNone(self.server._server)  # Fixed 54949 production start was not called.

    def tearDown(self):
        # Only explicit fixture Futures/sockets are settled/closed. No files are
        # removed and no installed service, process or Owner is stopped.
        for record in self.server._agent_command_records.values():
            if not record['future'].done():
                record['future'].cancel()
        if self.wire is not None:
            self.wire.shutdown()
            self.wire.server_close()
        if self.wire_thread is not None:
            self.wire_thread.join(timeout=5)
        for thread in self.client_threads:
            thread.join(timeout=6)
        facts = {'fixture_only': True, 'fixed_production_listener_started': False,
            'ephemeral_fixture_listener': self.wire.server_address if self.wire else None,
            'main_thread': self.main_thread, 'actual_code_refs': self.code_pins,
            'test_name': self._testMethodName,
            'HTTP_observations': self.http, 'queue_method_returns': [
                {'thread': row['thread'], 'future_object_id': id(row['future'])} for row in self.queue_returns],
            'drains': self.drains, 'SQL_trace': self.sql,
            'record_count': self.entry.db.execute('SELECT COUNT(*) FROM records').fetchone()[0],
            'operation_count': self.entry.db.execute('SELECT COUNT(*) FROM operations').fetchone()[0],
            'diagnostic_publication': self.service.public_diagnostics,
            'pipeline_publication': self.service.public_pipeline_status,
            'legacy_business_calls': self.original.business_calls,
            'client_outcomes': [{'done': future.done(),
                'error': repr(future.exception()) if future.done() and future.exception() else None}
                for future in self.client_results],
            'production_Store_reads': 0, 'production_Store_writes': 0,
            'scientific_Owner_calls': 0, 'Host_calls': 0, 'formal_solver_runs': 0, 'LLM_calls': 0}
        with (self.artifact / 'OBSERVATION.json').open('xb') as stream:
            stream.write(canonical(facts))
        self.broker.close()
        self.entry.db.close()

    def command(self, request_id='explicit-serial-fixture-save'):
        return {'schema_version': 'mas-save-lifecycle-diagnostic-command/1.0', 'request_id': request_id,
                'input_sha256': INPUT_SHA256, 'expected_diagnostic_sha256': digest(self.report)}

    def request(self, method, path, command=None):
        raw = canonical(command) if command is not None else None
        connection = HTTPConnection('127.0.0.1', self.wire.server_address[1], timeout=6)
        try:
            connection.request(method, path, body=raw,
                headers={'Host': '127.0.0.1:54949', 'Origin': 'http://127.0.0.1:43808',
                         'Content-Type': 'application/json'})
            response = connection.getresponse()
            body = response.read()
            return response.status, json.loads(body) if body else None, body
        finally:
            connection.close()

    def concurrent_posts(self, command, count=4):
        barrier, results = threading.Barrier(count), [Future() for _ in range(count)]
        self.client_results.extend(results)
        def actor(index):
            try:
                barrier.wait(timeout=5)
                results[index].set_result(self.request('POST', SAVE_ROUTE, command))
            except BaseException as error:
                results[index].set_exception(error)
        for index in range(count):
            thread = threading.Thread(target=actor, args=(index,), name='explicit-fixture-http-' + str(index))
            self.client_threads.append(thread)
            thread.start()
        return results

    def wait_queue_returns(self, count):
        end = time.monotonic() + 5
        with self.observer:
            while len(self.queue_returns) < count and time.monotonic() < end:
                self.observer.wait(timeout=max(0, end - time.monotonic()))
        self.assertEqual(len(self.queue_returns), count, 'Actual _queue_agent_command returns were not observed')

    def serial_drain(self):
        self.assertEqual(threading.get_ident(), self.main_thread)
        self.assertTrue(drain_one_on_owner(server=self.server, service=self.service))
        self.drains.append({'thread': threading.get_ident(), 'processed': True})

    def assert_one_original_save(self):
        self.assertEqual(self.entry.db.execute('SELECT COUNT(*) FROM records').fetchone()[0], 1)
        self.assertEqual(self.entry.db.execute('SELECT COUNT(*) FROM operations').fetchone()[0], 1)
        self.assertIs(self.journal.db, self.entry.db)
        self.assertEqual(self.tables_before, self.entry.db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall())
        inserts = [row for row in self.sql if row['statement'].lstrip().upper().startswith('INSERT')]
        self.assertEqual(len(inserts), 2)  # One records row + one operations row, one transaction.
        self.assertTrue(all(row['thread'] == self.main_thread for row in self.sql))
        self.assertTrue(any(row['statement'].strip().upper() == 'COMMIT' for row in self.sql))
        self.assertEqual(self.original.business_calls, [])
        self.assertTrue(self.server.commands.empty())

    def assert_GET_is_publication_only(self):
        changes, traces = self.entry.db.total_changes, len(self.sql)
        broker_writes = self.broker.snapshot()['counts']['writer_calls']
        legacy_reads = (len(self.original.collection_reads), len(self.original.context_reads))
        results = [Future() for _ in range(3)]
        self.client_results.extend(results)
        def reader(index):
            try:
                results[index].set_result((self.request('GET', READ_ROUTE),
                    self.request('GET', '/material-pipeline/status'), self.request('HEAD', READ_ROUTE)))
            except BaseException as error:
                results[index].set_exception(error)
        for index in range(3):
            thread = threading.Thread(target=reader, args=(index,), name='explicit-fixture-read-' + str(index))
            self.client_threads.append(thread); thread.start()
        for future in results:
            diagnostic, status, head = future.result(timeout=6)
            self.assertEqual(diagnostic[0], 200)
            self.assertEqual(diagnostic[1]['save_status'], 'saved')
            self.assertEqual(diagnostic[1]['diagnostic_sha256'], digest(self.report))
            self.assertEqual(status[0], 200)
            self.assertFalse(status[1]['formal_search_runtime_enabled'])
            self.assertEqual(head[0], 200); self.assertEqual(head[2], b'')
        self.assertEqual(self.entry.db.total_changes, changes)
        self.assertEqual(len(self.sql), traces)
        self.assertEqual(self.broker.snapshot()['counts']['writer_calls'], broker_writes)
        self.assertEqual(legacy_reads, (len(self.original.collection_reads), len(self.original.context_reads)))
        self.assertTrue(self.server.commands.empty())

    def test_concurrent_same_ID_uses_one_actual_Future_and_mainthread_transaction(self):
        clients = self.concurrent_posts(self.command())
        self.wait_queue_returns(4)
        self.assertEqual(self.server.commands.qsize(), 1)
        actual = self.queue_returns[0]['future']
        self.assertTrue(all(row['future'] is actual for row in self.queue_returns))
        self.assertFalse(actual.done())
        self.assertTrue(all(row['thread'] != self.main_thread for row in self.queue_returns))
        self.serial_drain()
        replies = [future.result(timeout=6) for future in clients]
        self.assertTrue(all(row[0] == 200 for row in replies))
        self.assertTrue(all(row[2] == replies[0][2] for row in replies))
        record = self.server._agent_command_records[('pipeline_save_diagnostic', self.command()['request_id'])]
        self.assertEqual(record['view']['publication_status'], 'published_original_owner_read')
        self.assert_one_original_save()
        self.assert_GET_is_publication_only()

    def test_same_ID_different_content_refuses_without_second_queue_or_write(self):
        clients = self.concurrent_posts(self.command(), count=1)
        self.wait_queue_returns(1)
        self.serial_drain()
        self.assertEqual(clients[0].result(timeout=6)[0], 200)
        before = (self.entry.db.total_changes, self.broker.snapshot()['counts']['writer_calls'])
        changed = dict(self.command(), expected_diagnostic_sha256='c' * 64)
        status, value, _ = self.request('POST', SAVE_ROUTE, changed)
        self.assertEqual(status, 409)
        self.assertEqual(value['reason'], 'EIGHT_AGENT_OPERATION_IDEMPOTENCY_CONFLICT')
        self.assertEqual(len(self.server._agent_command_records), 1)
        self.assertTrue(self.server.commands.empty())
        self.assertEqual(before, (self.entry.db.total_changes, self.broker.snapshot()['counts']['writer_calls']))
        self.assert_one_original_save()

    def test_after_commit_response_loss_keeps_failed_Future_but_publishes_original_record(self):
        self.entry.owner.lose_next_response = True  # Existing Original transaction fixture's supported fault.
        clients = self.concurrent_posts(self.command(), count=3)
        self.wait_queue_returns(3)
        actual = self.queue_returns[0]['future']
        self.assertTrue(all(row['future'] is actual for row in self.queue_returns))
        self.serial_drain()
        replies = [future.result(timeout=6) for future in clients]
        self.assertTrue(all(row[0] == 503 for row in replies))
        self.assertTrue(all(row[2] == replies[0][2] for row in replies))
        self.assertIsNone(actual.exception())  # Failure is the actual original non-2xx Future result.
        record = self.server._agent_command_records[('pipeline_save_diagnostic', self.command()['request_id'])]
        self.assertEqual(record['view']['outcome'], 'failed')
        self.assertEqual(record['view']['original_http_status'], 503)
        self.assertEqual(record['view']['publication_status'], 'published_original_owner_read')
        self.assertFalse(record['view']['retry_authorized'])
        self.assertEqual(self.service.public_diagnostics[INPUT_SHA256]['save_status'], 'saved')
        disposition = self.service.public_diagnostics[INPUT_SHA256]['original_operation_disposition']
        self.assertEqual(disposition['request_id'], self.command()['request_id'])
        self.assertTrue(disposition['recorded_by_original_store'])
        self.assertFalse(disposition['retry_authorized'])
        self.assertEqual(disposition['response_outcome'], 'failed')
        self.assertEqual(disposition['original_http_status'], 503)
        self.assertEqual(disposition['original_response_pin'], record['view']['original_response_pin'])
        # The HTTP failure is retained alongside, rather than substituted for,
        # the original committed save disposition in the actual GET cache.
        self.assertEqual(self.request('GET', READ_ROUTE)[1]['original_operation_disposition'], disposition)
        before = (self.entry.db.total_changes, self.broker.snapshot()['counts']['writer_calls'])
        repeated = self.concurrent_posts(self.command(), count=2)
        self.wait_queue_returns(5)
        self.assertTrue(all(row['future'] is actual for row in self.queue_returns))
        self.assertTrue(all(future.result(timeout=6)[0] == 503 for future in repeated))
        self.assertEqual(before, (self.entry.db.total_changes, self.broker.snapshot()['counts']['writer_calls']))
        self.assert_one_original_save()
        self.assert_GET_is_publication_only()


if __name__ == '__main__':
    unittest.main(verbosity=2)
