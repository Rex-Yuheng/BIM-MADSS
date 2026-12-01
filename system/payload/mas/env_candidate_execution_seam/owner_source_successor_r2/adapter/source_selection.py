"""Select one exact software-only custody through the unchanged normal loader."""
from contextlib import contextmanager
import hashlib
import importlib
import importlib.metadata
from pathlib import Path
import sys

SOURCE_LOGICAL_ROOT = '.bounded/mas_original_owner_lifecycle_source_r4'
MANIFEST = 'UNIFIED_ENV_ENTRY_SUCCESSOR_CLOSURE_SOURCE_CANDIDATE_R1.json'
MANIFEST_SHA256 = 'f14a2bd9454ca55146008cbcac77456f31e7064cd7e4b1f6601135934a8268de'
MANIFEST_BYTES = 46657
PACKAGE_VERSION = '0.19-parameterized-original-owner-lifecycle-r4'
LOADER_SHA256 = '411362ed13e54c4af0c981b8adf8bbd58b5998fae8e4d38496f8eea0152f5f00'
PACKAGE_INIT_SHA256 = '00448671ec3a8571f2c174c64a5b61e273edeed30632b1942256de086e7fb5c8'


def need(condition, code):
    if not condition:
        raise ValueError(code)


@contextmanager
def without_bytecode():
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        yield
    finally:
        sys.dont_write_bytecode = previous


def select_backend(jsonschema_version=None):
    """Return the genuine normal loader and entry class, without a constructor.

    This fixed software selection supplies no installed acceptance, Store or
    execution permission. A different cached Source requires a fresh process.
    """
    version = jsonschema_version or importlib.metadata.version('jsonschema')
    need(type(version) is str and bool(version), 'EXACT_JSONSCHEMA_VERSION_REQUIRED')
    bridge = sys.modules.get('normal_entry_pool_bridge_r1')
    need(bridge is not None, 'SELECTED_SOURCE_INSTALLED_BRIDGE_REQUIRED')
    # Resolve logical software membership through the selected installation.
    # There is no developer-root fallback or assumed parent-directory depth.
    source_package = bridge.installed_software_path({
        'relative_path': SOURCE_LOGICAL_ROOT + '/' + MANIFEST,
        'sha256': MANIFEST_SHA256, 'bytes': MANIFEST_BYTES}).parent
    for relative, digest in (('mas_installed_product/__init__.py', PACKAGE_INIT_SHA256),
        ('mas_installed_product/installed_source_loader.py', LOADER_SHA256), (MANIFEST, MANIFEST_SHA256)):
        path = source_package / relative
        observed = path.lstat()
        need(path.is_file() and not path.is_symlink() and observed.st_nlink == 1 and
             not any(p.is_symlink() or p.is_junction() for p in (path, *path.parents)),
             'SELECTED_SOURCE_FILE_CUSTODY_UNAVAILABLE')
        need(hashlib.sha256(path.read_bytes()).hexdigest() == digest,
             'SELECTED_SOURCE_BOOTSTRAP_HASH_MISMATCH:' + relative)
    for logical, relative in (('mas_installed_product', 'mas_installed_product/__init__.py'),
        ('mas_installed_product.installed_source_loader', 'mas_installed_product/installed_source_loader.py')):
        cached = sys.modules.get(logical)
        if cached is not None:
            need(Path(getattr(cached, '__file__', '')).resolve() == (source_package / relative).resolve(),
                 'SELECTED_SOURCE_CACHED_ORIGIN_CONFLICT:' + logical)
    if str(source_package) not in sys.path:
        sys.path.insert(0, str(source_package))
    with without_bytecode():
        source = importlib.import_module('mas_installed_product.installed_source_loader')
        loader = source.LocalInstalledManifestImport(manifest_relative_path=MANIFEST,
            manifest_sha256=MANIFEST_SHA256, package_version=PACKAGE_VERSION, jsonschema_version=version)
        entry_class = loader.load_public_export('mas_installed_product.local_entry', 'LocalProjectBaselineEntry')
    return loader, entry_class, version
