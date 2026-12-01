"""Read the installed, manifest-pinned catalogue; no mutable COL access."""
import hashlib
import json
from pathlib import Path, PurePosixPath


def load_catalogue(package_root):
    root = Path(package_root).resolve()
    manifest = json.loads((root / "catalogue_manifest.json").read_bytes())
    ref = manifest["catalogue"]
    relative = PurePosixPath(ref["path"])
    if relative.is_absolute() or ".." in relative.parts or "\\" in ref["path"]:
        raise ValueError("CATALOGUE_MANIFEST_RELATIVE_PATH_REQUIRED")
    target = root.joinpath(*relative.parts)
    if target.is_symlink() or not target.resolve().is_relative_to(root):
        raise ValueError("CATALOGUE_INSTALLATION_BOUNDARY")
    raw = target.read_bytes()
    if len(raw) != ref["bytes"] or hashlib.sha256(raw).hexdigest() != ref["sha256"]:
        raise ValueError("CATALOGUE_INSTALLED_PIN_MISMATCH")
    value = json.loads(raw)
    from .canonical_identity import validate_catalogue
    validate_catalogue(value)
    return value
