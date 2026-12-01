"""Borrowed pure calls selected by the original Owner; no loader or fallback.

The injected port is a mechanism dependency, not an admission capability. This
module never constructs an Owner or turns a callback's assertion into Root,
review, release, execution or result qualification. Original custody and native
code-origin checks remain at the owning normal_loader boundary.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from .contracts import need, references, text


@dataclass(frozen=True)
class BorrowedFunction:
    function: Callable
    module: str
    symbol: str
    source_ref: dict
    selection_refs: tuple[dict, ...]


class OwnerCore:
    def __init__(self, functions):
        need(type(functions) is dict, "EXPLICIT_ORIGINAL_OWNER_CORE_PORTS_REQUIRED")
        self._functions = dict(functions)

    def invoke(self, key, /, *args, **kwargs):
        port = self.port(key)
        return port.function(*args, **kwargs)

    def port(self, key):
        need(key in self._functions, "CURRENT_BOUND_OWNER_FUNCTION_NOT_SUPPLIED:" + key)
        port = self._functions[key]
        need(isinstance(port, BorrowedFunction) and callable(port.function), "BORROWED_PURE_FUNCTION_REQUIRED")
        text(port.module)
        text(port.symbol)
        references([port.source_ref])
        references(port.selection_refs)
        # Exact Python class/module aliases can vary under the accepted loader.
        # The original loader verifies executable origin; a claimed ref here is
        # not native-origin proof and cannot establish scientific qualification.
        return port

    def provenance(self, key):
        port = self.port(key)
        return {"module": port.module, "symbol": port.symbol, "source_ref": port.source_ref,
            "original_selection_refs": list(port.selection_refs),
            "original_loader_origin_check_required": True, "qualification_created": False}
