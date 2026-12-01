"""Candidate owner-injected custody policy; parsing is not independent acceptance.

Only the existing Store owner may supply raw and independently accepted digest.
No HTTP/config request wiring, filesystem writes, Store construction or discovery.
"""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import stat


def need(ok, code):
    if not ok:
        raise ValueError(code)


def pairs(rows):
    value = {}
    for key, item in rows:
        need(key not in value, 'CUSTODY_DUPLICATE_KEY')
        value[key] = item
    return value


@dataclass(frozen=True)
class ProductionCustodyPolicy:
    raw: bytes
    independently_accepted_sha256: str

    def document(self):
        need(type(self.raw) is bytes and 0 < len(self.raw), 'CUSTODY_BYTES')
        need(type(self.independently_accepted_sha256) is str and
             re.fullmatch('[a-f0-9]{64}', self.independently_accepted_sha256), 'CUSTODY_ACCEPTED_PIN')
        need(hashlib.sha256(self.raw).hexdigest() == self.independently_accepted_sha256, 'CUSTODY_PIN_DRIFT')
        d = json.loads(self.raw, object_pairs_hook=pairs,
                       parse_constant=lambda _: need(False, 'CUSTODY_NONFINITE'))
        need(type(d) is dict and set(d) == {'schema', 'decision', 'owner', 'root', 'store_id',
             'deployment_id', 'store_backup_boundary_id', 'scope_sha256', 'authority_anchor_sha256',
             'initialization', 'independent_continuity_receipt_sha256',
             'existing_store_binding'}, 'CUSTODY_SHAPE')
        need(d['schema'] == 'mas-production-store-custody/1.0-candidate' and
             d['decision'] == 'accepted_exact_single_store_custody' and
             d['owner'] == 'multi_agent_system', 'CUSTODY_OWNER_DECISION')
        need(d['initialization'] in ('existing_only', 'independently_authorized_new_store'), 'CUSTODY_INITIALIZATION')
        for key in ('store_id', 'deployment_id', 'store_backup_boundary_id'):
            need(type(d[key]) is str and bool(d[key]), 'CUSTODY_IDENTITY')
        for key in ('scope_sha256', 'authority_anchor_sha256', 'independent_continuity_receipt_sha256'):
            need(type(d[key]) is str and re.fullmatch('[a-f0-9]{64}', d[key]), 'CUSTODY_BINDING')
        return d

    def validate_root(self, root):
        d = self.document()
        need(type(d['root']) is str and '\\' not in d['root'], 'CUSTODY_ROOT_SYNTAX')
        approved = Path(d['root'])
        need(approved.is_absolute() and approved.as_posix() == d['root'] and
             '..' not in approved.parts and approved != Path(approved.anchor), 'CUSTODY_EXACT_ROOT')
        need(root == approved and root.resolve().as_posix() == d['root'], 'CUSTODY_ROOT_MISMATCH')
        need(not any(p.is_symlink() or p.is_junction() for p in (root, *root.parents)), 'CUSTODY_REPARSE')
        if d['initialization'] == 'existing_only':
            self._verify_existing(root, d)
        else:
            need(d['existing_store_binding'] is None, 'NEW_STORE_NO_EXISTING_BINDING')
            for name in self.FILES:
                need(not (root / name).exists(), 'NEW_STORE_CONFLICT')
        return d

    FILES = ('application.sqlite3', 'application.sqlite3.owner', 'application.sqlite3-journal',
             'application.sqlite3-wal', 'application.sqlite3-shm', 'store_identity.json')

    @staticmethod
    def identity_raw(d):
        # Durable identity excludes per-observation checkpoint and policy revision.
        identity = {k: d[k] for k in ('owner', 'root', 'store_id', 'deployment_id',
                    'store_backup_boundary_id', 'scope_sha256', 'authority_anchor_sha256')}
        identity['schema'] = 'mas-single-store-identity/1.0-candidate'
        return json.dumps(identity, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()

    def _verify_existing(self, root, d):
        binding = d['existing_store_binding']
        need(type(binding) is dict and set(binding) == {'identity_sha256', 'expected_checkpoint_sha256',
             'continuity_kind', 'genesis_authorization_id', 'independent_inventory_receipt_sha256',
             'files'}, 'EXISTING_STORE_BINDING_REQUIRED')
        need(binding['independent_inventory_receipt_sha256'] == d['independent_continuity_receipt_sha256'],
             'EXISTING_INDEPENDENT_INVENTORY_BINDING')
        expected = binding['expected_checkpoint_sha256']
        if expected is None:
            need(binding['continuity_kind'] == 'independently_authorized_genesis' and
                 type(binding['genesis_authorization_id']) is str and bool(binding['genesis_authorization_id']),
                 'EXISTING_STORE_GENESIS_NOT_ASSUMED')
        else:
            need(type(expected) is str and re.fullmatch('[a-f0-9]{64}', expected) and
                 binding['continuity_kind'] == 'independently_accepted_checkpoint' and
                 binding['genesis_authorization_id'] is None, 'EXISTING_CHECKPOINT_BINDING')
        identity = self.identity_raw(d)
        need(hashlib.sha256(identity).hexdigest() == binding['identity_sha256'], 'STORE_IDENTITY_DRIFT')
        need(type(binding['files']) is dict and set(binding['files']) == set(self.FILES), 'EXACT_STORE_INVENTORY')
        need(binding['files']['application.sqlite3'] is not None and
             binding['files']['application.sqlite3.owner'] is not None and
             binding['files']['store_identity.json'] is not None, 'EXISTING_IDENTITY_AND_DATABASE_REQUIRED')
        def stable_identity(info):
            # Compare each channel with itself; reading may update access time.
            return (info.st_dev, info.st_ino, info.st_mode, info.st_nlink,
                    info.st_size, info.st_mtime_ns, info.st_ctime_ns,
                    getattr(info, 'st_birthtime_ns', None))

        def file_entity(info):
            # Windows path stat and fd fstat need not give ctime the same meaning.
            need(info.st_ino != 0, 'STORE_FILE_ID_UNAVAILABLE')
            return (info.st_dev, info.st_ino, stat.S_IFMT(info.st_mode))

        observed_identity = None
        for name, expected_pin in binding['files'].items():
            p = root / name
            need(not p.is_symlink() and not p.is_junction(), 'STORE_INVENTORY_REPARSE')
            if expected_pin is None:
                need(not p.exists(), 'UNEXPECTED_STORE_SIDECAR')
                continue
            need(type(expected_pin) is dict and set(expected_pin) == {'bytes', 'sha256'} and
                 type(expected_pin['bytes']) is int and 0 <= expected_pin['bytes'],
                 'STORE_FILE_PIN')
            path_before = p.stat()
            need(stat.S_ISREG(path_before.st_mode) and path_before.st_nlink == 1 and
                 path_before.st_size == expected_pin['bytes'], 'STORE_INVENTORY_SIZE_OR_IDENTITY')
            h = hashlib.sha256()
            consumed = 0
            identity_parts = [] if name == 'store_identity.json' else None
            with p.open('rb') as handle:
                fd_before = os.fstat(handle.fileno())
                need(stat.S_ISREG(fd_before.st_mode) and fd_before.st_nlink == 1 and
                     fd_before.st_size == expected_pin['bytes'], 'STORE_OPENED_FILE_SIZE_OR_IDENTITY')
                need(file_entity(path_before) == file_entity(fd_before), 'STORE_OPENED_FILE_IDENTITY')
                while True:
                    block = handle.read(1024 * 1024)
                    if not block:
                        break
                    consumed += len(block)
                    need(consumed <= expected_pin['bytes'], 'STORE_INVENTORY_GROWTH')
                    h.update(block)
                    if identity_parts is not None:
                        identity_parts.append(block)
                fd_after = os.fstat(handle.fileno())
                need(stable_identity(fd_before) == stable_identity(fd_after), 'STORE_OPENED_FILE_DRIFT')
                path_after = p.stat()
                need(not p.is_symlink() and not p.is_junction(), 'STORE_INVENTORY_REPARSE')
                need(stable_identity(path_before) == stable_identity(path_after), 'STORE_INVENTORY_PATH_DRIFT')
                need(file_entity(path_after) == file_entity(fd_after), 'STORE_OPENED_FILE_IDENTITY')
                need(consumed == expected_pin['bytes'] and h.hexdigest() == expected_pin['sha256'],
                     'STORE_INVENTORY_DRIFT')
                if identity_parts is not None:
                    observed_identity = b''.join(identity_parts)
        need(observed_identity == identity, 'STORE_IDENTITY_BYTES')
        # Independent owner acceptance binds the inventory to its checkpoint.
        # No SQLite write/open here. Receiver authenticates the actual checkpoint
        # through the same Store connection before any admission/refresh.

    def before_database_open(self, root):
        d = self.document()
        if d['initialization'] == 'existing_only':
            self._verify_existing(root, d)
            return
        # The original owner lock is now held; only that lock file may exist.
        for name in self.FILES:
            if name != 'application.sqlite3.owner':
                need(not (root / name).exists(), 'NEW_STORE_CONFLICT_UNDER_OWNER_LOCK')
        need(not any(p.is_symlink() or p.is_junction() for p in (root, *root.parents)), 'CUSTODY_REPARSE')
        identity = self.identity_raw(d)
        with (root / 'store_identity.json').open('xb') as handle:
            need(handle.write(identity) == len(identity), 'STORE_IDENTITY_SHORT_WRITE')
            handle.flush()
            os.fsync(handle.fileno())
        # A failure afterwards leaves this immutable claim for explicit recovery;
        # no deletion, rerun of new-store policy, or identity replacement.
