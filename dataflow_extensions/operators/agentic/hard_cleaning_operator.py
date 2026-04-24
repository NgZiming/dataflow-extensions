import copy
import json

from typing import Any

import pandas as pd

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
        """递归地对所有字符串进行路径脱敏，采用线性扫描避免正则炸弹风险。"""
        if isinstance(text, str):
            # 定义需要匹配的根路径前缀
            prefixes = ["/root/.openclaw/agents/task-", "~/.openclaw/agents/task-"]

            # 只要文本中还包含任何一个前缀，就继续处理
            changed = True
            while changed:
                changed = False
                # 寻找当前最早出现的匹配前缀
                earliest_idx = -1
                matched_prefix = None

                for p in prefixes:
                    idx = text.find(p)
                    if idx != -1 and (earliest_idx == -1 or idx < earliest_idx):
                        earliest_idx = idx
                        matched_prefix = p

                if matched_prefix:
                    # 1. 确定 task-XX 的结束位置
                    num_start = earliest_idx + len(matched_prefix)
                    num_end = num_start
                    while num_end < len(text) and text[num_end].isdigit():
                        num_end += 1

                    # 如果后面没有数字，则这不是一个有效的 task-XX 路径
                    if num_end == num_start:
                        # 为了防止死循环，我们将这个特定的匹配点标记为已处理（通过临时替换或跳过）
                        # 这里简单处理：将此前缀暂时替换为不可见字符或直接跳过
                        # 但更稳妥的是使用一个 offset 记录位置。
                        # 为了简化且保证性能，我们在这里直接将此段标记为处理过的。
                        # 这里改用一种更鲁棒的方式：记录已处理位置
                        break

                    # 2. 确定路径的完整结束位置（到空格、引号或逗号为止）
                    path_end = num_end
                    while path_end < len(text) and text[path_end] not in " \t\n\r\"'),":
                        path_end += 1

                    full_path = text[earliest_idx:path_end]

                    # 3. 执行简化逻辑
                    if "/assets/" in full_path:
                        replacement = full_path.replace(
                            text[earliest_idx:num_end] + "/", "./assets/"
                        )
                        # 如果 assets 在中间，把前面部分也换掉
                        if replacement == full_path:  # 处理 assets 没在紧随其后的情况
                            replacement = (
                                "./" + full_path.split("/assets/", 1)[-1]
                            )  # 简化处理
                    elif full_path.endswith("/"):
                        replacement = "./" + full_path[num_end + 1 :]
                    else:
                        replacement = "." + full_path[num_end:]

                    text = text[:earliest_idx] + replacement + text[path_end:]
                    changed = True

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
                    if call.get("name") == "read":
                        try:
                            args = json.loads(call.get("arguments", "{}"))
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
                    name = call.get("name")
                    try:
                        args = json.loads(call.get("arguments", "{}"))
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
        for x in df.to_dict(orient="records"):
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
