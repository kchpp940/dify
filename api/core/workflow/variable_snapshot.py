from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from typing import Any, Protocol, TypedDict

from graphon.variables.segments import Segment

from .variable_prefixes import (
    CONVERSATION_VARIABLE_NODE_ID,
    ENVIRONMENT_VARIABLE_NODE_ID,
    SYSTEM_VARIABLE_NODE_ID,
)


class _VariablePoolReader(Protocol):
    def get(self, selector: Sequence[str], /) -> Segment | None: ...

    def get_by_prefix(self, prefix: str, /) -> Mapping[str, object]: ...


class VariableSnapshotItem(TypedDict):
    path: str
    type: str
    preview: str
    value_length: int | None


class VariableSnapshot(TypedDict):
    node_id: str
    variables: list[VariableSnapshotItem]


MAX_PREVIEW_LENGTH = 200
MAX_LIST_PREVIEW_ITEMS = 10
MAX_DICT_PREVIEW_ITEMS = 10


def _get_segment_value(segment: object) -> Any:
    """Extract the value from a segment or object."""
    if hasattr(segment, "value"):
        return segment.value
    return segment


def _get_segment_type(value: Any) -> str:
    """Get the type name of a value for display."""
    if value is None:
        return "null"
    if isinstance(value, str):
        return "string"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    return type(value).__name__


def _get_value_length(value: Any) -> int | None:
    """Get the length of a value if applicable."""
    if isinstance(value, (str, list, dict)):
        return len(value)
    return None


def _truncate_string(s: str, max_length: int) -> str:
    """Truncate a string to max_length with ellipsis if needed."""
    if len(s) <= max_length:
        return s
    return s[: max_length - 3] + "..."


def _format_value_preview(value: Any) -> str:
    """Format a value into a human-readable preview string."""
    if value is None:
        return "null"

    if isinstance(value, str):
        return _truncate_string(json.dumps(value, ensure_ascii=False), MAX_PREVIEW_LENGTH)

    if isinstance(value, bool):
        return "true" if value else "false"

    if isinstance(value, (int, float)):
        preview = str(value)
        if len(preview) > MAX_PREVIEW_LENGTH:
            return _truncate_string(preview, MAX_PREVIEW_LENGTH)
        return preview

    if isinstance(value, list):
        if not value:
            return "[]"
        item_previews = []
        for i, item in enumerate(value[:MAX_LIST_PREVIEW_ITEMS]):
            item_previews.append(_format_value_preview(item))
        result = ", ".join(item_previews)
        if len(value) > MAX_LIST_PREVIEW_ITEMS:
            result += f", ... ({len(value)} items total)"
        return f"[{result}]"

    if isinstance(value, dict):
        if not value:
            return "{}"
        item_previews = []
        for i, (k, v) in enumerate(value.items()):
            if i >= MAX_DICT_PREVIEW_ITEMS:
                break
            key_preview = json.dumps(str(k), ensure_ascii=False)
            val_preview = _format_value_preview(v)
            item_previews.append(f"{key_preview}: {val_preview}")
        result = ", ".join(item_previews)
        if len(value) > MAX_DICT_PREVIEW_ITEMS:
            result += f", ... ({len(value)} keys total)"
        return f"{{{result}}}"

    preview = str(value)
    if len(preview) > MAX_PREVIEW_LENGTH:
        return _truncate_string(preview, MAX_PREVIEW_LENGTH)
    return preview


def _build_snapshot_item(*, path: str, value: Any) -> VariableSnapshotItem:
    """Build a single variable snapshot item."""
    actual_value = _get_segment_value(value)
    return VariableSnapshotItem(
        path=path,
        type=_get_segment_type(actual_value),
        preview=_format_value_preview(actual_value),
        value_length=_get_value_length(actual_value),
    )


