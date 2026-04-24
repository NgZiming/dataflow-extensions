import copy
import json

from typing import Any

import pandas as pd

from tqdm import tqdm

from dataflow import get_logger
from dataflow.core import OperatorABC
from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.utils.storage import DataFlowStorage


@OPERATOR_REGISTRY.register()
class HardCleaningOperator(OperatorABC):
    """
    针对合成轨迹数据的确定性清洗算子。

    主要功能:
    1. 路径脱敏:将 /root/.openclaw/agents/task-XX/(assets/)file.md 简化为 file.md
    2. 剔除身份探测:删除 read(IDENTITY/SOUL/BOOTSTRAP/USER.md) -> ENOENT 的无效序列
    3. 消除冗余 I/O:删除无中间修改的重复 read/exec 调用
    4. 剔除重复检查:删除重复的 which/ls 可用性检查
    """

    def __init__(self, config: dict | None = None):
        self.logger = get_logger()
        self.config = config or {}
        # 身份探测文件列表
        self.identity_files = {
            "IDENTITY.md",
            "SOUL.md",
            "BOOTSTRAP.md",
            "USER.md",
            "AGENTS.md",
        }
        # 路径脱敏正则：贪婪匹配 task-XX/ 及其后的所有目录层级，确保只保留最后的文件名

    @staticmethod
    def get_desc(lang: str = "zh"):
        if lang == "zh":
            return "对合成轨迹进行确定性清洗:路径脱敏、剔除无效身份探测、消除冗余 I/O 和重复检查。"
        return "Deterministic cleaning for synthetic trajectories: path desensitization, removing invalid identity probes, and eliminating redundant I/O/checks."

    def _desensitize_text(self, text: Any) -> Any:
        """
        递归地对所有字符串进行路径脱敏。
        目标是将 /root/.openclaw/agents/task-XX/path/to/file 简化为 ./path/to/file
        """
        if isinstance(text, str):
            prefixes = ["/root/.openclaw/agents/task-", "~/.openclaw/agents/task-"]

            while True:
                found = False
                for prefix in prefixes:
                    if prefix in text:
                        found = True
                        break
                if not found:
                    break

                start_idx = text.find(prefix)
                end_idx = start_idx + len(prefix)
                while end_idx < len(text) and text[end_idx].isdigit():
                    end_idx += 1

                # Try replacing with trailing slash first, then without
                target_with_slash = text[start_idx:end_idx] + "/"
                if target_with_slash in text:
                    text = text.replace(target_with_slash, "", 1)
                else:
                    target_no_slash = text[start_idx:end_idx]
                    text = text.replace(target_no_slash, "", 1)
            return text
        elif isinstance(text, list):
            return [self._desensitize_text(item) for item in text]
        elif isinstance(text, dict):
            return {k: self._desensitize_text(v) for k, v in text.items()}
        return text

    def _clean_trajectory(self, messages: list[dict]) -> list[dict]:
        """核心清洗逻辑。"""
        if not messages:
            return []

        cleaned = []
        i = 0
        last_read_path = None
        last_check_cmd = None

        while i < len(messages):
            msg = messages[i]
            role = msg.get("role")

            # 1. 处理身份探测剔除 (read -> ENOENT)
            if role == "assistant" and "tool_calls" in msg:
                found_probe = False
                for call in msg["tool_calls"]:
                    func_info = call.get("function", {})
                    if func_info.get("name") == "read":
                        try:
                            args = json.loads(func_info.get("arguments", "{}"))
                            path = args.get("path", "")
                            filename = path.split("/")[-1]
                            if filename in self.identity_files and (i + 1) < len(
                                messages
                            ):
                                next_msg = messages[i + 1]
                                if next_msg.get("role") == "tool" and (
                                    "ENOENT" in next_msg.get("content", "")
                                    or "not found"
                                    in next_msg.get("content", "").lower()
                                ):
                                    self.logger.debug(
                                        f"Dropping identity probe: {filename}"
                                    )
                                    i += 2
                                    found_probe = True
                                    break
                        except json.JSONDecodeError:
                            continue
                if found_probe:
                    continue

            # 2. 处理冗余 I/O 和重复检查
            if role == "assistant" and "tool_calls" in msg:
                new_tool_calls = []
                skip_msg = False

                for call in msg["tool_calls"]:
                    func_info = call.get("function", {})
                    name = func_info.get("name")
                    try:
                        args = json.loads(func_info.get("arguments", "{}"))
                        if name == "read":
                            path = args.get("path", "")
                            if path == last_read_path:
                                self.logger.debug(f"Dropping redundant read: {path}")
                                continue
                            last_read_path = path
                        elif name in {"which", "ls"}:
                            cmd_sig = (name, args)
                            if cmd_sig == last_check_cmd:
                                self.logger.debug(
                                    f"Dropping redundant check: {name} {args}"
                                )
                                continue
                            last_check_cmd = cmd_sig
                        new_tool_calls.append(call)
                    except json.JSONDecodeError:
                        new_tool_calls.append(call)

                if (
                    "tool_calls" in msg
                    and len(msg["tool_calls"]) > 0
                    and not new_tool_calls
                ):
                    skip_msg = True
                    if (i + 1) < len(messages) and messages[i + 1].get(
                        "role"
                    ) == "tool":
                        i += 1
                elif new_tool_calls:
                    if len(new_tool_calls) < len(msg["tool_calls"]):
                        msg = {**msg, "tool_calls": new_tool_calls}

                if skip_msg:
                    i += 1
                    continue

            msg = self._desensitize_text(msg)
            cleaned.append(msg)
            i += 1

        return cleaned

    def run_data_frame(
        self,
        df: pd.DataFrame,
        input_trajectory_key: str,
        output_key: str,
    ):
        rtn = []
        for x in tqdm(df.to_dict(orient="records")):
            new_d = copy.copy(x[input_trajectory_key])
            messages = x[input_trajectory_key]["messages"]
            messages = self._clean_trajectory(messages)
            new_d["messages"] = messages
            new_d["total_steps"] = len(messages)
            new_d["final_output"] = self._desensitize_text(new_d["final_output"])
            x[output_key] = new_d
            rtn.append(x)
        return pd.DataFrame(rtn)

    def run(
        self,
        storage: DataFlowStorage,
        input_trajectory_key: str,
        output_key: str,
    ) -> str:
        df = storage.read("dataframe")
        cleaned_df = self.run_data_frame(df, input_trajectory_key, output_key)
        storage.write(cleaned_df)
        return output_key
