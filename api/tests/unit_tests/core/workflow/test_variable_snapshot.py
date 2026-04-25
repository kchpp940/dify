import pytest

from core.workflow.system_variables import build_system_variables
from core.workflow.variable_pool_initializer import add_variables_to_pool
from core.workflow.variable_prefixes import (
    CONVERSATION_VARIABLE_NODE_ID,
    ENVIRONMENT_VARIABLE_NODE_ID,
    SYSTEM_VARIABLE_NODE_ID,
)
from core.workflow.variable_snapshot import (
    _format_value_preview,
    _get_segment_type,
    _get_value_length,
    _truncate_string,
    append_variable_snapshot_to_error,
    capture_variable_snapshot,
    format_snapshot_for_error,
)
from graphon.runtime import VariablePool
from graphon.variables import FloatVariable, IntegerVariable, ObjectVariable, StringVariable


class TestHelperFunctions:
    def test_get_segment_type(self):
        assert _get_segment_type(None) == "null"
        assert _get_segment_type("hello") == "string"
        assert _get_segment_type(True) == "boolean"
        assert _get_segment_type(False) == "boolean"
        assert _get_segment_type(42) == "integer"
        assert _get_segment_type(3.14) == "number"
        assert _get_segment_type([1, 2, 3]) == "array"
        assert _get_segment_type({"a": 1}) == "object"

    def test_get_value_length(self):
        assert _get_value_length("hello") == 5
        assert _get_value_length([1, 2, 3]) == 3
        assert _get_value_length({"a": 1, "b": 2}) == 2
        assert _get_value_length(42) is None
        assert _get_value_length(None) is None
        assert _get_value_length(True) is None

    def test_truncate_string(self):
        assert _truncate_string("short", 10) == "short"
        assert _truncate_string("very long string", 10) == "very lo..."
        assert _truncate_string("hello", 5) == "hello"
        assert _truncate_string("hello", 4) == "h..."

    def test_format_value_preview(self):
        assert _format_value_preview(None) == "null"
        assert _format_value_preview("hello") == '"hello"'
        assert _format_value_preview(True) == "true"
        assert _format_value_preview(False) == "false"
        assert _format_value_preview(42) == "42"
        assert _format_value_preview(3.14) == "3.14"
        assert _format_value_preview([1, 2, 3]) == "[1, 2, 3]"
        assert _format_value_preview({"a": 1}) == '{"a": 1}'

    def test_format_value_preview_long_string(self):
        long_str = "a" * 300
        result = _format_value_preview(long_str)
        assert len(result) <= 203
        assert "..." in result
        assert result.startswith('"')

    def test_format_value_preview_long_list(self):
        long_list = list(range(20))
        result = _format_value_preview(long_list)
        assert "20 items total" in result
        assert result.startswith("[")
        assert result.endswith("]")

    def test_format_value_preview_long_dict(self):
        long_dict = {f"key{i}": i for i in range(20)}
        result = _format_value_preview(long_dict)
        assert "20 keys total" in result
        assert result.startswith("{")
        assert result.endswith("}")

    def test_format_value_preview_nested(self):
        nested = {"a": [1, 2, {"b": "hello"}]}
        result = _format_value_preview(nested)
        assert '"a"' in result
        assert "hello" in result