def capture_variable_snapshot(
    variable_pool: _VariablePoolReader,
    node_id: str,
    *,
    include_system_vars: bool = False,
    include_env_vars: bool = False,
    include_conversation_vars: bool = False,
) -> list[VariableSnapshot]:
    """
    Capture a snapshot of variables visible to a node.

    This function collects variables from:
    - The specified node's own outputs
    - System variables (sys.*) - optional, default False
    - Environment variables (env.*) - optional, default False
    - Conversation variables (conversation.*) - optional, default False

    Args:
        variable_pool: The variable pool to read from
        node_id: The ID of the node to capture variables for
        include_system_vars: Whether to include system variables
        include_env_vars: Whether to include environment variables
        include_conversation_vars: Whether to include conversation variables

    Returns:
        A list of VariableSnapshot objects, one per node prefix.
    """
    snapshots: list[VariableSnapshot] = []

    node_vars = variable_pool.get_by_prefix(node_id)
    if node_vars:
        node_snapshot = VariableSnapshot(
            node_id=node_id,
            variables=[
                _build_snapshot_item(path=f"{node_id}.{key}", value=value)
                for key, value in node_vars.items()
            ],
        )
        snapshots.append(node_snapshot)

    if include_system_vars:
        sys_vars = variable_pool.get_by_prefix(SYSTEM_VARIABLE_NODE_ID)
        if sys_vars:
            sys_snapshot = VariableSnapshot(
                node_id=SYSTEM_VARIABLE_NODE_ID,
                variables=[
                    _build_snapshot_item(path=f"{SYSTEM_VARIABLE_NODE_ID}.{key}", value=value)
                    for key, value in sys_vars.items()
                ],
            )
            snapshots.append(sys_snapshot)

    if include_env_vars:
        env_vars = variable_pool.get_by_prefix(ENVIRONMENT_VARIABLE_NODE_ID)
        if env_vars:
            env_snapshot = VariableSnapshot(
                node_id=ENVIRONMENT_VARIABLE_NODE_ID,
                variables=[
                    _build_snapshot_item(path=f"{ENVIRONMENT_VARIABLE_NODE_ID}.{key}", value=value)
                    for key, value in env_vars.items()
                ],
            )
            snapshots.append(env_snapshot)

    if include_conversation_vars:
        conv_vars = variable_pool.get_by_prefix(CONVERSATION_VARIABLE_NODE_ID)
        if conv_vars:
            conv_snapshot = VariableSnapshot(
                node_id=CONVERSATION_VARIABLE_NODE_ID,
                variables=[
                    _build_snapshot_item(path=f"{CONVERSATION_VARIABLE_NODE_ID}.{key}", value=value)
                    for key, value in conv_vars.items()
                ],
            )
            snapshots.append(conv_snapshot)

    return snapshots


def format_snapshot_for_error(snapshots: list[VariableSnapshot]) -> str:
    """
    Format a variable snapshot into a human-readable string for error messages.

    Args:
        snapshots: The variable snapshots to format

    Returns:
        A formatted string suitable for inclusion in error messages.
    """
    if not snapshots:
        return ""

    lines = ["\n--- Variable Snapshots ---"]

    for snapshot in snapshots:
        node_id = snapshot["node_id"]
        lines.append(f"\n[{node_id}]")

        for var in snapshot["variables"]:
            path = var["path"]
            var_type = var["type"]
            preview = var["preview"]
            length_info = f" (length: {var['value_length']})" if var["value_length"] is not None else ""

            lines.append(f"  {path}: {var_type}{length_info} = {preview}")

    lines.append("\n--- End of Variable Snapshots ---")
    return "\n".join(lines)


def append_variable_snapshot_to_error(
    error_message: str,
    variable_pool: _VariablePoolReader,
    node_id: str,
    *,
    include_system_vars: bool = False,
    include_env_vars: bool = False,
    include_conversation_vars: bool = False,
) -> str:
    """
    Append variable snapshot information to an error message.

    Args:
        error_message: The original error message
        variable_pool: The variable pool to read from
        node_id: The ID of the node that failed
        include_system_vars: Whether to include system variables
        include_env_vars: Whether to include environment variables
        include_conversation_vars: Whether to include conversation variables

    Returns:
        The error message with variable snapshot appended.
    """
    snapshots = capture_variable_snapshot(
        variable_pool,
        node_id,
        include_system_vars=include_system_vars,
        include_env_vars=include_env_vars,
        include_conversation_vars=include_conversation_vars,
    )

    if not snapshots:
        return error_message

    snapshot_text = format_snapshot_for_error(snapshots)
    return f"{error_message}{snapshot_text}"
