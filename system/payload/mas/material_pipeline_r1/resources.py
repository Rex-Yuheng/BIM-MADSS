"""One injected process resource budget; this object grants no owner authority."""
from __future__ import annotations

from collections import deque
from concurrent.futures import Future
from dataclasses import dataclass, fields
import threading
from typing import Callable


class ResourceUnavailable(RuntimeError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class ResourceLimits:
    workers: int = 2
    queue: int = 4
    writers: int = 1
    raw_cache_bytes: int = 64 * 1024 * 1024
    file_leases: int = 64

    def __post_init__(self):
        for item in fields(self):
            value = getattr(self, item.name)
            if type(value) is not int or value < (0 if item.name == 'queue' else 1):
                raise ValueError('INVALID_RESOURCE_LIMIT_' + item.name.upper())

    def constrained(self, other=None):
        baseline = ResourceLimits()
        operands = (self, baseline) if other is None else (self, baseline, other)
        return ResourceLimits(**{item.name: min(getattr(value, item.name) for value in operands)
                                 for item in fields(self)})


class _Reservation:
    def __init__(self, broker, kind, amount):
        self._broker, self.kind, self.amount, self.closed = broker, kind, amount, False

    def close(self):
        with self._broker._condition:
            if not self.closed:
                self._broker._used[self.kind] -= self.amount
                self.closed = True
                self._broker._condition.notify_all()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


class SharedResourceBroker:
    """Root composes exactly one instance and injects it into all consumers.

    No Store object is created. writer_call is a same-thread mutex, so original
    Store thread/scope checks stay in its supplied callback. Path A stops new
    background submissions and queued dispatch, while active calls may settle.
    """
    def __init__(self, limits=ResourceLimits(), *, existing_limits=None):
        self.limits = limits.constrained(existing_limits)
        self._condition = threading.Condition(threading.RLock())
        self._writer_lock = threading.Lock()
        self._queue = deque()
        self._closed, self._path_a, self._active, self._writers = False, False, 0, 0
        self._used = {'raw_cache_bytes': 0, 'file_leases': 0}
        self._peaks = {'workers': 0, 'queue': 0, 'writers': 0, 'raw_cache_bytes': 0, 'file_leases': 0}
        self._counts = {'submitted': 0, 'completed': 0, 'failed': 0, 'cancelled': 0,
                        'writer_calls': 0, 'writer_failures': 0}
        self._writer_thread = None
        from .cache import SharedEvidenceCache
        self.cache = SharedEvidenceCache(self)
        self._threads = tuple(threading.Thread(target=self._worker, name='material-shared-worker-%d' % i,
                                               daemon=True) for i in range(self.limits.workers))
        for thread in self._threads:
            thread.start()

    @property
    def path_a_active(self):
        with self._condition:
            return self._path_a

    def set_path_a_active(self, active):
        if type(active) is not bool:
            raise TypeError('EXPLICIT_PATH_A_BOOLEAN_REQUIRED')
        with self._condition:
            self._path_a = active
            self._condition.notify_all()

    def submit_background(self, fn: Callable, *args, **kwargs):
        if not callable(fn):
            raise TypeError('BACKGROUND_CALLABLE_REQUIRED')
        with self._condition:
            if self._closed:
                raise ResourceUnavailable('RESOURCE_BROKER_CLOSED')
            if self._path_a:
                raise ResourceUnavailable('PATH_A_PRIORITY_ACTIVE')
            if len(self._queue) >= self.limits.queue:
                raise ResourceUnavailable('BACKGROUND_QUEUE_FULL')
            future = Future()
            self._queue.append((future, fn, args, kwargs))
            self._counts['submitted'] += 1
            self._peaks['queue'] = max(self._peaks['queue'], len(self._queue))
            self._condition.notify()
            return future

    def _worker(self):
        while True:
            with self._condition:
                while not self._closed and (not self._queue or self._path_a):
                    self._condition.wait()
                if self._closed and not self._queue:
                    return
                if self._closed and self._path_a:
                    return
                future, fn, args, kwargs = self._queue.popleft()
                if not future.set_running_or_notify_cancel():
                    self._counts['cancelled'] += 1
                    continue
                self._active += 1
                self._peaks['workers'] = max(self._peaks['workers'], self._active)
            try:
                result = fn(*args, **kwargs)
            except BaseException as error:
                with self._condition:
                    self._counts['failed'] += 1
                future.set_exception(error)
            else:
                with self._condition:
                    self._counts['completed'] += 1
                future.set_result(result)
            finally:
                with self._condition:
                    self._active -= 1
                    self._condition.notify_all()

    def writer_call(self, fn: Callable, *args, **kwargs):
        if not callable(fn):
            raise TypeError('ORIGINAL_WRITER_CALLABLE_REQUIRED')
        if self._writer_thread == threading.get_ident():
            raise ResourceUnavailable('NESTED_WRITER_CALL_FORBIDDEN')
        with self._writer_lock:
            with self._condition:
                if self._closed:
                    raise ResourceUnavailable('RESOURCE_BROKER_CLOSED')
                self._writers += 1
                self._writer_thread = threading.get_ident()
                self._counts['writer_calls'] += 1
                self._peaks['writers'] = max(self._peaks['writers'], self._writers)
            try:
                return fn(*args, **kwargs)
            except BaseException:
                with self._condition:
                    self._counts['writer_failures'] += 1
                raise
            finally:
                with self._condition:
                    self._writers -= 1
                    self._writer_thread = None

    def _reserve(self, kind, amount):
        if type(amount) is not int or amount < 0:
            raise ValueError('NONNEGATIVE_RESOURCE_AMOUNT_REQUIRED')
        with self._condition:
            if self._closed:
                raise ResourceUnavailable('RESOURCE_BROKER_CLOSED')
            if self._used[kind] + amount > getattr(self.limits, kind):
                raise ResourceUnavailable('FILE_LEASE_LIMIT' if kind == 'file_leases' else 'RAW_BYTE_LIMIT')
            self._used[kind] += amount
            self._peaks[kind] = max(self._peaks[kind], self._used[kind])
            return _Reservation(self, kind, amount)

    def file_lease(self):
        return self._reserve('file_leases', 1)

    def raw_bytes(self, amount):
        return self._reserve('raw_cache_bytes', amount)

    def snapshot(self):
        with self._condition:
            result = {'limits': {item.name: getattr(self.limits, item.name) for item in fields(self.limits)},
                      'path_a_active': self._path_a, 'closed': self._closed, 'active_workers': self._active,
                      'queued': len(self._queue), 'active_writers': self._writers,
                      'used': dict(self._used), 'peaks': dict(self._peaks), 'counts': dict(self._counts),
                      'authority_created': False}
        # Cache reservations take cache lock before broker lock. Do not invert
        # that order while collecting observations from another thread.
        result['cache'] = self.cache.snapshot()
        return result

    def close(self, *, wait=True, cancel_pending=True):
        with self._condition:
            self._closed = True
            if cancel_pending:
                while self._queue:
                    future, *_ = self._queue.popleft()
                    if future.cancel():
                        self._counts['cancelled'] += 1
            self._path_a = False
            self._condition.notify_all()
        if wait:
            for thread in self._threads:
                if thread is threading.current_thread():
                    raise ResourceUnavailable('WORKER_CANNOT_JOIN_OWN_BROKER')
                thread.join()
        self.cache.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