class TestCaptureVariableSnapshot:
    @pytest.fixture
    def variable_pool(self):
        pool = VariablePool()

        system_vars = build_system_variables(
            user_id="test_user",
            app_id="test_app",
            workflow_id="test_workflow",
        )
        add_variables_to_pool(pool, system_vars)

        env_vars = [
            StringVariable(name="env_str", value="env_value", selector=[ENVIRONMENT_VARIABLE_NODE_ID, "env_str"]),
            IntegerVariable(name="env_int", value=100, selector=[ENVIRONMENT_VARIABLE_NODE_ID, "env_int"]),
        ]
        add_variables_to_pool(pool, env_vars)

        conv_vars = [
            StringVariable(name="conv_str", value="conv_value", selector=[CONVERSATION_VARIABLE_NODE_ID, "conv_str"]),
            ObjectVariable(name="conv_obj", value={"nested": "data"}, selector=[CONVERSATION_VARIABLE_NODE_ID, "conv_obj"]),
        ]
        add_variables_to_pool(pool, conv_vars)

        from graphon.variables.segments import StringSegment, IntegerSegment, ObjectSegment

        pool.add(("node1", "output1"), StringSegment(value="node1_output"))
        pool.add(("node1", "output2"), IntegerSegment(value=999))
        pool.add(("node2", "output"), ObjectSegment(value={"key": "value"}))

        return pool

    def test_capture_default_only_node_vars(self, variable_pool):
        snapshots = capture_variable_snapshot(variable_pool, "node1")

        assert len(snapshots) == 1

        node1_snapshot = next((s for s in snapshots if s["node_id"] == "node1"), None)
        assert node1_snapshot is not None
        assert len(node1_snapshot["variables"]) == 2

        output1 = next((v for v in node1_snapshot["variables"] if v["path"] == "node1.output1"), None)
        assert output1 is not None
        assert output1["type"] == "string"
        assert '"node1_output"' in output1["preview"]

    def test_capture_with_system_vars(self, variable_pool):
        snapshots = capture_variable_snapshot(
            variable_pool,
            "node1",
            include_system_vars=True,
        )

        node_ids = [s["node_id"] for s in snapshots]
        assert "node1" in node_ids
        assert SYSTEM_VARIABLE_NODE_ID in node_ids

    def test_capture_with_all_vars(self, variable_pool):
        snapshots = capture_variable_snapshot(
            variable_pool,
            "node1",
            include_system_vars=True,
            include_env_vars=True,
            include_conversation_vars=True,
        )

        node_ids = [s["node_id"] for s in snapshots]
        assert "node1" in node_ids
        assert SYSTEM_VARIABLE_NODE_ID in node_ids
        assert ENVIRONMENT_VARIABLE_NODE_ID in node_ids
        assert CONVERSATION_VARIABLE_NODE_ID in node_ids

    def test_capture_non_existent_node(self, variable_pool):
        snapshots = capture_variable_snapshot(
            variable_pool,
            "non_existent_node",
        )

        assert len(snapshots) == 0


class TestFormatSnapshotForError:
    def test_format_empty_snapshots(self):
        result = format_snapshot_for_error([])
        assert result == ""

    def test_format_with_snapshots(self):
        from core.workflow.variable_snapshot import VariableSnapshot

        snapshots: list[VariableSnapshot] = [
            {
                "node_id": "node1",
                "variables": [
                    {"path": "node1.var1", "type": "string", "preview": '"value1"', "value_length": 6},
                    {"path": "node1.var2", "type": "integer", "preview": "42", "value_length": None},
                ],
            },
        ]

        result = format_snapshot_for_error(snapshots)

        assert "--- Variable Snapshots ---" in result
        assert "[node1]" in result
        assert "node1.var1: string (length: 6) = \"value1\"" in result
        assert "node1.var2: integer = 42" in result
        assert "--- End of Variable Snapshots ---" in result


class TestAppendVariableSnapshotToError:
    @pytest.fixture
    def variable_pool(self):
        pool = VariablePool()

        from graphon.variables.segments import StringSegment, IntegerSegment

        pool.add(("test_node", "input1"), StringSegment(value="test_input"))
        pool.add(("test_node", "config"), IntegerSegment(value=100))

        return pool

    def test_append_to_error_with_node_vars(self, variable_pool):
        original_error = "Something went wrong"

        result = append_variable_snapshot_to_error(
            error_message=original_error,
            variable_pool=variable_pool,
            node_id="test_node",
        )

        assert original_error in result
        assert "--- Variable Snapshots ---" in result
        assert "test_node" in result
        assert "test_node.input1" in result
        assert "test_node.config" in result

    def test_append_no_variables(self):
        original_error = "Error occurred"
        pool = VariablePool()

        result = append_variable_snapshot_to_error(
            error_message=original_error,
            variable_pool=pool,
            node_id="non_existent_node",
        )

        assert result == original_error
        assert "--- Variable Snapshots ---" not in result
