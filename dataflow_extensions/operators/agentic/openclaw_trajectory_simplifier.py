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
import os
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
    3. 删除 API 元数据字段 (usage, stopReason, responseId, api, provider, model, timestamp, cwd, version)
    4. 删除 approval-pending 等待状态
    5. 删除 Session 初始化的工具调用 (读取 SOUL.md, USER.md 等)
    6. 保留工具调用、工具结果、错误信息
    7. 兼容 role="toolResult" 的特殊结构，并保留 toolCallId 建立因果关联
    8. 压缩为 List[str] 格式，并将 id 和 parentId 注入到字符串尾部，以实现"高压缩、带拓扑"的目标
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
        clean_thinking: bool = False,
        clean_approval_pending: bool = True,
        keep_errors: bool = True,
        remove_session_init_tools: bool = True,
        compress_to_list: bool = True,
        add_subagent_marker: bool = True,
        filter_empty_trajectories: bool = True,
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
            remove_session_init_tools: 是否删除 Session 初始化的工具调用
            compress_to_list: 是否压缩为列表格式 (list[str])
            add_subagent_marker: 是否添加 subagent 标记
            filter_empty_trajectories: 是否过滤掉空轨迹 (messages=0 或 is_completed=False)
        """
        self.logger = get_logger()
        self.logger.info(
            "Initializing OpenClawTrajectorySimplifierOperator (Identity-Injected String Version)"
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
        self.add_subagent_marker = add_subagent_marker
        self.filter_empty_trajectories = filter_empty_trajectories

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

    def _detect_session_info(self, trajectory: dict) -> tuple[bool, str]:
        """检测是否是 subagent 并获取 session id。

        Args:
            trajectory: 轨迹数据

        Returns:
            (is_subagent, session_id) 元组
        """
        # 从 session_file 字段提取 session id
        session_file = trajectory.get("session_file", "")
        if session_file:
            filename = os.path.basename(session_file)
            session_id = os.path.splitext(filename)[0]
        else:
            session_id = trajectory.get("session_id") or trajectory.get("id", "unknown")

        # 检查消息内容是否包含 subagent 标记
        messages = trajectory.get("messages", [])
        for msg in messages[:5]:
            if not isinstance(msg, dict):
                continue
            content = msg.get("content", "")
            if "[Subagent Context]" in str(content) or "Subagent Task" in str(content):
                return (True, session_id)

        return (False, session_id)

    def _build_session_marker(self, session_id: str, is_subagent: bool) -> str:
        """构建 session 标记前缀。

        Args:
            session_id: 当前 session id
            is_subagent: 是否是 subagent

        Returns:
            标记字符串
        """
        if not self.add_subagent_marker:
            return ""

        short_id = session_id[:8] if len(session_id) > 8 else session_id

        if is_subagent:
            return f"[Subagent: {short_id}] "
        else:
            return f"[Main: {short_id}] "

    def compress_to_plain_list(self, trajectory: dict) -> list[str]:
        """将轨迹压缩为结构化的字符串列表，并将 ID 体系注入字符串。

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
            "content": str,
            "thought": Optional[str],
            "tool_calls": List[Dict],
            "tool_results": List[Dict],
            "id": Optional[str],
            "parentId": Optional[str],
            "session_id": Optional[str]
        }

        格式：
        ["User: text [id:xxx, p:yyy]", "Assistant: [Thought: reasoning] [id:aaa, p:bbb]", ...]

        Args:
            trajectory: 轨迹数据（TrajectoryDict 格式）

        Returns:
            包含语义内容和拓扑标识的字符串列表
        """
        if not isinstance(trajectory, dict):
            return [f"{str(trajectory)} [id:None, p:None]"]

        lines = []
        messages = trajectory.get("messages", [])
        trajectory_session_id = trajectory.get("session_id") or trajectory.get(
            "id", "unknown"
        )

        for msg in messages:
            if not isinstance(msg, dict):
                continue

            msg_session_id = msg.get("session_id", trajectory_session_id)
            msg_id = msg.get("id")
            msg_parent_id = msg.get("parentId")
            topology_suffix = f" [id:{msg_id}, p:{msg_parent_id}]"

            role = msg.get("role", "unknown")
            role_map = {
                "user": "User",
                "assistant": "Assistant",
                "tool": "Tool",
                "system": "System",
                "toolResult": "Tool",
            }
            display_role = role_map.get(role, role.capitalize())

            current_content_parts = []

            # 处理 role="toolResult" 的特殊情况
            if role == "toolResult":
                tool_name = msg.get("toolName", "unknown_tool")
                tool_call_id = msg.get("toolCallId", "no_id")
                res_content = msg.get("content", "")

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
                    current_content_parts.append(
                        f"{display_role}: [Result from {tool_name}(id={tool_call_id}): {res_str}]"
                    )
                else:
                    current_content_parts.append(
                        f"{display_role}: [Result from {tool_name}(id={tool_call_id}): (empty content)]"
                    )

            else:
                # 处理 thinking/thought 内容
                thought = msg.get("thought")
                if thought and str(thought).strip():
                    current_content_parts.append(
                        f"{display_role}: [Thought: {str(thought).strip()}]"
                    )

                # 处理工具调用
                tool_calls = msg.get("tool_calls", [])
                if isinstance(tool_calls, list):
                    for tc in tool_calls:
                        if not isinstance(tc, dict):
                            continue
                        name = tc.get("name", "unknown_tool")
                        args = tc.get("arguments", tc.get("args", {}))
                        call_id = tc.get("id", "no_id")

                        if isinstance(args, dict):
                            arg_str = ", ".join([f"{k}={v}" for k, v in args.items()])
                        else:
                            arg_str = str(args)

                        current_content_parts.append(
                            f"{display_role}: [Action: {name}(id={call_id}, {arg_str})]"
                        )

                # 处理工具结果
                tool_results = msg.get("tool_results", [])
                if isinstance(tool_results, list):
                    for tr in tool_results:
                        if not isinstance(tr, dict):
                            continue
                        tool_name = tr.get("toolName", tr.get("name", "unknown_tool"))
                        tool_call_id = tr.get("toolCallId", tr.get("id", "no_id"))
                        res_content = tr.get("content", "")
                        res_str = str(res_content).strip()
                        if res_str:
                            current_content_parts.append(
                                f"{display_role}: [Result from {tool_name}(id={tool_call_id}): {res_str}]"
                            )

                # 处理普通文本内容
                content = msg.get("content", "")
                if content and str(content).strip():
                    current_content_parts.append(
                        f"{display_role}: {str(content).strip()}"
                    )

            # 添加 session 标记和内容
            if current_content_parts:
                # 处理 msg_session_id 可能为 None 的情况
                if msg_session_id:
                    is_subagent = (
                        "subagent" in str(msg_session_id).lower()
                        or "worker" in str(msg_session_id).lower()
                    )
                    marker = self._build_session_marker(msg_session_id, is_subagent)
                else:
                    marker = ""
                for content in current_content_parts:
                    lines.append(marker + content + topology_suffix)

        # 添加轨迹元数据
        if trajectory.get("final_output"):
            lines.append(
                f"[Final Output: {trajectory['final_output'][:200]}...] [id:final, p:None]"
            )

        if trajectory.get("errors"):
            for error in trajectory["errors"]:
                lines.append(f"[Error: {error}] [id:error, p:None]")

        return lines

    def filter_trajectory(self, trajectory: dict) -> list[str] | dict:
        """
        简化轨迹数据（适配新的 TrajectoryDict 格式）。

        新格式：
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

        Args:
            trajectory: 原始轨迹数据（TrajectoryDict 格式）

        Returns:
            简化后的轨迹数据（如果 compress_to_list=True 则返回 list[str]）
        """
        if not isinstance(trajectory, dict):
            return [f"{str(trajectory)} [id:None, p:None]"]

        filtered = json.loads(json.dumps(trajectory))

        if "messages" in filtered:
            filtered["messages"] = self._filter_messages(filtered["messages"])

        if self.compress_to_list:
            return self.compress_to_plain_list(filtered)

        return filtered

    def _filter_messages(self, messages: list) -> list:
        """过滤消息列表（适配新格式 MessageDict）。"""
        filtered_messages = []

        for msg in messages:
            if not isinstance(msg, dict):
                continue

            if self.clean_approval_pending:
                msg = self._clean_approval_pending(msg)
                if msg is None:
                    continue

            if self.remove_session_init_tools:
                msg = self._remove_session_init_tools(msg)

            msg = self._remove_fields(msg)

            if self._is_empty_message(msg):
                continue

            filtered_messages.append(msg)

        return filtered_messages

    def _clean_approval_pending(self, msg: dict) -> dict | None:
        """清理 approval-pending 状态的消息。"""
        if not isinstance(msg, dict):
            return msg

        content = msg.get("content", "")
        if content and (
            "Approval required" in str(content) or "/approve" in str(content)
        ):
            return None

        return msg

    def _is_session_init_tool_call(self, tool_call: dict) -> bool:
        """判断是否是 Session 初始化的工具调用。"""
        if not self.remove_session_init_tools:
            return False

        # 兼容两种格式：
        # 1. 新格式：{"id": "...", "type": "function", "function": {"name": "...", "arguments": {...}}}
        # 2. 旧格式：{"name": "...", "arguments": {...}}
        func = tool_call.get("function", tool_call)
        tool_name = func.get("name", "")
        arguments = func.get("arguments", tool_call.get("arguments", {}))

        if not isinstance(arguments, dict):
            return False

        path = arguments.get("path", "")

        if tool_name != "read":
            return False

        for pattern in self.session_init_patterns:
            if pattern in path:
                return True

        return False

    def _remove_session_init_tools(self, msg: dict) -> dict:
        """删除 Session 初始化的工具调用。"""
        if not isinstance(msg, dict):
            return msg

        tool_calls = msg.get("tool_calls", [])
        if not isinstance(tool_calls, list):
            return msg

        new_tool_calls = [
            tc
            for tc in tool_calls
            if isinstance(tc, dict) and not self._is_session_init_tool_call(tc)
        ]

        msg["tool_calls"] = new_tool_calls

        return msg

    def _remove_fields(self, msg: dict) -> dict:
        """删除指定字段。"""
        if not isinstance(msg, dict):
            return msg

        for field in self.remove_fields:
            msg.pop(field, None)

        return msg

    def _is_empty_message(self, msg: dict) -> bool:
        """检查消息是否为空。"""
        if not isinstance(msg, dict):
            return True

        content = msg.get("content", "")
        thought = msg.get("thought", "")
        tool_calls = msg.get("tool_calls", [])
        tool_results = msg.get("tool_results", [])

        has_content = False

        if content and str(content).strip():
            has_content = True

        if thought and str(thought).strip():
            has_content = True

        if isinstance(tool_calls, list) and len(tool_calls) > 0:
            has_content = True

        if isinstance(tool_results, list) and len(tool_results) > 0:
            has_content = True

        return not has_content

    def run_data_frame(self, df: pd.DataFrame):
        """处理 DataFrame，对每条轨迹应用简化。"""
        rtn: list[dict] = []
        total_count = len(df)
        filtered_count = 0
        empty_filtered = 0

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

                # 过滤空轨迹（如果启用）
                if self.filter_empty_trajectories:
                    messages = trajectory.get("messages", [])
                    is_completed = trajectory.get("is_completed", False)

                    if not messages or not is_completed:
                        self.logger.info(
                            f"Filtering empty/incomplete trajectory: "
                            f"task_id={trajectory.get('task_id', 'unknown')[:20]}..., "
                            f"messages={len(messages)}, is_completed={is_completed}"
                        )
                        empty_filtered += 1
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
            f"Empty/Incomplete filtered: {empty_filtered}",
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
