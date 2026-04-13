"""
轨迹格式转换器 - 将 generated_trajectory 转换为训练数据格式

输入格式:
    generated_trajectory = {
        "messages": [...],
        "system_prompt": "字符串",
        "session_id": "xxx"
    }

输出格式:
    training_format = {
        "status": "completed",
        "session_id": "xxx",
        "total_steps": N,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": "..."},
            ...
        ]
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

    将 generated_trajectory (dict with messages + system_prompt) 转换为训练数据格式。
    """

    def __init__(
        self,
        prepend_system_message: bool = True,
    ):
        """
        初始化转换器操作符。

        Args:
            prepend_system_message: 是否将 system_prompt 作为第一条 message 添加
        """
        self.prepend_system_message = prepend_system_message

        get_logger().info(
            f"Initializing TrajectoryFormatConverterOperator with prepend_system_message={prepend_system_message}"
        )

    def _detect_session_info(self, trajectory: dict) -> str:
        """从轨迹中提取 session id。

        策略:
        1. 从 trajectory 的 session_id 字段获取
        2. 从第一条消息的 session_file 字段提取 (如 /path/to/abc123.json → abc123)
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

        支持的消息格式:
        1. 标准格式：{"role": "user/assistant/tool", "content": "..."}
        2. 带 tool_calls: {"role": "assistant", "tool_calls": [...]}
        3. toolResult 格式：{"role": "toolResult", "toolName": "...", "toolCallId": "...", "content": "..."}
        4. OpenClaw 格式：{"message": {"role": "...", "content": [...]}}

        Args:
            msg: 原始消息

        Returns:
            转换后的消息，或 None (如果是元数据消息)
        """
        if not isinstance(msg, dict):
            return None

        # 跳过 session 元数据消息
        if msg.get("type") == "session":
            return None

        # 兼容 OpenClaw 格式：{"message": {...}}
        message = msg.get("message", msg)
        if not isinstance(message, dict):
            return None

        role = message.get("role", "unknown")

        # 过滤掉 role 为 "unknown" 的消息
        if role == "unknown":
            return None

        # 过滤掉内容为 "/new" 的用户消息
        if role == "user":
            content = message.get("content", "")
            if content == "/new":
                return None

        # 处理 toolResult 特殊格式
        if role == "toolResult":
            tool_name = message.get("toolName", "unknown_tool")
            tool_call_id = message.get("toolCallId", "no_id")
            content = message.get("content", "")

            if isinstance(content, list):
                # 提取 text 内容
                text_parts = []
                for item in content:
                    if isinstance(item, dict) and item.get("type") == "text":
                        text_parts.append(item.get("text", ""))
                    elif isinstance(item, str):
                        text_parts.append(item)
                content = " ".join(text_parts).strip()
            elif isinstance(content, (dict, list)):
                content = json.dumps(content, ensure_ascii=False)

            return {
                "role": "tool",
                "name": tool_name,
                "tool_call_id": tool_call_id,
                "content": str(content),
            }

        # 标准 role 映射
        role_map = {
            "user": "user",
            "assistant": "assistant",
            "tool": "tool",
            "system": "system",
        }
        mapped_role = role_map.get(role, role)

        # 提取 content
        content = message.get("content", "")

        # 处理 content 为 list 的情况 (OpenClaw 格式)
        if isinstance(content, list):
            text_parts = []
            tool_calls = []
            reasoning_content = None

            for item in content:
                if not isinstance(item, dict):
                    if isinstance(item, str):
                        text_parts.append(item)
                    continue

                item_type = item.get("type")

                if item_type == "text":
                    text = item.get("text", "")
                    if text:
                        text_parts.append(text)

                elif item_type == "thinking":
                    thought = item.get("thinking", "")
                    if thought:
                        reasoning_content = thought

                elif item_type == "toolCall":
                    tool_name = item.get("name", "unknown_tool")
                    args = item.get("arguments", {})
                    call_id = item.get("id", "no_id")

                    if isinstance(args, dict):
                        args_str = json.dumps(args)
                    else:
                        args_str = str(args)

                    tool_calls.append(
                        {
                            "id": call_id,
                            "type": "function",
                            "function": {
                                "name": tool_name,
                                "arguments": args_str,
                            },
                        }
                    )

            result_msg: dict[str, Any] = {"role": mapped_role}

            if text_parts:
                result_msg["content"] = " ".join(text_parts).strip()
            elif reasoning_content:
                # 如果没有 text 但有 reasoning_content，content 设为空字符串
                result_msg["content"] = ""
            else:
                result_msg["content"] = None

            if reasoning_content:
                result_msg["reasoning_content"] = reasoning_content

            if tool_calls:
                result_msg["tool_calls"] = tool_calls

            return result_msg

        # 处理 content 为字符串的情况
        result_msg = {"role": mapped_role}

        if content:
            result_msg["content"] = content
        else:
            result_msg["content"] = None

        # 检查是否有 thinking 字段（字符串格式）
        thinking = message.get("thinking")
        if thinking:
            result_msg["reasoning_content"] = thinking

        # 检查是否有 tool_calls 字段
        tool_calls = message.get("tool_calls")
        if tool_calls and isinstance(tool_calls, list):
            result_msg["tool_calls"] = tool_calls

        return result_msg

    def _extract_tools_from_messages(self, messages: list) -> list[dict]:
        """从消息中提取所有使用过的工具定义。

        Args:
            messages: 原始消息列表

        Returns:
            工具定义列表，每个工具包含 type, function{name, description, parameters}
        """
        tools_used: dict[str, dict] = {}  # 用 tool name 去重

        for msg in messages:
            if not isinstance(msg, dict):
                continue

            # 兼容 OpenClaw 格式
            message = msg.get("message", msg)
            if not isinstance(message, dict):
                continue

            # 检查 tool_calls
            content = message.get("content", [])
            if isinstance(content, list):
                for item in content:
                    if isinstance(item, dict) and item.get("type") == "toolCall":
                        tool_name = item.get("name", "")
                        if tool_name and tool_name not in tools_used:
                            # 从 arguments 推断参数
                            args = item.get("arguments", {})
                            tools_used[tool_name] = self._build_tool_definition(
                                tool_name, args
                            )

            # 检查直接的 tool_calls 字段
            tool_calls = message.get("tool_calls", [])
            if isinstance(tool_calls, list):
                for tc in tool_calls:
                    if isinstance(tc, dict):
                        func = tc.get("function", {})
                        tool_name = func.get("name", "")
                        if tool_name and tool_name not in tools_used:
                            args_str = func.get("arguments", "{}")
                            try:
                                args = (
                                    json.loads(args_str)
                                    if isinstance(args_str, str)
                                    else {}
                                )
                            except json.JSONDecodeError:
                                args = {}
                            tools_used[tool_name] = self._build_tool_definition(
                                tool_name, args
                            )

        return list(tools_used.values())

    def _build_tool_definition(self, tool_name: str, sample_args: dict) -> dict:
        """根据工具名称和样本参数构建工具定义。

        对于已知工具，返回完整定义；对于未知工具，返回基本定义。
        """
        # 已知工具的定义 (来自 OpenClaw)
        known_tools = {
            "read": {
                "type": "function",
                "function": {
                    "name": "read",
                    "description": "Read the contents of a file. Supports text files and images (jpg, png, gif, webp). Images are sent as attachments. For text files, output is truncated to 2000 lines or 50KB (whichever is hit first). Use offset/limit for large files. When you need the full file, continue with offset until complete.",
                    "parameters": {
                        "type": "object",
                        "required": [],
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
                            "file_path": {
                                "type": "string",
                                "description": "Path to the file to read (relative or absolute)",
                            },
                            "filePath": {
                                "type": "string",
                                "description": "Path to the file to read (relative or absolute)",
                            },
                            "file": {
                                "type": "string",
                                "description": "Path to the file to read (relative or absolute)",
                            },
                        },
                    },
                },
            },
            "edit": {
                "type": "function",
                "function": {
                    "name": "edit",
                    "description": "Edit a file by replacing exact text. The oldText must match exactly (including whitespace). Use this for precise, surgical edits.",
                    "parameters": {
                        "type": "object",
                        "required": [],
                        "properties": {
                            "path": {
                                "type": "string",
                                "description": "Path to the file to edit (relative or absolute)",
                            },
                            "oldText": {
                                "type": "string",
                                "description": "Exact text to find and replace (must match exactly)",
                            },
                            "newText": {
                                "type": "string",
                                "description": "New text to replace the old text with",
                            },
                            "file_path": {
                                "type": "string",
                                "description": "Path to the file to edit (relative or absolute)",
                            },
                            "filePath": {
                                "type": "string",
                                "description": "Path to the file to edit (relative or absolute)",
                            },
                            "file": {
                                "type": "string",
                                "description": "Path to the file to edit (relative or absolute)",
                            },
                            "old_string": {
                                "type": "string",
                                "description": "Exact text to find and replace (must match exactly)",
                            },
                            "old_text": {
                                "type": "string",
                                "description": "Exact text to find and replace (must match exactly)",
                            },
                            "oldString": {
                                "type": "string",
                                "description": "Exact text to find and replace (must match exactly)",
                            },
                            "new_string": {
                                "type": "string",
                                "description": "New text to replace the old text with",
                            },
                            "new_text": {
                                "type": "string",
                                "description": "New text to replace the old text with",
                            },
                            "newString": {
                                "type": "string",
                                "description": "New text to replace the old text with",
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
                        "required": ["content"],
                        "properties": {
                            "path": {
                                "type": "string",
                                "description": "Path to the file to write (relative or absolute)",
                            },
                            "content": {
                                "type": "string",
                                "description": "Content to write to the file",
                            },
                            "file_path": {
                                "type": "string",
                                "description": "Path to the file to write (relative or absolute)",
                            },
                            "filePath": {
                                "type": "string",
                                "description": "Path to the file to write (relative or absolute)",
                            },
                            "file": {
                                "type": "string",
                                "description": "Path to the file to write (relative or absolute)",
                            },
                        },
                    },
                },
            },
            "exec": {
                "type": "function",
                "function": {
                    "name": "exec",
                    "description": "Execute shell commands with background continuation. Use yieldMs/background to continue later via process tool. Use pty=true for TTY-required commands (terminal UIs, coding agents).",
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
                                "description": "Timeout in seconds (optional, kills process on expiry)",
                            },
                            "pty": {
                                "type": "boolean",
                                "description": "Run in a pseudo-terminal (PTY) when available (TTY-required CLIs, coding agents)",
                            },
                            "elevated": {
                                "type": "boolean",
                                "description": "Run on the host with elevated permissions (if allowed)",
                            },
                            "host": {
                                "type": "string",
                                "description": "Exec host (sandbox|gateway|node).",
                            },
                            "security": {
                                "type": "string",
                                "description": "Exec security mode (deny|allowlist|full).",
                            },
                            "ask": {
                                "type": "string",
                                "description": "Exec ask mode (off|on-miss|always).",
                            },
                            "node": {
                                "type": "string",
                                "description": "Node id/name for host=node.",
                            },
                        },
                    },
                },
            },
            "process": {
                "type": "function",
                "function": {
                    "name": "process",
                    "description": "Manage running exec sessions: list, poll, log, write, send-keys, submit, paste, kill.",
                    "parameters": {
                        "type": "object",
                        "required": ["action"],
                        "properties": {
                            "action": {
                                "type": "string",
                                "description": "Process action",
                            },
                            "sessionId": {
                                "type": "string",
                                "description": "Session id for actions other than list",
                            },
                            "data": {
                                "type": "string",
                                "description": "Data to write for write",
                            },
                            "keys": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "Key tokens to send for send-keys",
                            },
                            "hex": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "Hex bytes to send for send-keys",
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
                                "minimum": 0,
                                "description": "For poll: wait up to this many milliseconds before returning",
                            },
                        },
                    },
                },
            },
            "tts": {
                "type": "function",
                "function": {
                    "name": "tts",
                    "description": "Convert text to speech. Audio is delivered automatically from the tool result — reply with NO_REPLY after a successful call to avoid duplicate messages.",
                    "parameters": {
                        "type": "object",
                        "required": ["text"],
                        "properties": {
                            "text": {
                                "type": "string",
                                "description": "Text to convert to speech.",
                            },
                            "channel": {
                                "type": "string",
                                "description": "Optional channel id to pick output format (e.g. telegram).",
                            },
                        },
                    },
                },
            },
            "agents_list": {
                "type": "function",
                "function": {
                    "name": "agents_list",
                    "description": "List OpenClaw agent ids you can target with `sessions_spawn` when `runtime='subagent'` (based on subagent allowlists).",
                    "parameters": {"type": "object", "properties": {}},
                },
            },
            "sessions_list": {
                "type": "function",
                "function": {
                    "name": "sessions_list",
                    "description": "List sessions with optional filters and last messages.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "kinds": {"type": "array", "items": {"type": "string"}},
                            "limit": {"type": "number", "minimum": 1},
                            "activeMinutes": {"type": "number", "minimum": 1},
                            "messageLimit": {"type": "number", "minimum": 0},
                        },
                    },
                },
            },
            "sessions_history": {
                "type": "function",
                "function": {
                    "name": "sessions_history",
                    "description": "Fetch message history for a session.",
                    "parameters": {
                        "type": "object",
                        "required": ["sessionKey"],
                        "properties": {
                            "sessionKey": {"type": "string"},
                            "limit": {"type": "number", "minimum": 1},
                            "includeTools": {"type": "boolean"},
                        },
                    },
                },
            },
            "sessions_send": {
                "type": "function",
                "function": {
                    "name": "sessions_send",
                    "description": "Send a message into another session. Use sessionKey or label to identify the target.",
                    "parameters": {
                        "type": "object",
                        "required": ["message"],
                        "properties": {
                            "sessionKey": {"type": "string"},
                            "label": {
                                "type": "string",
                                "minLength": 1,
                                "maxLength": 512,
                            },
                            "agentId": {
                                "type": "string",
                                "minLength": 1,
                                "maxLength": 64,
                            },
                            "message": {"type": "string"},
                            "timeoutSeconds": {"type": "number", "minimum": 0},
                        },
                    },
                },
            },
            "sessions_spawn": {
                "type": "function",
                "function": {
                    "name": "sessions_spawn",
                    "description": "Spawn an isolated session (runtime='subagent' or runtime='acp'). mode='run' is one-shot and mode='session' is persistent/thread-bound. Subagents inherit the parent workspace directory automatically.",
                    "parameters": {
                        "type": "object",
                        "required": ["task"],
                        "properties": {
                            "task": {"type": "string"},
                            "label": {"type": "string"},
                            "runtime": {"type": "string", "enum": ["subagent", "acp"]},
                            "agentId": {"type": "string"},
                            "resumeSessionId": {
                                "type": "string",
                                "description": "Resume an existing agent session by its ID. Requires runtime='acp'.",
                            },
                            "model": {"type": "string"},
                            "thinking": {"type": "string"},
                            "cwd": {"type": "string"},
                            "runTimeoutSeconds": {"type": "number", "minimum": 0},
                            "timeoutSeconds": {"type": "number", "minimum": 0},
                            "thread": {"type": "boolean"},
                            "mode": {"type": "string", "enum": ["run", "session"]},
                            "cleanup": {"type": "string", "enum": ["delete", "keep"]},
                            "sandbox": {
                                "type": "string",
                                "enum": ["inherit", "require"],
                            },
                            "streamTo": {"type": "string", "enum": ["parent"]},
                            "attachments": {
                                "type": "array",
                                "maxItems": 50,
                                "items": {
                                    "type": "object",
                                    "required": ["name", "content"],
                                    "properties": {
                                        "name": {"type": "string"},
                                        "content": {"type": "string"},
                                        "encoding": {
                                            "type": "string",
                                            "enum": ["utf8", "base64"],
                                        },
                                        "mimeType": {"type": "string"},
                                    },
                                },
                            },
                            "attachAs": {
                                "type": "object",
                                "properties": {"mountPath": {"type": "string"}},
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
                        "properties": {
                            "action": {
                                "type": "string",
                                "enum": ["list", "kill", "steer"],
                            },
                            "target": {"type": "string"},
                            "message": {"type": "string"},
                            "recentMinutes": {"type": "number", "minimum": 1},
                        },
                    },
                },
            },
            "session_status": {
                "type": "function",
                "function": {
                    "name": "session_status",
                    "description": "Show a /status-equivalent session status card (usage + time + cost when available). Use for model-use questions. Optional: set per-session model override (model=default resets overrides).",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "sessionKey": {"type": "string"},
                            "model": {"type": "string"},
                        },
                    },
                },
            },
            "web_search": {
                "type": "function",
                "function": {
                    "name": "web_search",
                    "description": "Search the web using Kimi by Moonshot. Returns AI-synthesized answers with citations from native $web_search.",
                    "parameters": {
                        "type": "object",
                        "required": ["query"],
                        "properties": {
                            "query": {
                                "type": "string",
                                "description": "Search query string.",
                            },
                            "count": {
                                "type": "number",
                                "minimum": 1,
                                "maximum": 10,
                                "description": "Number of results to return (1-10).",
                            },
                            "country": {
                                "type": "string",
                                "description": "Not supported by Kimi.",
                            },
                            "language": {
                                "type": "string",
                                "description": "Not supported by Kimi.",
                            },
                            "freshness": {
                                "type": "string",
                                "description": "Not supported by Kimi.",
                            },
                            "date_after": {
                                "type": "string",
                                "description": "Not supported by Kimi.",
                            },
                            "date_before": {
                                "type": "string",
                                "description": "Not supported by Kimi.",
                            },
                        },
                    },
                },
            },
            "web_fetch": {
                "type": "function",
                "function": {
                    "name": "web_fetch",
                    "description": "Fetch and extract readable content from a URL (HTML → markdown/text). Use for lightweight page access without browser automation.",
                    "parameters": {
                        "type": "object",
                        "required": ["url"],
                        "properties": {
                            "url": {
                                "type": "string",
                                "description": "HTTP or HTTPS URL to fetch.",
                            },
                            "extractMode": {
                                "type": "string",
                                "enum": ["markdown", "text"],
                                "description": "Extraction mode ('markdown' or 'text').",
                                "default": "markdown",
                            },
                            "maxChars": {
                                "type": "number",
                                "minimum": 100,
                                "description": "Maximum characters to return (truncates when exceeded).",
                            },
                        },
                    },
                },
            },
            "memory_search": {
                "type": "function",
                "function": {
                    "name": "memory_search",
                    "description": "Mandatory recall step: semantically search MEMORY.md + memory/*.md (and optional session transcripts) before answering questions about prior work, decisions, dates, people, preferences, or todos; returns top snippets with path + lines. If response has disabled=true, memory retrieval is unavailable and should be surfaced to the user.",
                    "parameters": {
                        "type": "object",
                        "required": ["query"],
                        "properties": {
                            "query": {"type": "string"},
                            "maxResults": {"type": "number"},
                            "minScore": {"type": "number"},
                        },
                    },
                },
            },
            "memory_get": {
                "type": "function",
                "function": {
                    "name": "memory_get",
                    "description": "Safe snippet read from MEMORY.md or memory/*.md with optional from/lines; use after memory_search to pull only the needed lines and keep context small.",
                    "parameters": {
                        "type": "object",
                        "required": ["path"],
                        "properties": {
                            "path": {"type": "string"},
                            "from": {"type": "number"},
                            "lines": {"type": "number"},
                        },
                    },
                },
            },
        }

        if tool_name in known_tools:
            return known_tools[tool_name]

        # 未知工具 - 返回基本定义
        return {
            "type": "function",
            "function": {
                "name": tool_name,
                "description": f"Tool: {tool_name}",
                "parameters": {
                    "type": "object",
                    "properties": {},
                },
            },
        }

    def _convert(
        self, trajectory_data: dict[str, Any] | str | None
    ) -> dict[str, Any] | None:
        """转换 generated_trajectory 到训练数据格式"""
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

        # 提取 system prompt
        system_prompt = trajectory_data.get("system_prompt")

        # 提取 session id
        session_id = self._detect_session_info(trajectory_data)

        # 提取原始 messages
        raw_messages = trajectory_data.get("messages", [])

        # 提取 tools (从原始消息中提取)
        tools = self._extract_tools_from_messages(raw_messages)

        # 转换 messages
        final_messages = []

        # 添加 system message (如果存在)
        if self.prepend_system_message and system_prompt:
            final_messages.append({"role": "system", "content": system_prompt})

        # 转换每条消息
        for msg in raw_messages:
            converted_msg = self._convert_message(msg)
            if converted_msg:
                final_messages.append(converted_msg)

        result = {
            "status": "completed",
            "session_id": session_id,
            "total_steps": len(final_messages),
            "messages": final_messages,
        }

        # 添加 tools 字段
        if tools:
            result["tools"] = tools

        return result

    def run_data_frame(
        self,
        input_df: pd.DataFrame,
        input_trajectory_key: str,
        output_key: str,
    ) -> pd.DataFrame:
        """运行转换

        Args:
            input_df: 输入的 DataFrame
            input_trajectory_key: 输入字段名 (可选，覆盖实例默认值)
            output_key: 输出字段名 (可选，覆盖实例默认值)
        """
        # 使用传入的参数或实例默认值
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
        simplified_df = self.run_data_frame(
            df,
            input_trajectory_key,
            output_key,
        )
        storage.write(simplified_df)

        return output_key
