"""Actual synthetic 10/100/1000 IO/resource measurements, never scientific evidence."""
import argparse
import ctypes
from ctypes import wintypes
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import tracemalloc

from ..adapter import intake_collection, recover_intake
from ..contracts import encoded
from ..resources import SharedResourceBroker
from .fixture_support import build_fixture


def process_observation():
    if os.name != 'nt':
        return {'native_process_handle_count': None, 'peak_process_working_set_bytes': None}
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    handle = kernel.GetCurrentProcess()
    count = wintypes.DWORD()
    kernel.GetProcessHandleCount.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
    if not kernel.GetProcessHandleCount(handle, ctypes.byref(count)):
        raise ctypes.WinError(ctypes.get_last_error())
    class Memory(ctypes.Structure):
        _fields_ = [('cb', wintypes.DWORD), ('PageFaultCount', wintypes.DWORD)] + [
            (name, ctypes.c_size_t) for name in ('PeakWorkingSetSize', 'WorkingSetSize', 'QuotaPeakPagedPoolUsage',
                'QuotaPagedPoolUsage', 'QuotaPeakNonPagedPoolUsage', 'QuotaNonPagedPoolUsage',
                'PagefileUsage', 'PeakPagefileUsage')]
    memory = Memory(); memory.cb = ctypes.sizeof(Memory)
    psapi = ctypes.WinDLL('psapi', use_last_error=True)
    psapi.GetProcessMemoryInfo.argtypes = (wintypes.HANDLE, ctypes.POINTER(Memory), wintypes.DWORD)
    if not psapi.GetProcessMemoryInfo(handle, ctypes.byref(memory), memory.cb):
        raise ctypes.WinError(ctypes.get_last_error())
    return {'native_process_handle_count': count.value, 'peak_process_working_set_bytes': memory.PeakWorkingSetSize}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--count', type=int, choices=(10, 100, 1000), required=True)
    parser.add_argument('--receipt', required=True)
    args = parser.parse_args()
    tracemalloc.start()
    initial_native = process_observation()
    timings, measurements = {}, {}
    start = time.perf_counter()
    broker = SharedResourceBroker()
    owner = None
    try:
        f = build_fixture(args.count, broker)
        owner = f['owner']
        timings['fixture_and_real_owner_constructor_seconds'] = time.perf_counter() - start
        measurements['constructor_payload_query_calls'] = owner.metrics['payload_reads']
        before_bytes = owner.metrics['bytes']
        at = time.perf_counter()
        page = owner.page(offset=max(0, args.count - 5), limit=5)
        timings['metadata_page_seconds'] = time.perf_counter() - at
        measurements['metadata_page_new_payload_bytes'] = owner.metrics['bytes'] - before_bytes
        assert measurements['metadata_page_new_payload_bytes'] == 0
        assert measurements['constructor_payload_query_calls'] == 0
        at = time.perf_counter()
        accepted = intake_collection(owner, f['request'], original_command_bytes=f['command'])
        timings['stream_intake_and_actual_owner_proof_seconds'] = time.perf_counter() - at
        assert accepted['promotions'] == 1 and accepted['copied_members'] == args.count
        measured_selected = min(args.count, 8)
        at = time.perf_counter()
        values = [owner.read_view('E_%06d' % i, domain='ENV') for i in range(measured_selected)]
        timings['selected_cold_views_seconds'] = time.perf_counter() - at
        payload_keys = [key for layer, key in broker.cache._entries if layer == 'source' and key[1].startswith('payload:')]
        assert {key[1] for key in payload_keys} == {'payload:E_%06d' % i for i in range(measured_selected)}
        at = time.perf_counter()
        hot = [owner.read_view('E_%06d' % i, domain='ENV') for i in range(measured_selected)]
        timings['selected_hot_views_and_native_replay_seconds'] = time.perf_counter() - at
        assert hot == values and all(value['scientific_ready'] is False for value in values)
        at = time.perf_counter()
        recovered = recover_intake(owner, f['request'], original_command_bytes=f['command'])
        timings['original_operation_read_only_recovery_seconds'] = time.perf_counter() - at
        assert recovered['promotions'] == recovered['copy_calls'] == 0
        measurements.update(actual_owner_metrics=dict(owner.metrics), original_fixture_operation_CAS_calls=f['operations'].cas_calls,
            input_payload_bytes=f['source_payload_bytes'], selected_payload_namespace_count=len(payload_keys),
            shared_broker_before_close=broker.snapshot(), native_process_before_close=process_observation())
        owner.close()
        measurements['shared_broker_after_owner_close'] = broker.snapshot()
        assert measurements['shared_broker_after_owner_close']['used'] == {'raw_cache_bytes': 0, 'file_leases': 0}
        measurements['python_tracemalloc_peak_bytes'] = tracemalloc.get_traced_memory()[1]
    finally:
        if owner is not None:
            owner.close()
        broker.close()
    timings['total_seconds'] = time.perf_counter() - start
    record = {'schema_version': 'mas-material-pipeline-actual-fixture-resource-measurement/1.0',
        'status': 'PASS', 'count': args.count, 'fixture_root': str(f['root']),
        'interpreter': sys.executable, 'python_version': sys.version,
        'initial_native_process': initial_native, 'final_native_process': process_observation(),
        'timings': timings, 'measurements': measurements,
        'labels': {'synthetic_fixture': True, 'science_ready': False, 'real_material_or_scientific_result': False,
            'actual_production_Owner_Store_Host_HTTP_solver_LLM': False, 'all_fixtures_retained': True,
            'actual_fixture_Owner_constructor': True, 'actual_Adapter_written_proof_verified_by_fixture_Owner': True}}
    target = Path(args.receipt)
    with target.open('xb') as output:
        output.write(encoded(record))
    print(json.dumps({'count': args.count, 'receipt': str(target), 'timings': timings,
        'peaks': measurements['shared_broker_before_close']['peaks'],
        'python_peak': measurements['python_tracemalloc_peak_bytes']}))


if __name__ == '__main__':
    main()
