"""Broker-owned scope-exact cache layers; values do not confer qualification."""
from __future__ import annotations

from collections import OrderedDict
from contextlib import contextmanager
from dataclasses import dataclass
import threading


@dataclass
class _Entry:
    value: object
    size: int
    reservation: object
    closer: object
    users: int = 0
    retired: bool = False


class SharedEvidenceCache:
    LAYERS = ('source', 'qualification', 'result')

    def __init__(self, broker):
        self._broker = broker
        self._lock = threading.RLock()
        self._entries = OrderedDict()
        self._hits = {name: 0 for name in self.LAYERS}
        self._misses = dict(self._hits)
        self._closed = False

    def _key(self, layer, key):
        if layer not in self.LAYERS or not isinstance(key, tuple) or not key:
            raise ValueError('EXPLICIT_LAYER_AND_SCOPE_EXACT_KEY_REQUIRED')
        hash(key)
        return layer, key

    def _discard(self, key):
        entry = self._entries.pop(key)
        try:
            if entry.closer is not None:
                entry.closer()
        finally:
            entry.reservation.close()

    def evict_one(self):
        with self._lock:
            for key, entry in self._entries.items():
                if entry.users == 0:
                    self._discard(key)
                    return True
            return False

    def put(self, layer, key, value, *, byte_size, closer=None, reservation=None):
        from .resources import ResourceUnavailable
        cache_key = self._key(layer, key)
        if type(byte_size) is not int or byte_size < 0:
            raise ValueError('EXPLICIT_CACHE_BYTE_SIZE_REQUIRED')
        if byte_size > self._broker.limits.raw_cache_bytes:
            raise ResourceUnavailable('CACHE_ITEM_REQUIRES_STREAMING')
        with self._lock:
            if self._closed:
                raise ResourceUnavailable('RESOURCE_CACHE_CLOSED')
            if cache_key in self._entries:
                if self._entries[cache_key].value != value:
                    raise ValueError('IMMUTABLE_CACHE_KEY_CONTENT_CONFLICT')
                if closer is not None:
                    closer()
                if reservation is not None:
                    reservation.close()
                return
            if reservation is not None:
                if reservation._broker is not self._broker or reservation.kind != 'raw_cache_bytes' or reservation.amount != byte_size or reservation.closed:
                    raise ValueError('EXACT_SHARED_RAW_RESERVATION_REQUIRED')
                lease = reservation
            else:
                while True:
                    try:
                        lease = self._broker.raw_bytes(byte_size)
                        break
                    except ResourceUnavailable as error:
                        if error.code != 'RAW_BYTE_LIMIT' or not self.evict_one():
                            raise
            self._entries[cache_key] = _Entry(value, byte_size, lease, closer)

    @contextmanager
    def borrow(self, layer, key):
        cache_key = self._key(layer, key)
        with self._lock:
            entry = self._entries.get(cache_key)
            if entry is not None and entry.retired:
                entry = None
            if entry is None:
                self._misses[layer] += 1
            else:
                self._entries.move_to_end(cache_key)
                entry.users += 1
                self._hits[layer] += 1
        try:
            yield None if entry is None else entry.value
        finally:
            if entry is not None:
                with self._lock:
                    entry.users -= 1
                    if entry.users == 0 and entry.retired:
                        self._discard(cache_key)

    def invalidate_scope(self, scope):
        with self._lock:
            keys = [key for key, entry in self._entries.items() if key[1][0] == scope]
            for key in keys:
                if self._entries[key].users:
                    self._entries[key].retired = True
                else:
                    self._discard(key)

    def snapshot(self):
        with self._lock:
            return {'entries': len(self._entries), 'bytes': sum(row.size for row in self._entries.values()),
                    'borrowed': sum(row.users for row in self._entries.values()),
                    'hits': dict(self._hits), 'misses': dict(self._misses)}

    def close(self):
        from .resources import ResourceUnavailable
        with self._lock:
            if any(entry.users for entry in self._entries.values()):
                raise ResourceUnavailable('CACHE_BORROWS_STILL_ACTIVE')
            for key in tuple(self._entries):
                self._discard(key)
            self._closed = True
