"""
轨迹简化操作符 - 使用规则直接简化 Agent 轨迹 JSON

相比 LLM 方式的优势：
1. 速度快 - 不需要调用 LLM
2. 成本低 - 不消耗 token
3. 可控性强 - 规则明确，结果可预测
4. 稳定性高 - 不会因 LLM 波动导致简化不一致
"""

from __future__ import annotations

import json
import pandas as pd

from dataflow import get_logger
from dataflow.core import OperatorABC
from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.utils.storage import DataFlowStorage


@OPERATOR_REGISTRY.register()
class OpenClawTrajectorySimplifierOperator(OperatorABC):
    """
    轨迹简化操作符，使用规则直接简化 Agent 轨迹 JSON。

    简化规则：
    1. 删除系统元数据消息 (session, model_change 等)
    2. 保留 thinking 思考内容 (作为 [Thought: ...])
    3. 删除 API 元数据字段 (usage, stopReason, responseId, api, provider, model, timestamp, parentId, id, cwd, version)
    4. 删除 approval-pending 等待状态
    5. 删除 Session 初始化的工具调用 (读取 SOUL.md, USER.md 等)
    6. 保留工具调用、工具结果、错误信息
    7. 兼容 role="toolResult" 的特殊结构，并保留 toolCallId 建立因果关联
    8. 压缩为 List[str] 格式，方便观察
    """

    # 默认要删除的消息类型
    DEFAULT_REMOVE_MESSAGE_TYPES = [
        "session",
        "model_change",
        "thinking_level_change",
        "custom",
    ]

    # 默认要删除的字段 (已根据最新指令确认：包含 usage 和 stopReason)
    DEFAULT_REMOVE_FIELDS = [
        "usage",
        "stopReason",
        "responseId",
        "api",
        "provider",
        "model",
        "timestamp",
        "parentId",
        "id",
        "cwd",
        "version",
    ]

    # 默认只保留的消息类型
    DEFAULT_KEEP_MESSAGE_TYPES = ["message"]

    def __init__(
        self,
        remove_message_types: list[str] | None = None,
        remove_fields: list[str] | None = None,
        keep_message_types: list[str] | None = None,
        clean_thinking: bool = False,  # 设为 False，因为我们要保留思考链
        clean_approval_pending: bool = True,
        keep_errors: bool = True,
        remove_session_init_tools: bool = True,
        compress_to_list: bool = True,  # 输出 list[str]
    ):
        """
        初始化轨迹简化操作符。

        Args:
            remove_message_types: 要删除的消息类型列表
            remove_fields: 要删除的字段列表
            keep_message_types: 只保留的消息类型列表
            clean_thinking: 是否清理 thinking 内容 (默认为 False 以保留思考链)
            clean_approval_pending: 是否清理 approval-pending 状态
            keep_errors: 是否保留错误信息
            remove_session_init_tools: 是否删除 Session 初始化的工具调用 (读取 SOUL.md, USER.md 等)
            compress_to_list: 是否压缩为列表格式 (list[str])
        """
        self.logger = get_logger()
        self.logger.info(
            "Initializing OpenClawTrajectorySimplifierOperator (Production Version with Causality)"
        )

        self.remove_message_types = (
            remove_message_types or self.DEFAULT_REMOVE_MESSAGE_TYPES
        )
        self.remove_fields = remove_fields or self.DEFAULT_REMOVE_FIELDS
        self.keep_message_types = keep_message_types or self.DEFAULT_KEEP_MESSAGE_TYPES
        self.clean_thinking = clean_thinking
        self.clean_approval_pending = clean_approval_pending
        self.keep_errors = keep_errors
        self.remove_session_init_tools = remove_session_init_tools
        self.compress_to_list = compress_to_list

        # Session 初始化文件路径模式
        self.session_init_patterns = [
            "/SOUL.md",
            "/USER.md",
            "/MEMORY.md",
            "/IDENTITY.md",
            "/AGENTS.md",
            "/TOOLS.md",
            "/HEARTBEAT.md",
            "/BOOTSTRAP.md",
            "/memory/",
        ]

    def compress_to_plain_list(self, trajectory: dict) -> list[str]:
        """将轨迹压缩为结构化的字符串列表。

        格式：
        ["User: text", "Assistant: [Thought: reasoning]", "Assistant: [Action: tool(args, id=xxx)]", "Tool: [Result from tool(id=xxx): ...}"]

        Args:
            trajectory: 轨迹数据，包含 messages 列表

        Returns:
            结构化的字符串列表
        """
        if not isinstance(trajectory, dict):
            return [str(trajectory)]

        lines = []
        messages = trajectory.get("messages", [])

        for msg in messages:
            if not isinstance(msg, dict):
                continue

            # 兼容多种消息包装结构
            message = msg.get("message", msg)
            if not isinstance(message, dict):
                continue

            role = message.get("role", "unknown")
            role_map = {
                "user": "User",
                "assistant": "Assistant",
                "tool": "Tool",
                "system": "System",
                "toolResult": "Tool",  # toolResult 角色映射为 Tool
            }
            display_role = role_map.get(role, role.capitalize())

            # --- 核心修正：处理 role="toolResult" 的特殊情况，并建立因果关联 ---
            if role == "toolResult":
                tool_name = message.get("toolName", "unknown_tool")
                tool_call_id = message.get("toolCallId", "no_id")  # 捕获调用 ID
                res_content = message.get("content", "")

                res_str = ""
                if isinstance(res_content, str):
                    res_str = res_content.strip()
                elif isinstance(res_content, list):
                    parts = []
                    for c_item in res_content:
                        if isinstance(c_item, dict) and "text" in c_item:
                            parts.append(str(c_item["text"]).strip())
                        elif isinstance(c_item, dict):
                            parts.append(json.dumps(c_item, ensure_ascii=False))
                        else:
                            parts.append(str(c_item).strip())
                    res_str = "\n".join(parts).strip()
                elif isinstance(res_content, (dict, list)):
                    res_str = json.dumps(res_content, ensure_ascii=False).strip()
                else:
                    res_str = str(res_content).strip()

                if res_str:
                    # 在格式中注入 id，建立因果纽带
                    lines.append(
                        f"{display_role}: [Result from {tool_name}(id={tool_call_id}): {res_str}]"
                    )
                else:
                    lines.append(
                        f"{display_role}: [Result from {tool_name}(id={tool_call_id}): (empty content)]"
                    )
                continue
            # ---------------------------------------------------

            content = message.get("content", [])
            if not isinstance(content, list):
                if content and str(content).strip():
                    lines.append(f"{display_role}: {str(content).strip()}")
                continue

            for item in content:
                if not isinstance(item, dict):
                    continue

                item_type = item.get("type")

                # 1. Text
                if item_type == "text":
                    text = item.get("text", "").strip()
                    if text:
                        lines.append(f"{display_role}: {text}")

                # 2. Thinking
                elif item_type == "thinking":
                    thought = item.get("thinking", "").strip()
                    if thought:
                        lines.append(f"{display_role}: [Thought: {thought}]")

                # 3. Tool Call
                elif item_type == "toolCall":
                    name = item.get("name", "unknown_tool")
                    args = item.get("arguments", {})
                    call_id = item.get("id", "no_id")  # 捕获 Call ID

                    if isinstance(args, dict):
                        arg_str = ", ".join([f"{k}={v}" for k, v in args.items()])
                    else:
                        arg_str = str(args)

                    # 在 Action 中注入 id
                    lines.append(
                        f"{display_role}: [Action: {name}(id={call_id}, {arg_str})]"
                    )

                # 4. 兜底：处理 content 内部可能存在的 toolResult (兼容性)
                elif item_type == "toolResult":
                    tool_name = item.get("toolName", "unknown_tool")
                    tool_call_id = item.get("toolCallId", "no_id")
                    res_content = item.get("content", "")
                    res_str = str(res_content).strip()
                    if res_str:
                        lines.append(
                            f"{display_role}: [Result from {tool_name}(id={tool_call_id}): {res_str}]"
                        )

        return lines

    def filter_trajectory(self, trajectory: dict) -> list[str] | dict:
        """
        简化轨迹数据。

        Args:
            trajectory: 原始轨迹数据，包含 messages 列表

        Returns:
            简化后的轨迹数据（如果 compress_to_list=True 则返回 list[str]）
        """
        if not isinstance(trajectory, dict):
            return [str(trajectory)]

        # 深拷贝避免修改原数据
        filtered = json.loads(json.dumps(trajectory))

        # 处理 messages 列表
        if "messages" in filtered:
            filtered["messages"] = self._filter_messages(filtered["messages"])

        # 如果启用列表压缩，直接返回压缩结果
        if self.compress_to_list:
            return self.compress_to_plain_list(filtered)

        return filtered

    def _filter_messages(self, messages: list) -> list:
        """过滤消息列表。"""
        filtered_messages = []

        for msg in messages:
            if not isinstance(msg, dict):
                continue

            # 1. 按消息类型过滤
            msg_type = msg.get("type", "")
            if msg_type in self.remove_message_types:
                continue

            if self.keep_message_types and msg_type not in self.keep_message_types:
                # 注意：对于 role="toolResult" 的消息，它可能没有 type 字段或者 type 是其他值
                # 但它是我们需要保留的，所以这里要做特殊处理
                if msg.get("message", {}).get("role") != "toolResult":
                    continue

            # 2. 清理 approval-pending 状态
            if self.clean_approval_pending:
                msg = self._clean_approval_pending(msg)
                if msg is None:
                    continue  # 跳过整个 approval-pending 消息

            # 3. 清理 thinking 内容 (如果用户显式要求 clean_thinking=True)
            if self.clean_thinking:
                msg = self._clean_thinking(msg)

            # 4. 删除 Session 初始化的工具调用
            if self.remove_session_init_tools:
                msg = self._remove_session_init_tools(msg)

            # 5. 删除指定字段
            msg = self._remove_fields(msg)

            # 6. 过滤空消息
            if self._is_empty_message(msg):
                continue

            filtered_messages.append(msg)

        return filtered_messages

    def _clean_approval_pending(self, msg: dict) -> dict | None:
        """清理 approval-pending 状态的消息。"""
        if not isinstance(msg, dict):
            return msg

        # 检查是否是 approval-pending 状态
        details = msg.get("details", {})
        if isinstance(details, dict) and details.get("status") == "approval-pending":
            return None  # 删除整个消息

        # 检查 content 中是否有 approval 相关文本
        content = msg.get("content", [])
        if isinstance(content, list):
            cleaned_content = []
            for item in content:
                if isinstance(item, dict):
                    text = item.get("text", "")
                    if "Approval required" in text or "/approve" in text:
                        continue  # 跳过 approval 相关文本
                    cleaned_content.append(item)
                else:
                    cleaned_content.append(item)
            msg["content"] = cleaned_content

        return msg

    def _clean_thinking(self, msg: dict) -> dict:
        """清理 thinking 思考内容。"""
        if not isinstance(msg, dict):
            return msg

        # content 可能在 msg 或 msg.message 中
        content = msg.get("content", [])
        if not content and "message" in msg and isinstance(msg["message"], dict):
            content = msg["message"].get("content", [])

        if isinstance(content, list):
            new_content = []
            for item in content:
                if not isinstance(item, dict):
                    new_content.append(item)
                    continue

                # 如果 clean_thinking 为 True，则删除 thinking 类型的内容
                if item.get("type") == "thinking":
                    continue

                # 清理 thinking 字段
                item.pop("thinking", None)
                item.pop("thinkingSignature", None)

                new_content.append(item)

            # 更新 content
            if "message" in msg and isinstance(msg["message"], dict):
                msg["message"]["content"] = new_content
            else:
                msg["content"] = new_content

        return msg

    def _is_session_init_tool_call(self, tool_call: dict) -> bool:
        """判断是否是 Session 初始化的工具调用。"""
        if not self.remove_session_init_tools:
            return False

        tool_name = tool_call.get("name", "")
        arguments = tool_call.get("arguments", {})

        if not isinstance(arguments, dict):
            return False

        path = arguments.get("path", "")

        # 只检查 read 工具
        if tool_name != "read":
            return False

        # 检查路径是否是 Session 初始化文件
        for pattern in self.session_init_patterns:
            if pattern in path:
                return True

        return False

    def _remove_session_init_tools(self, msg: dict) -> dict:
        """删除 Session 初始化的工具调用。"""
        if not isinstance(msg, dict):
            return msg

        inner = msg.get("message", {})
        if not isinstance(inner, dict):
            return msg

        content = inner.get("content", [])
        if not isinstance(content, list):
            return msg

        new_content = []
        for item in content:
            if not isinstance(item, dict):
                new_content.append(item)
                continue

            if item.get("type") == "toolCall":
                if self._is_session_init_tool_call(item):
                    continue

            new_content.append(item)

        inner["content"] = new_content
        msg["message"] = inner

        return msg

    def _remove_fields(self, msg: dict) -> dict:
        """删除指定字段。"""
        if not isinstance(msg, dict):
            return msg

        for field in self.remove_fields:
            msg.pop(field, None)

        if "message" in msg and isinstance(msg["message"], dict):
            inner = msg["message"]
            for field in self.remove_fields:
                inner.pop(field, None)

        return msg

    def _is_empty_message(self, msg: dict) -> bool:
        """检查消息是否为空。"""
        if not isinstance(msg, dict):
            return True

        content = msg.get("content", [])
        if not content and "message" in msg and isinstance(msg["message"], dict):
            content = msg["message"].get("content", [])

        if isinstance(content, list) and len(content) == 0:
            return True

        if isinstance(content, list):
            has_content = False
            for item in content:
                if isinstance(item, dict):
                    text = item.get("text", "")
                    if text and text.strip():
                        has_content = True
                        break
                    if item.get("type") == "toolCall":
                        has_content = True
                        break
                elif isinstance(item, str) and item.strip():
                    has_content = True
                    break
            if not has_content:
                return True

        return False

    def run_data_frame(self, df: pd.DataFrame):
        """处理 DataFrame，对每条轨迹应用简化。"""
        rtn: list[dict] = []
        total_count = len(df)
        filtered_count = 0

        for x in df.to_dict(orient="records"):
            try:
                if self.trajectory_key not in x or x[self.trajectory_key] is None:
                    rtn.append(x)
                    continue

                trajectory = x[self.trajectory_key]

                if isinstance(trajectory, str):
                    try:
                        trajectory = json.loads(trajectory)
                    except json.JSONDecodeError as e:
                        self.logger.warning(f"Failed to parse trajectory JSON: {e}")
                        rtn.append(x)
                        continue

                simplified_trajectory = self.filter_trajectory(trajectory)
                x[self.output_key] = simplified_trajectory
                filtered_count += 1
                rtn.append(x)
            except Exception as e:
                self.logger.warning(f"Skipping entry: {e}")
                continue

        stats = [
            f"Total: {total_count}",
            f"Filtered: {filtered_count}",
        ]
        self.logger.info("Simplification complete. " + ", ".join(stats))

        return pd.DataFrame(rtn)

    def run(
        self,
        storage: DataFlowStorage,
        input_trajectory_key: str,
        output_key: str,
    ) -> str:
        """运行简化操作符。"""
        self.trajectory_key = input_trajectory_key
        self.output_key = output_key

        df: pd.DataFrame = storage.read("dataframe")
        simplified_df = self.run_data_frame(df)
        storage.write(simplified_df)
        return output_key
