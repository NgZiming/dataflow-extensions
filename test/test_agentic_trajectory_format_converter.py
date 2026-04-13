"""
测试 TrajectoryFormatConverterOperator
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
        """测试基本的 generated_trajectory 格式转换"""
        generated_trajectory = {
            "messages": [
                {"role": "user", "content": "hello"},
                {"role": "assistant", "content": "你好！"},
            ],
            "system_prompt": "You are a helpful OpenClaw assistant.",
            "session_id": "abc12345",
        }

        operator = TrajectoryFormatConverterOperator(
            prepend_system_message=True,
        )

        df = pd.DataFrame([{"generated_trajectory": generated_trajectory}])
        result = operator.run_data_frame(
            df, input_trajectory_key="generated_trajectory", output_key="training_format"
        )

        training_data = result.iloc[0]["training_format"]
        assert training_data["session_id"] == "abc12345"
        assert training_data["status"] == "completed"
        assert training_data["total_steps"] == 3  # system + user + assistant
        assert len(training_data["messages"]) == 3
        assert training_data["messages"][0]["role"] == "system"
        assert training_data["messages"][0]["content"] == "You are a helpful OpenClaw assistant."
        assert training_data["messages"][1]["role"] == "user"

    def test_session_id_from_session_file(self):
        """测试从 session_file 提取 session_id"""
        generated_trajectory = {
            "messages": [
                {"role": "user", "content": "hello", "session_file": "/path/to/abc123.json"},
            ],
        }

        operator = TrajectoryFormatConverterOperator(
            prepend_system_message=False,
        )

        df = pd.DataFrame([{"generated_trajectory": generated_trajectory}])
        result = operator.run_data_frame(
            df, input_trajectory_key="generated_trajectory", output_key="training_format"
        )

        training_data = result.iloc[0]["training_format"]
        assert training_data["session_id"] == "abc123"

    def test_without_system_prompt(self):
        """测试没有 system_prompt"""
        generated_trajectory = {
            "messages": [
                {"role": "user", "content": "hello"},
                {"role": "assistant", "content": "你好！"},
            ],
            "session_id": "abc12345",
        }

        operator = TrajectoryFormatConverterOperator(
            prepend_system_message=True,
        )

        df = pd.DataFrame([{"generated_trajectory": generated_trajectory}])
        result = operator.run_data_frame(
            df, input_trajectory_key="generated_trajectory", output_key="training_format"
        )

        training_data = result.iloc[0]["training_format"]
        assert len(training_data["messages"]) == 2
        assert training_data["messages"][0]["role"] == "user"

    def test_without_prepend_system(self):
        """测试不添加 system message"""
        generated_trajectory = {
            "messages": [
                {"role": "user", "content": "hello"},
                {"role": "assistant", "content": "你好！"},
            ],
            "system_prompt": "You are a helpful OpenClaw assistant.",
            "session_id": "abc12345",
        }

        operator = TrajectoryFormatConverterOperator(
            prepend_system_message=False,
        )

        df = pd.DataFrame([{"generated_trajectory": generated_trajectory}])
        result = operator.run_data_frame(
            df, input_trajectory_key="generated_trajectory", output_key="training_format"
        )

        training_data = result.iloc[0]["training_format"]
        assert len(training_data["messages"]) == 2
        assert training_data["messages"][0]["role"] == "user"

    def test_with_session_metadata(self):
        """测试包含 session 元数据"""
        generated_trajectory = {
            "messages": [
                {
                    "type": "session",
                    "version": 3,
                    "id": "ef3f5834-cf82-4e61-a4dd-75b9a9d0614f",
                },
                {"role": "user", "content": "hello"},
                {"role": "assistant", "content": "你好！"},
            ],
            "session_id": "abc12345",
        }

        operator = TrajectoryFormatConverterOperator(
            prepend_system_message=False,
        )

        df = pd.DataFrame([{"generated_trajectory": generated_trajectory}])
        result = operator.run_data_frame(
            df, input_trajectory_key="generated_trajectory", output_key="training_format"
        )

        training_data = result.iloc[0]["training_format"]
        assert len(training_data["messages"]) == 2
        assert training_data["session_id"] == "abc12345"

    def test_with_tool_calls_openclaw_format(self):
        """测试 OpenClaw 格式的 tool_calls"""
        generated_trajectory = {
            "messages": [
                {"role": "user", "content": "read file"},
                {
                    "role": "assistant",
                    "content": [
                        {"type": "text", "text": "让我读取文件"},
                        {
                            "type": "toolCall",
                            "name": "read",
                            "id": "call-1",
                            "arguments": {"path": "test.txt"}
                        }
                    ]
                },
                {
                    "role": "toolResult",
                    "toolName": "read",
                    "toolCallId": "call-1",
                    "content": "文件内容"
                },
            ],
            "session_id": "abc12345",
        }

        operator = TrajectoryFormatConverterOperator(
            prepend_system_message=False,
        )

        df = pd.DataFrame([{"generated_trajectory": generated_trajectory}])
        result = operator.run_data_frame(
            df, input_trajectory_key="generated_trajectory", output_key="training_format"
        )

        training_data = result.iloc[0]["training_format"]
        assert len(training_data["messages"]) == 3

        # 检查 tool_calls
        assistant_msg = training_data["messages"][1]
        assert "tool_calls" in assistant_msg
        assert len(assistant_msg["tool_calls"]) == 1
        assert assistant_msg["tool_calls"][0]["function"]["name"] == "read"

        # 检查 toolResult
        tool_msg = training_data["messages"][2]
        assert tool_msg["role"] == "tool"
        assert tool_msg["name"] == "read"
        assert tool_msg["tool_call_id"] == "call-1"

    def test_with_thinking_content(self):
        """测试 thinking 思考内容"""
        generated_trajectory = {
            "messages": [
                {"role": "user", "content": "hello"},
                {
                    "role": "assistant",
                    "content": [
                        {"type": "thinking", "thinking": "让我想想怎么回答"},
                        {"type": "text", "text": "你好！"}
                    ]
                },
            ],
            "session_id": "abc12345",
        }

        operator = TrajectoryFormatConverterOperator(
            prepend_system_message=False,
        )

        df = pd.DataFrame([{"generated_trajectory": generated_trajectory}])
        result = operator.run_data_frame(
            df, input_trajectory_key="generated_trajectory", output_key="training_format"
        )

        training_data = result.iloc[0]["training_format"]
        assistant_msg = training_data["messages"][1]
        assert assistant_msg["reasoning_content"] == "让我想想怎么回答"
        assert assistant_msg["content"] == "你好！"

    def test_with_message_wrapper_format(self):
        """测试 {message: {...}} 包装格式"""
        generated_trajectory = {
            "messages": [
                {
                    "message": {
                        "role": "user",
                        "content": [{"type": "text", "text": "hello"}]
                    }
                },
                {
                    "message": {
                        "role": "assistant",
                        "content": [{"type": "text", "text": "你好！"}]
                    }
                },
            ],
            "session_id": "abc12345",
        }

        operator = TrajectoryFormatConverterOperator(
            prepend_system_message=False,
        )

        df = pd.DataFrame([{"generated_trajectory": generated_trajectory}])
        result = operator.run_data_frame(
            df, input_trajectory_key="generated_trajectory", output_key="training_format"
        )

        training_data = result.iloc[0]["training_format"]
        assert len(training_data["messages"]) == 2
        assert training_data["messages"][0]["content"] == "hello"

    def test_empty_input(self):
        """测试空输入"""
        operator = TrajectoryFormatConverterOperator()

        df = pd.DataFrame([{"generated_trajectory": {}}])
        result = operator.run_data_frame(
            df, input_trajectory_key="generated_trajectory", output_key="training_format"
        )

        training_data = result.iloc[0]["training_format"]
        assert training_data["messages"] == []
        assert training_data["session_id"] == "unknown-session"

    def test_json_string_input(self):
        """测试 JSON 字符串输入"""
        generated_trajectory = {
            "messages": [
                {"role": "user", "content": "hello"},
            ],
            "session_id": "abc123",
        }

        operator = TrajectoryFormatConverterOperator()

        df = pd.DataFrame([{"generated_trajectory": json.dumps(generated_trajectory)}])
        result = operator.run_data_frame(
            df, input_trajectory_key="generated_trajectory", output_key="training_format"
        )

        training_data = result.iloc[0]["training_format"]
        assert len(training_data["messages"]) == 1
        assert training_data["session_id"] == "abc123"

    def test_null_input(self):
        """测试 None 输入"""
        operator = TrajectoryFormatConverterOperator()

        df = pd.DataFrame([{"generated_trajectory": None}])
        result = operator.run_data_frame(
            df, input_trajectory_key="generated_trajectory", output_key="training_format"
        )

        assert result.iloc[0]["training_format"] is None

    def test_with_tools_extraction(self):
        """测试从对话中提取 tools"""
        generated_trajectory = {
            "messages": [
                {"role": "user", "content": "read file"},
                {
                    "role": "assistant",
                    "content": [
                        {"type": "text", "text": "让我读取文件"},
                        {
                            "type": "toolCall",
                            "name": "read",
                            "id": "call-1",
                            "arguments": {"path": "test.txt"}
                        },
                        {
                            "type": "toolCall",
                            "name": "write",
                            "id": "call-2",
                            "arguments": {"path": "output.txt", "content": "hello"}
                        }
                    ]
                },
            ],
            "system_prompt": "You are helpful. <skill><name>weather</name></skill>",
            "session_id": "abc123",
        }

        operator = TrajectoryFormatConverterOperator(
            prepend_system_message=True,
        )

        df = pd.DataFrame([{"generated_trajectory": generated_trajectory}])
        result = operator.run_data_frame(
            df, input_trajectory_key="generated_trajectory", output_key="training_format"
        )

        training_data = result.iloc[0]["training_format"]
        assert "tools" in training_data
        tool_names = [t["function"]["name"] for t in training_data["tools"]]
        assert "read" in tool_names
        assert "write" in tool_names
        # 注意：不再输出 skills 字段，与 1.json 对齐
        assert "skills" not in training_data

    def test_with_tool_calls_field(self):
        """测试从 tool_calls 字段提取 tools"""
        generated_trajectory = {
            "messages": [
                {"role": "user", "content": "run command"},
                {
                    "role": "assistant",
                    "content": "执行中",
                    "tool_calls": [
                        {
                            "id": "call-1",
                            "type": "function",
                            "function": {
                                "name": "exec",
                                "arguments": '{"command": "ls -la"}'
                            }
                        }
                    ]
                },
            ],
            "session_id": "abc123",
        }

        operator = TrajectoryFormatConverterOperator(
            prepend_system_message=False,
        )

        df = pd.DataFrame([{"generated_trajectory": generated_trajectory}])
        result = operator.run_data_frame(
            df, input_trajectory_key="generated_trajectory", output_key="training_format"
        )

        training_data = result.iloc[0]["training_format"]
        assert "tools" in training_data
        tool_names = [t["function"]["name"] for t in training_data["tools"]]
        assert "exec" in tool_names
