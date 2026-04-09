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
    2. 删除 thinking 思考内容
    3. 删除 API 元数据字段 (usage, timestamp 等)
    4. 删除 approval-pending 等待状态
    5. 删除 Session 初始化的工具调用 (读取 SOUL.md, USER.md 等)
    6. 保留工具调用、工具结果、错误信息
    """

    # 默认要删除的消息类型
    DEFAULT_REMOVE_MESSAGE_TYPES = [
        "session",
        "model_change",
        "thinking_level_change",
        "custom",
    ]

    # 默认要删除的字段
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
        "responseId",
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
        clean_thinking: bool = True,
        clean_approval_pending: bool = True,
        keep_errors: bool = True,
        remove_session_init_tools: bool = True,
        compress_to_text: bool = True,
    ):
        """
        初始化轨迹简化操作符。

        Args:
            remove_message_types: 要删除的消息类型列表
            remove_fields: 要删除的字段列表
            keep_message_types: 只保留的消息类型列表
            clean_thinking: 是否清理 thinking 内容
            clean_approval_pending: 是否清理 approval-pending 状态
            keep_errors: 是否保留错误信息
            remove_session_init_tools: 是否删除 Session 初始化的工具调用 (读取 SOUL.md, USER.md 等)
            compress_to_text: 是否压缩为纯文本格式 (user:...\n---\nassistant:...)
        """
        self.logger = get_logger()
        self.logger.info("Initializing OpenClawTrajectorySimplifierOperator")

        self.remove_message_types = (
            remove_message_types or self.DEFAULT_REMOVE_MESSAGE_TYPES
        )
        self.remove_fields = remove_fields or self.DEFAULT_REMOVE_FIELDS
        self.keep_message_types = keep_message_types or self.DEFAULT_KEEP_MESSAGE_TYPES
        self.clean_thinking = clean_thinking
        self.clean_approval_pending = clean_approval_pending
        self.keep_errors = keep_errors
        self.remove_session_init_tools = remove_session_init_tools
        self.compress_to_text = compress_to_text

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

    def compress_to_plain_text(self, trajectory: dict) -> str:
        """将轨迹压缩为纯文本格式。

        格式：
        user: ...
        ---
        assistant: ...
        ---
        user: ...

        相比原始 JSON 可节省约 55% 的 token 数。

        Args:
            trajectory: 轨迹数据，包含 messages 列表

        Returns:
            纯文本格式的轨迹
        """
        if not isinstance(trajectory, dict):
            return trajectory if isinstance(trajectory, str) else str(trajectory)

        texts = []
        messages = trajectory.get("messages", [])

        for msg in messages:
            if not isinstance(msg, dict):
                continue

            # 获取 message 对象（可能在 msg 或 msg.message 中）
            message = msg.get("message", {})
            if not isinstance(message, dict):
                continue

            role = message.get("role", "unknown")
            content = message.get("content", [])

            if not isinstance(content, list):
                continue

            # 提取所有文本内容
            for item in content:
                if isinstance(item, dict) and item.get("type") == "text":
                    text = item.get("text", "")
                    if text:
                        texts.append(f"{role}: {text}")

        return "\n---\n".join(texts)

    def filter_trajectory(self, trajectory: dict) -> dict | str:
        """
        简化轨迹数据。

        Args:
            trajectory: 原始轨迹数据，包含 messages 列表

        Returns:
            简化后的轨迹数据（如果 compress_to_text=True 则返回纯文本字符串）
        """
        if not isinstance(trajectory, dict):
            return trajectory

        # 深拷贝避免修改原数据
        filtered = json.loads(json.dumps(trajectory))

        # 处理 messages 列表
        if "messages" in filtered:
            filtered["messages"] = self._filter_messages(filtered["messages"])

        # 如果启用纯文本压缩，直接返回压缩结果
        if self.compress_to_text:
            return self.compress_to_plain_text(filtered)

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
                continue

            # 2. 清理 approval-pending 状态
            if self.clean_approval_pending:
                msg = self._clean_approval_pending(msg)
                if msg is None:
                    continue  # 跳过整个 approval-pending 消息

            # 3. 清理 thinking 内容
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

        # 检查 content 中是否有 approval 相关错误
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

                # 删除 thinking 类型的内容
                if item.get("type") == "thinking":
                    continue

                # 删除 thinking 字段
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

        # arguments 可能是字符串或 dict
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

        # 过滤掉 Session 初始化的 toolCall
        new_content = []
        for item in content:
            if not isinstance(item, dict):
                new_content.append(item)
                continue

            # 检查是否是 Session 初始化的 toolCall
            if item.get("type") == "toolCall":
                if self._is_session_init_tool_call(item):
                    continue  # 删除这个 toolCall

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

        # 也删除 message 字段中的这些字段
        if "message" in msg and isinstance(msg["message"], dict):
            inner = msg["message"]
            for field in self.remove_fields:
                inner.pop(field, None)

        return msg

    def _is_empty_message(self, msg: dict) -> bool:
        """检查消息是否为空 (没有实际内容)。"""
        if not isinstance(msg, dict):
            return True

        # content 可能在 msg 或 msg.message 中
        content = msg.get("content", [])

        # 如果没有直接 content，尝试从 message 字段获取
        if not content and "message" in msg and isinstance(msg["message"], dict):
            content = msg["message"].get("content", [])

        if isinstance(content, list) and len(content) == 0:
            return True

        # 检查 content 是否只有空文本
        if isinstance(content, list):
            has_content = False
            for item in content:
                if isinstance(item, dict):
                    text = item.get("text", "")
                    if text and text.strip():
                        has_content = True
                        break
                    # toolCall 也算有内容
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

                # 如果轨迹是字符串，尝试解析 JSON
                if isinstance(trajectory, str):
                    try:
                        trajectory = json.loads(trajectory)
                    except json.JSONDecodeError as e:
                        self.logger.warning(f"Failed to parse trajectory JSON: {e}")
                        rtn.append(x)
                        continue

                # 应用简化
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
