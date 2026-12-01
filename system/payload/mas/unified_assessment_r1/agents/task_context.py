"""One immutable input view for tools in one original Owner operation.

This is an in-process lifetime, not a release, database or admission cache.
The Owner verifies the saved freeze before creating it and replays its current
authority at each consumption seam. Ending the operation discards the view;
the next operation reads the original freeze again. No formula is selected or
evaluated here, and no source, unit, method or missing value is supplied.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
import hashlib
import json
import math
from types import MappingProxyType
from typing import Any


class JsonValueError(ValueError):
    pass


class FrozenObject(Mapping):
    """A JSON object whose children are also immutable."""
    __slots__ = ("_values",)

    def __init__(self, values):
        object.__setattr__(self, "_values", MappingProxyType(
            {name: frozen_json(value) for name, value in values.items()}))

    def __getitem__(self, key):
        return self._values[key]

    def __iter__(self):
        return iter(self._values)

    def __len__(self):
        return len(self._values)

    def __setattr__(self, name, value):
        raise TypeError("TASK_INPUT_IS_IMMUTABLE")

    def __delattr__(self, name):
        raise TypeError("TASK_INPUT_IS_IMMUTABLE")

    def __deepcopy__(self, memo):
        return self


class FrozenArray(Sequence):
    __slots__ = ("_values",)

    def __init__(self, values):
        object.__setattr__(self, "_values", tuple(frozen_json(value) for value in values))

    def __getitem__(self, key):
        return self._values[key]

    def __len__(self):
        return len(self._values)

    def __iter__(self):
        return iter(self._values)

    def __eq__(self, other):
        if not isinstance(other, (list, FrozenArray)):
            return False
        return len(self) == len(other) and all(left == right for left, right in zip(self, other))

    def __setattr__(self, name, value):
        raise TypeError("TASK_INPUT_IS_IMMUTABLE")

    def __delattr__(self, name):
        raise TypeError("TASK_INPUT_IS_IMMUTABLE")

    def __deepcopy__(self, memo):
        return self


def _scalar(value):
    if value is not None and type(value) not in (str, bool, int, float):
        raise JsonValueError("JSON_VALUE_REQUIRED")
    if type(value) is float and not math.isfinite(value):
        raise JsonValueError("CANONICAL_JSON_REQUIRED")
    return value


def detached_json(value: Any) -> Any:
    """Detach mutable JSON without an encode/decode round trip.

    Keep canonical key order and the old exact JSON types. The immutable
    counterparts are admitted only for in-process references made here.
    """
    if isinstance(value, (dict, FrozenObject)):
        if not all(type(key) is str for key in value):
            raise JsonValueError("JSON_OBJECT_KEYS_MUST_BE_STRINGS")
        return {key: detached_json(value[key]) for key in sorted(value)}
    if isinstance(value, (list, FrozenArray)):
        return [detached_json(child) for child in value]
    return _scalar(value)


def frozen_json(value: Any, *, _memo=None) -> Any:
    """Normalize once and retain shared source subtrees inside this task."""
    if isinstance(value, (FrozenObject, FrozenArray)):
        return value
    if not isinstance(value, (dict, list)):
        return _scalar(value)
    memo = {} if _memo is None else _memo
    key = id(value)
    if key in memo:
        if memo[key] is None:
            raise JsonValueError("JSON_CYCLE_NOT_SUPPORTED")
        return memo[key]
    # JSON cannot contain a cycle. A marker also refuses cycles deterministically.
    memo[key] = None
    if isinstance(value, dict):
        if not all(type(name) is str for name in value):
            raise JsonValueError("JSON_OBJECT_KEYS_MUST_BE_STRINGS")
        children = {name: frozen_json(child, _memo=memo) for name, child in value.items()}
        result = FrozenObject(children)
    else:
        result = FrozenArray(frozen_json(child, _memo=memo) for child in value)
    memo[key] = result
    return result


def json_default(value):
    """Only the two immutable JSON types may extend the JSON encoder."""
    if isinstance(value, FrozenObject):
        return dict(value)
    if isinstance(value, FrozenArray):
        return list(value)
    raise TypeError("JSON_VALUE_REQUIRED")


def _digest(value):
    raw = json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
        separators=(",", ":"), default=json_default).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


@dataclass(frozen=True)
class ToolInputContext:
    task: "TaskInputContext"
    role_id: str
    inputs: FrozenObject
    input_sha256: str

    @property
    def original_owner(self):
        return self.task.original_owner


class TaskInputContext:
    """Normalized immutable operands plus the existing original Owner reference.

    Structural validation is deliberately separate from Owner qualification.
    The caller supplies already-verified input; this object creates no grant.
    """
    __slots__ = ("command", "actual_inputs", "original_owner", "command_sha256", "_tool_inputs", "_sealed")

    def __init__(self, *, command, actual_inputs, original_owner):
        from .contracts import validate_command, require
        validated = validate_command(command)
        require(type(actual_inputs) is dict, "TASK_ACTUAL_INPUT_OBJECT_REQUIRED")
        require(actual_inputs.get("instance_refs") == validated["instance_refs"]
            and all(actual_inputs.get(name) == value for name, value in
                    validated["freeze_ref"]["identity"].items()), "TASK_FROZEN_IDENTITY_MISMATCH")
        require(original_owner is not None, "TASK_ORIGINAL_OWNER_REFERENCE_REQUIRED")
        memo = {}
        self.command = frozen_json(validated, _memo=memo)
        self.actual_inputs = frozen_json(actual_inputs, _memo=memo)
        self.original_owner = original_owner
        self.command_sha256 = _digest(self.command)
        self._tool_inputs = {}
        self._sealed = True

    def __setattr__(self, name, value):
        if getattr(self, "_sealed", False):
            raise TypeError("TASK_INPUT_IS_IMMUTABLE")
        object.__setattr__(self, name, value)

    def __delattr__(self, name):
        raise TypeError("TASK_INPUT_IS_IMMUTABLE")

    def matches(self, command):
        return self.command == command

    def tool_inputs(self, role_id, inputs):
        """Share one immutable role view; changed operands create another view.

        Role-specific inputs are selected by the owning port. Keeping the full
        source-native fields in that projection preserves Mode, instance,
        slot, permanent identity, version, quantity, unit, method and use.
        """
        from .contracts import require
        from .roles import registry_for
        require(role_id in registry_for(self.command) and isinstance(inputs, (dict, FrozenObject)),
                "TASK_ROLE_INPUT_OBJECT_REQUIRED")
        previous = self._tool_inputs.get(role_id)
        if previous is not None and previous.inputs == inputs:
            return previous
        value = frozen_json(inputs)
        view = ToolInputContext(self, role_id, value, _digest(value))
        self._tool_inputs[role_id] = view
        return view

    def borrow_tool_inputs(self, role_id, inputs):
        """Consume the observed view; a dispatch cannot silently replace it."""
        from .contracts import require
        view = self._tool_inputs.get(role_id)
        require(view is not None and view.inputs == inputs, "TASK_TOOL_INPUT_BINDING_MISMATCH")
        return view
