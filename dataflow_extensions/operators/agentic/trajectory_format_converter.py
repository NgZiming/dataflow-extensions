"""
轨迹格式转换器 - 将 TrajectoryDict 转换为训练数据格式

输入格式 (TrajectoryDict):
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

输出格式 (训练数据格式):
    {
        "status": "completed",
        "session_id": "xxx",
        "total_steps": N,
        "messages": [...],
        "tools": [...],
        "task_id": str,
        "final_output": str,
        "total_rounds": int,
        "is_completed": bool
    }
"""

from __future__ import annotations

import json
from typing import Any

import pandas as pd

from dataflow import get_logger
from dataflow.core import OperatorABC
from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.utils.storage import DataFlowStorage


@OPERATOR_REGISTRY.register()
class TrajectoryFormatConverterOperator(OperatorABC):
    """
    轨迹格式转换器操作符。

    将 TrajectoryDict 转换为训练数据格式。
    """

    def __init__(
        self,
        prepend_system_message: bool = True,
    ):
        """
        初始化转换器操作符。

        Args:
            prepend_system_message: 是否将 system prompt 作为第一条 message 添加
        """
        self.prepend_system_message = prepend_system_message

        get_logger().info(
            f"Initializing TrajectoryFormatConverterOperator with prepend_system_message={prepend_system_message}"
        )

    def _detect_session_info(self, trajectory: dict) -> str:
        """从轨迹中提取 session id。

        策略:
        1. 从 trajectory 的 session_id 字段获取
        2. 从第一条消息的 session_file 字段提取
        3. 默认返回 "unknown-session"

        Args:
            trajectory: 轨迹数据

        Returns:
            session id 字符串
        """
        # 策略 1: 从 trajectory 的 session_id 字段获取
        session_id = trajectory.get("session_id")
        if session_id:
            return session_id

        # 策略 2: 从第一条消息的 session_file 字段提取
        messages = trajectory.get("messages", [])
        if messages:
            first_msg = messages[0]
            if isinstance(first_msg, dict):
                session_file = first_msg.get("session_file", "")
                if session_file:
                    import os

                    filename = os.path.basename(session_file)
                    session_id = os.path.splitext(filename)[0]
                    if session_id:
                        return session_id

        return "unknown-session"

    def _convert_message(self, msg: dict) -> dict[str, Any] | None:
        """转换单条消息到训练格式。

        期望的输入格式 (MessageDict):
        {
            "role": "user/assistant/tool/system",
            "content": str,
            "thought": str (可选),
            "tool_calls": List[Dict] (可选),
            "tool_results": List[Dict] (可选)
        }

        Args:
            msg: 原始消息

        Returns:
            转换后的消息，或 None (如果是元数据消息)
        """
        if not isinstance(msg, dict):
            return None

        role = msg.get("role", "unknown")

        # 过滤掉 role 为 "unknown" 的消息
        if role == "unknown":
            return None

        # 过滤掉内容为 "/new" 的用户消息
        if role == "user" and msg.get("content") == "/new":
            return None

        # 处理 toolResult 特殊格式
        if role == "toolResult":
            # 优先从 tool_results 列表中提取 (匹配 CLIOpenClawServing 的结构)
            tool_results_list = msg.get("tool_results", [])
            if isinstance(tool_results_list, list) and len(tool_results_list) > 0:
                tr = tool_results_list[0]
                tool_name = tr.get("toolName", tr.get("name", "unknown_tool"))
                tool_call_id = tr.get("toolCallId", tr.get("tool_call_id", tr.get("id", "no_id")))
                # 此时 content 应该是 tr 内部的 content
                raw_content = tr.get("content", msg.get("content", ""))
            else:
                # fallback 到根目录提取
                tool_name = msg.get("toolName", msg.get("name", "unknown_tool"))
                tool_call_id = msg.get("toolCallId", msg.get("tool_call_id", msg.get("id", "no_id")))
                raw_content = msg.get("content", "")

            if isinstance(raw_content, list):
                text_parts = []
                for item in raw_content:
                    if isinstance(item, dict) and item.get("type") == "text":
                        text_parts.append(item.get("text", ""))
                    elif isinstance(item, str):
                        text_parts.append(item)
                content = " ".join(text_parts).strip()
            elif isinstance(raw_content, (dict, list)):
                content = json.dumps(raw_content, ensure_ascii=False)
            else:
                content = str(raw_content)

            result = {
                "role": "tool",
                "name": tool_name,
                "tool_call_id": tool_call_id,
                "content": content,
            }
            # 保留 session_id 字段
            if "session_id" in msg:
                result["session_id"] = msg["session_id"]
            return result

        # 标准 role 映射
        role_map = {
            "user": "user",
            "assistant": "assistant",
            "tool": "tool",
            "system": "system",
        }
        mapped_role = role_map.get(role, role)

        # 特殊处理：role='tool' 的消息直接提取字段
        if mapped_role == "tool":
            tool_name = msg.get("name", "unknown_tool")
            tool_call_id = msg.get("tool_call_id", "no_id")
            content = msg.get("content", "")

            if isinstance(content, list):
                text_parts = []
                for item in content:
                    if isinstance(item, dict) and item.get("type") == "text":
                        text_parts.append(item.get("text", ""))
                    elif isinstance(item, str):
                        text_parts.append(item)
                content = " ".join(text_parts).strip()
            elif isinstance(content, (dict, list)):
                content = json.dumps(content, ensure_ascii=False)

            result = {
                "role": "tool",
                "name": tool_name,
                "tool_call_id": tool_call_id,
                "content": str(content),
            }
            # 保留 session_id 字段
            if "session_id" in msg:
                result["session_id"] = msg["session_id"]
            return result

        # 处理 thinking/thought 内容
        reasoning_content = msg.get("thought")

        # 处理工具调用
        tool_calls = msg.get("tool_calls", [])
        formatted_tool_calls = []
        if isinstance(tool_calls, list):
            for tc in tool_calls:
                if not isinstance(tc, dict):
                    continue
                func = tc.get("function", tc)
                tool_name = func.get("name", tc.get("name", "unknown_tool"))
                args = func.get("arguments", tc.get("arguments", {}))
                call_id = tc.get("id", tc.get("id", "no_id"))

                if isinstance(args, dict):
                    args_str = json.dumps(args, ensure_ascii=False)
                else:
                    args_str = str(args)

                formatted_tool_calls.append(
                    {
                        "id": call_id,
                        "type": "function",
                        "function": {"name": tool_name, "arguments": args_str},
                    }
                )

        # 处理工具结果
        tool_results = msg.get("tool_results", [])
        formatted_tool_results = []
        if isinstance(tool_results, list):
            for tr in tool_results:
                if not isinstance(tr, dict):
                    continue
                tool_name = tr.get("toolName", tr.get("name", "unknown_tool"))
                tool_call_id = tr.get(
                    "toolCallId", tr.get("tool_call_id", tr.get("id", "no_id"))
                )
                content = tr.get("content", "")

                if isinstance(content, list):
                    text_parts = []
                    for item in content:
                        if isinstance(item, dict) and item.get("type") == "text":
                            text_parts.append(item.get("text", ""))
                        elif isinstance(item, str):
                            text_parts.append(item)
                    content = " ".join(text_parts).strip()
                elif isinstance(content, (dict, list)):
                    content = json.dumps(content, ensure_ascii=False)

                # 复制原始消息的 id 和 parentId 信息
                tool_msg = {
                    "role": "tool",
                    "name": tool_name,
                    "tool_call_id": tool_call_id,
                    "content": str(content),
                }
                # 传递 id 和 parentId 信息
                if tr.get("id"):
                    tool_msg["id"] = tr["id"]
                if tr.get("parentId"):
                    tool_msg["parentId"] = tr["parentId"]
                # 传递 session_id（优先使用 tr 的，否则使用父消息的）
                if tr.get("session_id"):
                    tool_msg["session_id"] = tr["session_id"]
                elif "session_id" in msg:
                    tool_msg["session_id"] = msg["session_id"]

                formatted_tool_results.append(tool_msg)

        # 处理普通文本内容
        content = msg.get("content", "")

        # 如果 content 是列表，解析它
        if isinstance(content, list):
            text_parts = []
            thinking_part = None
            for item in content:
                if isinstance(item, dict):
                    if item.get("type") == "text":
                        text_parts.append(item.get("text", ""))
                    elif item.get("type") == "thinking":
                        thinking_part = item.get("thinking", "")
            content = " ".join(text_parts).strip()
            # 如果 thinking 在 content 列表中，优先使用它
            if thinking_part and not reasoning_content:
                reasoning_content = thinking_part
        elif isinstance(content, (dict, list)):
            content = json.dumps(content, ensure_ascii=False)

        # 构建结果消息
        result_msg: dict[str, Any] = {"role": mapped_role}

        # 保留 session_id 字段（如果原始消息中有）
        if "session_id" in msg:
            result_msg["session_id"] = msg["session_id"]

        if content:
            result_msg["content"] = content
        elif reasoning_content:
            result_msg["content"] = ""
        else:
            result_msg["content"] = None

        if reasoning_content:
            result_msg["reasoning_content"] = reasoning_content

        if formatted_tool_calls:
            result_msg["tool_calls"] = formatted_tool_calls

        # 如果有 tool_results，返回多个消息
        if formatted_tool_results:
            return [result_msg] + formatted_tool_results

        return result_msg

    def _extract_tools_from_messages(self, messages: list) -> list[dict]:
        """从消息中提取所有使用过的工具定义。

        Args:
            messages: 原始消息列表

        Returns:
            工具定义列表
        """
        tools_used: dict[str, dict] = {}

        for msg in messages:
            if not isinstance(msg, dict):
                continue

            # 检查 tool_calls 字段
            tool_calls = msg.get("tool_calls", [])
            if isinstance(tool_calls, list):
                for tc in tool_calls:
                    if isinstance(tc, dict):
                        func = tc.get("function", tc)
                        tool_name = func.get("name", tc.get("name", ""))
                        if tool_name and tool_name not in tools_used:
                            args = func.get("arguments", tc.get("arguments", {}))
                            if isinstance(args, str):
                                try:
                                    args = json.loads(args)
                                except json.JSONDecodeError:
                                    args = {}
                            tools_used[tool_name] = self._build_tool_definition(
                                tool_name, args if isinstance(args, dict) else {}
                            )

        return list(tools_used.values())

    def _build_tool_definition(self, tool_name: str, sample_args: dict) -> dict:
        """根据工具名称和样本参数构建工具定义。"""
        known_tools = {
            # 文件操作工具
            "read": {
                "type": "function",
                "function": {
                    "name": "read",
                    "description": "Read the contents of a file. Supports text files and images (jpg, png, gif, webp). Images are sent as attachments. For text files, output is truncated to 2000 lines or 50KB (whichever is hit first). Use offset/limit for large files.",
                    "parameters": {
                        "type": "object",
                        "required": ["path"],
                        "properties": {
                            "path": {
                                "type": "string",
                                "description": "Path to the file to read (relative or absolute)",
                            },
                            "offset": {
                                "type": "number",
                                "description": "Line number to start reading from (1-indexed)",
                            },
                            "limit": {
                                "type": "number",
                                "description": "Maximum number of lines to read",
                            },
                        },
                    },
                },
            },
            "write": {
                "type": "function",
                "function": {
                    "name": "write",
                    "description": "Write content to a file. Creates the file if it doesn't exist, overwrites if it does. Automatically creates parent directories.",
                    "parameters": {
                        "type": "object",
                        "required": ["path", "content"],
                        "properties": {
                            "path": {
                                "type": "string",
                                "description": "Path to the file to write (relative or absolute)",
                            },
                            "content": {
                                "type": "string",
                                "description": "Content to write to the file",
                            },
                        },
                    },
                },
            },
            "edit": {
                "type": "function",
                "function": {
                    "name": "edit",
                    "description": "Edit a single file using exact text replacement. Every edits[].oldText must match a unique, non-overlapping region of the original file.",
                    "parameters": {
                        "type": "object",
                        "required": ["path", "edits"],
                        "properties": {
                            "path": {
                                "type": "string",
                                "description": "Path to the file to edit (relative or absolute)",
                            },
                            "edits": {
                                "type": "array",
                                "description": "One or more targeted replacements. Each edit is matched against the original file, not incrementally.",
                                "items": {
                                    "type": "object",
                                    "required": ["oldText", "newText"],
                                    "properties": {
                                        "oldText": {
                                            "type": "string",
                                            "description": "Exact text for one targeted replacement",
                                        },
                                        "newText": {
                                            "type": "string",
                                            "description": "Replacement text for this targeted edit",
                                        },
                                    },
                                },
                            },
                        },
                    },
                },
            },
            # 执行工具
            "exec": {
                "type": "function",
                "function": {
                    "name": "exec",
                    "description": "Execute shell commands with background continuation for work that starts now. Use yieldMs/background to continue later via process tool.",
                    "parameters": {
                        "type": "object",
                        "required": ["command"],
                        "properties": {
                            "command": {
                                "type": "string",
                                "description": "Shell command to execute",
                            },
                            "workdir": {
                                "type": "string",
                                "description": "Working directory (defaults to cwd)",
                            },
                            "env": {
                                "type": "object",
                                "description": "Environment variables",
                            },
                            "yieldMs": {
                                "type": "number",
                                "description": "Milliseconds to wait before backgrounding (default 10000)",
                            },
                            "background": {
                                "type": "boolean",
                                "description": "Run in background immediately",
                            },
                            "timeout": {
                                "type": "number",
                                "description": "Timeout in seconds (optional)",
                            },
                            "pty": {
                                "type": "boolean",
                                "description": "Run in a pseudo-terminal (PTY) when available",
                            },
                            "elevated": {
                                "type": "boolean",
                                "description": "Run on the host with elevated permissions (if allowed)",
                            },
                            "host": {
                                "type": "string",
                                "description": "Exec host/target (auto|sandbox|gateway|node)",
                            },
                            "security": {
                                "type": "string",
                                "description": "Exec security mode (deny|allowlist|full)",
                            },
                            "ask": {
                                "type": "string",
                                "description": "Exec ask mode (off|on-miss|always)",
                            },
                            "node": {
                                "type": "string",
                                "description": "Node id/name for host=node",
                            },
                        },
                    },
                },
            },
            "process": {
                "type": "function",
                "function": {
                    "name": "process",
                    "description": "Manage running exec sessions for commands already started: list, poll, log, write, send-keys, submit, paste, kill.",
                    "parameters": {
                        "type": "object",
                        "required": ["action"],
                        "properties": {
                            "action": {
                                "type": "string",
                                "description": "Process action (list|poll|log|write|send-keys|submit|paste|kill)",
                            },
                            "sessionId": {
                                "type": "string",
                                "description": "Session id for actions other than list",
                            },
                            "data": {
                                "type": "string",
                                "description": "Data to write for write action",
                            },
                            "keys": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "Key tokens to send for send-keys",
                            },
                            "literal": {
                                "type": "string",
                                "description": "Literal string for send-keys",
                            },
                            "text": {
                                "type": "string",
                                "description": "Text to paste for paste",
                            },
                            "bracketed": {
                                "type": "boolean",
                                "description": "Wrap paste in bracketed mode",
                            },
                            "eof": {
                                "type": "boolean",
                                "description": "Close stdin after write",
                            },
                            "offset": {"type": "number", "description": "Log offset"},
                            "limit": {"type": "number", "description": "Log length"},
                            "timeout": {
                                "type": "number",
                                "description": "For poll: wait up to this many milliseconds",
                            },
                        },
                    },
                },
            },
            # 会话管理工具
            "sessions_list": {
                "type": "function",
                "function": {
                    "name": "sessions_list",
                    "description": "List visible sessions with optional filters for kind, recent activity, and last messages. Use this to discover a target session before calling sessions_history or sessions_send.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "kinds": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "Session kinds to filter",
                            },
                            "limit": {
                                "type": "number",
                                "minimum": 1,
                                "description": "Maximum number of sessions",
                            },
                            "activeMinutes": {
                                "type": "number",
                                "minimum": 1,
                                "description": "Filter by activity in last N minutes",
                            },
                            "messageLimit": {
                                "type": "number",
                                "minimum": 0,
                                "description": "Number of recent messages to include",
                            },
                        },
                    },
                },
            },
            "sessions_history": {
                "type": "function",
                "function": {
                    "name": "sessions_history",
                    "description": "Fetch sanitized message history for a visible session. Supports limits and optional tool messages; use this to inspect another session before replying, debugging, or resuming work.",
                    "parameters": {
                        "type": "object",
                        "required": ["sessionKey"],
                        "properties": {
                            "sessionKey": {
                                "type": "string",
                                "description": "Session key to fetch history",
                            },
                            "limit": {
                                "type": "number",
                                "minimum": 1,
                                "description": "Maximum number of messages to fetch",
                            },
                            "includeTools": {
                                "type": "boolean",
                                "description": "Include tool messages in history",
                            },
                        },
                    },
                },
            },
            "sessions_send": {
                "type": "function",
                "function": {
                    "name": "sessions_send",
                    "description": "Send a message into another visible session by sessionKey or label. Use this to delegate follow-up work to an existing session; waits for the target run and returns the updated assistant reply when available.",
                    "parameters": {
                        "type": "object",
                        "required": ["message"],
                        "properties": {
                            "sessionKey": {
                                "type": "string",
                                "description": "Target session key",
                            },
                            "label": {
                                "type": "string",
                                "minLength": 1,
                                "maxLength": 512,
                                "description": "Label for the session",
                            },
                            "agentId": {
                                "type": "string",
                                "minLength": 1,
                                "maxLength": 64,
                                "description": "Agent id",
                            },
                            "message": {
                                "type": "string",
                                "description": "Message to send",
                            },
                            "timeoutSeconds": {
                                "type": "number",
                                "minimum": 0,
                                "description": "Timeout in seconds",
                            },
                        },
                    },
                },
            },
            "sessions_yield": {
                "type": "function",
                "function": {
                    "name": "sessions_yield",
                    "description": "End your current turn. Use after spawning subagents to receive their results as the next message.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "message": {
                                "type": "string",
                                "description": "Optional message to yield",
                            },
                        },
                    },
                },
            },
            "sessions_spawn": {
                "type": "function",
                "function": {
                    "name": "sessions_spawn",
                    "description": "Spawn an isolated session with runtime='subagent' or runtime='acp'. mode='run' is one-shot and mode='session' is persistent or thread-bound.",
                    "parameters": {
                        "type": "object",
                        "required": ["task"],
                        "properties": {
                            "task": {
                                "type": "string",
                                "description": "Task description for the subagent",
                            },
                            "label": {
                                "type": "string",
                                "description": "Label for the spawned session",
                            },
                            "runtime": {
                                "type": "string",
                                "enum": ["subagent", "acp"],
                                "description": "Runtime type",
                            },
                            "agentId": {"type": "string", "description": "Agent id"},
                            "resumeSessionId": {
                                "type": "string",
                                "description": "Resume an existing agent session by its ID",
                            },
                            "model": {"type": "string", "description": "Model to use"},
                            "thinking": {
                                "type": "string",
                                "description": "Thinking level",
                            },
                            "cwd": {
                                "type": "string",
                                "description": "Working directory",
                            },
                            "runTimeoutSeconds": {
                                "type": "number",
                                "minimum": 0,
                                "description": "Run timeout in seconds",
                            },
                            "timeoutSeconds": {
                                "type": "number",
                                "minimum": 0,
                                "description": "Timeout in seconds",
                            },
                            "thread": {"type": "boolean", "description": "Thread mode"},
                            "mode": {
                                "type": "string",
                                "enum": ["run", "session"],
                                "description": "Mode: run (one-shot) or session (persistent)",
                            },
                            "cleanup": {
                                "type": "string",
                                "enum": ["delete", "keep"],
                                "description": "Cleanup mode",
                            },
                            "sandbox": {
                                "type": "string",
                                "enum": ["inherit", "require"],
                                "description": "Sandbox mode",
                            },
                            "streamTo": {
                                "type": "string",
                                "enum": ["parent"],
                                "description": "Stream output to parent",
                            },
                            "lightContext": {
                                "type": "boolean",
                                "description": "Use lightweight bootstrap context",
                            },
                        },
                    },
                },
            },
            "subagents": {
                "type": "function",
                "function": {
                    "name": "subagents",
                    "description": "List, kill, or steer spawned sub-agents for this requester session. Use this for sub-agent orchestration.",
                    "parameters": {
                        "type": "object",
                        "required": ["action"],
                        "properties": {
                            "action": {
                                "type": "string",
                                "enum": ["list", "kill", "steer"],
                                "description": "Action to perform",
                            },
                            "target": {
                                "type": "string",
                                "description": "Target subagent id",
                            },
                            "message": {
                                "type": "string",
                                "description": "Message for steer action",
                            },
                            "recentMinutes": {
                                "type": "number",
                                "minimum": 1,
                                "description": "Filter by activity in last N minutes",
                            },
                        },
                    },
                },
            },
            "session_status": {
                "type": "function",
                "function": {
                    "name": "session_status",
                    "description": "Show a /status-equivalent session status card for the current or another visible session, including usage, time, cost when available, and linked background task context.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "sessionKey": {
                                "type": "string",
                                "description": "Session key to show status",
                            },
                            "model": {
                                "type": "string",
                                "description": "Per-session model override; use 'default' to reset",
                            },
                        },
                    },
                },
            },
        }

        if tool_name in known_tools:
            return known_tools[tool_name]

        return {
            "type": "function",
            "function": {
                "name": tool_name,
                "description": f"Tool: {tool_name}",
                "parameters": {"type": "object", "properties": {}},
            },
        }

    def _convert(
        self, trajectory_data: dict[str, Any] | str | None
    ) -> dict[str, Any] | None:
        """转换 TrajectoryDict 到训练数据格式。"""
        if trajectory_data is None:
            return None

        # 如果是字符串，解析 JSON
        if isinstance(trajectory_data, str):
            try:
                trajectory_data = json.loads(trajectory_data)
            except json.JSONDecodeError:
                get_logger().warning(
                    f"Failed to parse JSON string: {trajectory_data[:100]}"
                )
                return None

        if not isinstance(trajectory_data, dict):
            get_logger().warning(f"Invalid input type: {type(trajectory_data)}")
            return None

        # 提取 system prompt (从 messages 中查找)
        system_prompt = None
        messages = trajectory_data.get("messages", [])
        for msg in messages:
            if isinstance(msg, dict) and msg.get("role") == "system":
                system_prompt = msg.get("content", "")
                break

        # 如果没有 system message，尝试从 task_description 构造
        if not system_prompt and trajectory_data.get("task_description"):
            system_prompt = f"Task: {trajectory_data['task_description']}"

        # 提取 session id
        session_id = self._detect_session_info(trajectory_data)

        # 提取 tools
        tools = self._extract_tools_from_messages(messages)

        # 转换 messages
        final_messages = []

        # 检查原始消息中是否已有 system message
        has_existing_system = any(
            isinstance(msg, dict) and msg.get("role") == "system" for msg in messages
        )

        # 只有在以下情况才添加 system message：
        # 1. prepend_system_message=True 且原始消息中没有 system message
        if self.prepend_system_message and system_prompt and not has_existing_system:
            final_messages.append({"role": "system", "content": system_prompt})

        # 转换每条消息
        for msg in messages:
            converted = self._convert_message(msg)
            if converted:
                if isinstance(converted, list):
                    final_messages.extend(converted)
                else:
                    final_messages.append(converted)

        result = {
            "status": "completed",
            "session_id": session_id,
            "total_steps": len(final_messages),
            "messages": final_messages,
        }

        if tools:
            result["tools"] = tools

        # 添加 TrajectoryDict 特有字段
        result["task_id"] = trajectory_data.get("task_id", "")
        result["final_output"] = trajectory_data.get("final_output", "")
        result["total_rounds"] = trajectory_data.get("total_rounds", 0)
        result["is_completed"] = trajectory_data.get("is_completed", False)
        if trajectory_data.get("errors"):
            result["errors"] = trajectory_data["errors"]
        if trajectory_data.get("files_created"):
            result["files_created"] = trajectory_data["files_created"]

        return result

    def run_data_frame(
        self,
        input_df: pd.DataFrame,
        input_trajectory_key: str,
        output_key: str,
    ) -> pd.DataFrame:
        """运行转换。"""
        if input_trajectory_key not in input_df.columns:
            get_logger().error(
                f"Input key '{input_trajectory_key}' not found in DataFrame"
            )
            return input_df

        total = len(input_df)
        converted = 0

        results = []
        for idx, row in input_df.iterrows():
            input_data = row[input_trajectory_key]
            result = self._convert(input_data)
            results.append({output_key: result})
            if result is not None:
                converted += 1

        get_logger().info(
            f"Trajectory format conversion complete. Total: {total}, Converted: {converted}"
        )

        result_df = pd.DataFrame(results)
        return pd.concat([input_df, result_df], axis=1)

    def run(
        self,
        storage: DataFlowStorage,
        input_trajectory_key: str = "generated_trajectory",
        output_key: str = "training_format",
    ) -> str:
        df: pd.DataFrame = storage.read("dataframe")
        simplified_df = self.run_data_frame(df, input_trajectory_key, output_key)
        storage.write(simplified_df)

        return output_key
