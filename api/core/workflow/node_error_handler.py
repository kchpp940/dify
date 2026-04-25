"""Minimal helpers for Workflow node error handling.

This module provides minimal helpers to eliminate code duplication:
1. build_node_run_failed_error - for workflow_entry.py
2. safe_get_error_message - for workflow_app_runner.py
"""

from typing import Any

from graphon.errors import WorkflowNodeRunFailedError
from graphon.graph_events import NodeRunExceptionEvent, NodeRunFailedEvent
from graphon.node_events import NodeRunResult
from graphon.nodes.base.node import Node

from .variable_snapshot import append_variable_snapshot_to_error


def build_node_run_failed_error(
    node: Node,
    exception: Exception,
    variable_pool: Any,
    node_id: str,
    *,
    include_system_vars: bool = False,
    include_env_vars: bool = False,
    include_conversation_vars: bool = False,
) -> WorkflowNodeRunFailedError:
    """Build a WorkflowNodeRunFailedError with variable snapshot appended.

    Centralizes the pattern used in workflow_entry.py:
    - append_variable_snapshot_to_error(...)
    - WorkflowNodeRunFailedError(node=..., err_msg=...)
    """
    error_message = append_variable_snapshot_to_error(
        error_message=str(exception),
        variable_pool=variable_pool,
        node_id=node_id,
        include_system_vars=include_system_vars,
        include_env_vars=include_env_vars,
        include_conversation_vars=include_conversation_vars,
    )
    return WorkflowNodeRunFailedError(node=node, err_msg=error_message)


def safe_get_error_message(
    error_source: NodeRunResult | NodeRunFailedEvent | NodeRunExceptionEvent | WorkflowNodeRunFailedError | str | None,
) -> str:
    """Safely get an error message with "Unknown error" default.

    Matches the exact behavior used in workflow_app_runner.py:
    - For NodeRunResult: `node_run_result.error or "Unknown error"`
    - For NodeRunFailedEvent/NodeRunExceptionEvent: `event.node_run_result.error or "Unknown error"`
    """
    if error_source is None:
        return "Unknown error"

    if isinstance(error_source, str):
        return error_source or "Unknown error"

    if isinstance(error_source, NodeRunResult):
        return error_source.error or "Unknown error"

    if isinstance(error_source, (NodeRunFailedEvent, NodeRunExceptionEvent)):
        if error_source.node_run_result:
            return error_source.node_run_result.error or "Unknown error"
        return "Unknown error"

    if isinstance(error_source, WorkflowNodeRunFailedError):
        return error_source.error or "Unknown error"

    return "Unknown error"
