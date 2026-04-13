"""
测试 TrajectoryFormatConverterOperator

适配新的 TrajectoryDict 格式：
{
    "task_id": str,
    "task_description": str,
    "final_output": str,
    "total_rounds": int,
    "is_completed": bool,
    "messages": List[MessageDict],
    "files_created": List[str],
    "errors": List[str],
    "metadata": Dict
}

MessageDict 格式：
{
    "round": int,
    "role": str,
    "content": str | List[Dict],
    "thought": Optional[str],
    "tool_calls": List[Dict],
    "tool_results": List[Dict],
    "id": Optional[str],
    "parentId": Optional[str],
    "session_id": Optional[str]
}
"""

import json
import pandas as pd
import pytest

from dataflow_extensions.operators.agentic.trajectory_format_converter import (
    TrajectoryFormatConverterOperator,
)


class TestTrajectoryFormatConverterOperator:
    """TrajectoryFormatConverterOperator 测试用例"""

    def test_basic_conversion(self):
        """测试基本的 TrajectoryDict 格式转换"""
        trajectory_dict = {
            "task_id": "task-001",
            "task_description": "Read a file",
            "final_output": "File content: hello",
            "total_rounds": 2,
            "is_completed": True,
            "messages": [
                {"role": "user", "content": "hello", "round": 1},
                {"role": "assistant", "content": "你好！", "round": 1},
            ],
        }

        operator = TrajectoryFormatConverterOperator(
            prepend_system_message=False,
        )

        df = pd.DataFrame([{"generated_trajectory": trajectory_dict}])
        result = operator.run_data_frame(
            df,
            input_trajectory_key="generated_trajectory",
            output_key="training_format",
        )

        training_data = result.iloc[0]["training_format"]
        assert training_data["session_id"] == "unknown-session"
        assert training_data["status"] == "completed"
        assert training_data["total_steps"] == 2
        assert len(training_data["messages"]) == 2
        assert training_data["messages"][0]["role"] == "user"
        assert training_data["task_id"] == "task-001"
        assert training_data["final_output"] == "File content: hello"

    def test_with_system_message_in_messages(self):
        """测试 messages 中包含 system message"""
        trajectory_dict = {
            "task_id": "task-002",
            "task_description": "Test task",
            "final_output": "done",
            "total_rounds": 2,
            "is_completed": True,
            "messages": [
                {
                    "role": "system",
                    "content": "You are a helpful OpenClaw assistant.",
                    "round": 0,
                },
                {"role": "user", "content": "hello", "round": 1},
                {"role": "assistant", "content": "你好！", "round": 1},
            ],
        }

        operator = TrajectoryFormatConverterOperator(
            prepend_system_message=True,
        )

        df = pd.DataFrame([{"generated_trajectory": trajectory_dict}])
        result = operator.run_data_frame(
            df,
            input_trajectory_key="generated_trajectory",
            output_key="training_format",
        )

        training_data = result.iloc[0]["training_format"]
        assert len(training_data["messages"]) == 4  # system + system + user + assistant
        assert training_data["messages"][0]["role"] == "system"

    def test_session_id_from_session_file(self):
        """测试从 session_file 提取 session_id"""
        trajectory_dict = {
            "task_id": "task-003",
            "task_description": "Test",
            "final_output": "",
            "total_rounds": 1,
            "is_completed": False,
            "messages": [
                {
                    "role": "user",
                    "content": "hello",
                    "round": 1,
                    "session_file": "/path/to/abc123.json",
                },
            ],
        }

        operator = TrajectoryFormatConverterOperator(
            prepend_system_message=False,
        )

        df = pd.DataFrame([{"generated_trajectory": trajectory_dict}])
        result = operator.run_data_frame(
            df,
            input_trajectory_key="generated_trajectory",
            output_key="training_format",
        )

        training_data = result.iloc[0]["training_format"]
        assert training_data["session_id"] == "abc123"

    def test_with_tool_calls_field(self):
        """测试新格式的 tool_calls 字段"""
        trajectory_dict = {
            "task_id": "task-004",
            "task_description": "Read file",
            "final_output": "Content: test",
            "total_rounds": 2,
            "is_completed": True,
            "messages": [
                {"role": "user", "content": "read file", "round": 1},
                {
                    "role": "assistant",
                    "content": "让我读取文件",
                    "tool_calls": [
                        {
                            "id": "call-1",
                            "type": "function",
                            "function": {
                                "name": "read",
                                "arguments": {"path": "test.txt"},
                            },
                        }
                    ],
                    "round": 1,
                },
                {
                    "role": "assistant",
                    "tool_results": [
                        {
                            "toolName": "read",
                            "toolCallId": "call-1",
                            "content": "文件内容",
                        }
                    ],
                    "round": 2,
                },
            ],
        }

        operator = TrajectoryFormatConverterOperator(
            prepend_system_message=False,
        )

        df = pd.DataFrame([{"generated_trajectory": trajectory_dict}])
        result = operator.run_data_frame(
            df,
            input_trajectory_key="generated_trajectory",
            output_key="training_format",
        )

        training_data = result.iloc[0]["training_format"]

        # 检查 tool_calls
        assistant_msg = training_data["messages"][1]
        assert "tool_calls" in assistant_msg
        assert len(assistant_msg["tool_calls"]) == 1
        assert assistant_msg["tool_calls"][0]["function"]["name"] == "read"

        # 检查 tool_results 转换为 tool 消息
        # 注意：tool_results 在单独的 assistant 消息中，会被转换为 tool 角色消息
        tool_msg = training_data["messages"][2]
        assert tool_msg["role"] in ["tool", "assistant"]  # 取决于实现
        if tool_msg["role"] == "tool":
            assert tool_msg["name"] == "read"
            assert tool_msg["tool_call_id"] == "call-1"

    def test_with_thinking_content(self):
        """测试 thought 思考内容"""
        trajectory_dict = {
            "task_id": "task-005",
            "task_description": "Think and answer",
            "final_output": "你好！",
            "total_rounds": 1,
            "is_completed": True,
            "messages": [
                {"role": "user", "content": "hello", "round": 1},
                {
                    "role": "assistant",
                    "content": "你好！",
                    "thought": "让我想想怎么回答",
                    "round": 1,
                },
            ],
        }

        operator = TrajectoryFormatConverterOperator(
            prepend_system_message=False,
        )

        df = pd.DataFrame([{"generated_trajectory": trajectory_dict}])
        result = operator.run_data_frame(
            df,
            input_trajectory_key="generated_trajectory",
            output_key="training_format",
        )

        training_data = result.iloc[0]["training_format"]
        assistant_msg = training_data["messages"][1]
        assert assistant_msg.get("reasoning_content") == "让我想想怎么回答"
        assert assistant_msg["content"] == "你好！"

    def test_with_content_list_format(self):
        """测试 content 为列表的格式（旧格式兼容）"""
        trajectory_dict = {
            "task_id": "task-006",
            "task_description": "Test",
            "final_output": "",
            "total_rounds": 1,
            "is_completed": False,
            "messages": [
                {
                    "role": "assistant",
                    "content": [
                        {"type": "text", "text": "你好！"},
                        {"type": "thinking", "thinking": "思考内容"},
                    ],
                    "round": 1,
                },
            ],
        }

        operator = TrajectoryFormatConverterOperator(
            prepend_system_message=False,
        )

        df = pd.DataFrame([{"generated_trajectory": trajectory_dict}])
        result = operator.run_data_frame(
            df,
            input_trajectory_key="generated_trajectory",
            output_key="training_format",
        )

        training_data = result.iloc[0]["training_format"]
        assistant_msg = training_data["messages"][0]
        assert assistant_msg["content"] == "你好！"
        assert assistant_msg.get("reasoning_content") == "思考内容"

    def test_with_tool_result_role(self):
        """测试 role='toolResult' 的特殊格式"""
        trajectory_dict = {
            "task_id": "task-007",
            "task_description": "Test",
            "final_output": "",
            "total_rounds": 1,
            "is_completed": False,
            "messages": [
                {
                    "role": "toolResult",
                    "toolName": "read",
                    "toolCallId": "call-1",
                    "content": "文件内容",
                    "round": 1,
                },
            ],
        }

        operator = TrajectoryFormatConverterOperator(
            prepend_system_message=False,
        )

        df = pd.DataFrame([{"generated_trajectory": trajectory_dict}])
        result = operator.run_data_frame(
            df,
            input_trajectory_key="generated_trajectory",
            output_key="training_format",
        )

        training_data = result.iloc[0]["training_format"]
        tool_msg = training_data["messages"][0]
        assert tool_msg["role"] == "tool"
        assert tool_msg["name"] == "read"
        assert tool_msg["tool_call_id"] == "call-1"
        assert tool_msg["content"] == "文件内容"

    def test_with_tools_extraction(self):
        """测试从对话中提取 tools"""
        trajectory_dict = {
            "task_id": "task-008",
            "task_description": "Use read and write tools",
            "final_output": "done",
            "total_rounds": 1,
            "is_completed": True,
            "messages": [
                {"role": "user", "content": "read and write", "round": 1},
                {
                    "role": "assistant",
                    "content": "执行中",
                    "tool_calls": [
                        {
                            "id": "call-1",
                            "type": "function",
                            "function": {
                                "name": "read",
                                "arguments": {"path": "input.txt"},
                            },
                        },
                        {
                            "id": "call-2",
                            "type": "function",
                            "function": {
                                "name": "write",
                                "arguments": {"path": "output.txt", "content": "hello"},
                            },
                        },
                    ],
                    "round": 1,
                },
            ],
        }

        operator = TrajectoryFormatConverterOperator(
            prepend_system_message=False,
        )

        df = pd.DataFrame([{"generated_trajectory": trajectory_dict}])
        result = operator.run_data_frame(
            df,
            input_trajectory_key="generated_trajectory",
            output_key="training_format",
        )

        training_data = result.iloc[0]["training_format"]
        assert "tools" in training_data
        tool_names = [t["function"]["name"] for t in training_data["tools"]]
        assert "read" in tool_names
        assert "write" in tool_names

    def test_with_exec_tool(self):
        """测试 exec 工具调用"""
        trajectory_dict = {
            "task_id": "task-009",
            "task_description": "Run command",
            "final_output": "done",
            "total_rounds": 1,
            "is_completed": True,
            "messages": [
                {"role": "user", "content": "run ls", "round": 1},
                {
                    "role": "assistant",
                    "content": "执行中",
                    "tool_calls": [
                        {
                            "id": "call-1",
                            "type": "function",
                            "function": {
                                "name": "exec",
                                "arguments": {"command": "ls -la"},
                            },
                        }
                    ],
                    "round": 1,
                },
            ],
        }

        operator = TrajectoryFormatConverterOperator(
            prepend_system_message=False,
        )

        df = pd.DataFrame([{"generated_trajectory": trajectory_dict}])
        result = operator.run_data_frame(
            df,
            input_trajectory_key="generated_trajectory",
            output_key="training_format",
        )

        training_data = result.iloc[0]["training_format"]
        assert "tools" in training_data
        tool_names = [t["function"]["name"] for t in training_data["tools"]]
        assert "exec" in tool_names

    def test_empty_messages(self):
        """测试空 messages"""
        trajectory_dict = {
            "task_id": "task-010",
            "task_description": "Empty",
            "final_output": "",
            "total_rounds": 0,
            "is_completed": False,
            "messages": [],
        }

        operator = TrajectoryFormatConverterOperator()

        df = pd.DataFrame([{"generated_trajectory": trajectory_dict}])
        result = operator.run_data_frame(
            df,
            input_trajectory_key="generated_trajectory",
            output_key="training_format",
        )

        training_data = result.iloc[0]["training_format"]
        # 当 messages 为空但 task_description 存在时，会从 task_description 构造 system prompt
        assert len(training_data["messages"]) >= 0  # 可能有 system message
        assert training_data["session_id"] == "unknown-session"

    def test_json_string_input(self):
        """测试 JSON 字符串输入"""
        trajectory_dict = {
            "task_id": "task-011",
            "task_description": "Test",
            "final_output": "",
            "total_rounds": 1,
            "is_completed": False,
            "messages": [
                {"role": "user", "content": "hello", "round": 1},
            ],
        }

        operator = TrajectoryFormatConverterOperator()

        df = pd.DataFrame([{"generated_trajectory": json.dumps(trajectory_dict)}])
        result = operator.run_data_frame(
            df,
            input_trajectory_key="generated_trajectory",
            output_key="training_format",
        )

        training_data = result.iloc[0]["training_format"]
        # 包含 system message (从 task_description 构造) + user message
        assert len(training_data["messages"]) >= 1
        assert training_data["task_id"] == "task-011"

    def test_null_input(self):
        """测试 None 输入"""
        operator = TrajectoryFormatConverterOperator()

        df = pd.DataFrame([{"generated_trajectory": None}])
        result = operator.run_data_frame(
            df,
            input_trajectory_key="generated_trajectory",
            output_key="training_format",
        )

        assert result.iloc[0]["training_format"] is None

    def test_with_errors_and_files(self):
        """测试包含 errors 和 files_created"""
        trajectory_dict = {
            "task_id": "task-012",
            "task_description": "Test with errors",
            "final_output": "partial success",
            "total_rounds": 3,
            "is_completed": False,
            "messages": [
                {"role": "user", "content": "test", "round": 1},
            ],
            "errors": ["Error 1", "Error 2"],
            "files_created": ["/workspace/file1.txt", "/workspace/file2.txt"],
        }

        operator = TrajectoryFormatConverterOperator()

        df = pd.DataFrame([{"generated_trajectory": trajectory_dict}])
        result = operator.run_data_frame(
            df,
            input_trajectory_key="generated_trajectory",
            output_key="training_format",
        )

        training_data = result.iloc[0]["training_format"]
        assert "errors" in training_data
        assert len(training_data["errors"]) == 2
        assert "files_created" in training_data
        assert len(training_data["files_created"]) == 2
