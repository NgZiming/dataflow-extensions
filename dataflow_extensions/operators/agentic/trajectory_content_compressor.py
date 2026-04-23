import json
import pandas as pd
from typing import Any, List, Dict

from dataflow import get_logger
from dataflow.core import OperatorABC
from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.utils.storage import DataFlowStorage


@OPERATOR_REGISTRY.register()
class TrajectoryContentCompressor(OperatorABC):
    """
    轨迹内容压缩算子。
    用于在语义精炼 (Soft Refinement) 之前，将超长消息内容替换为摘要或截断形式，
    以减少 LLM 的 token 消耗并提高精炼精度。

    本算子不删除轮次，仅压缩单条消息内部的内容。
    """

    def __init__(self, config: dict | None = None):
        self.logger = get_logger()
        self.config = config or {}
        # 触发截断的阈值
        self.max_content_len = self.config.get("max_content_len", 2000)
        # 保留头部和尾部的长度
        self.keep_len = self.config.get("keep_len", 1000)

    @staticmethod
    def get_desc(lang: str = "zh"):
        if lang == "zh":
            return (
                "压缩轨迹中的超长内容（如巨大的工具返回结果），以便于后续的语义精炼。"
            )
        return "Compress oversized content in trajectories (e.g., huge tool results) to facilitate subsequent semantic refinement."

    def _compress_text(self, text: Any) -> Any:
        """对单个文本进行截断压缩。"""
        if not isinstance(text, str):
            return text

        if len(text) <= self.max_content_len:
            return text

        # 头尾保留法
        head = text[: self.keep_len]
        tail = text[-self.keep_len :]
        truncated = (
            f"{head}\n\n... [Content truncated for refinement: "
            f"total length {len(text)} chars] ...\n\n{tail}"
        )
        return truncated

    def _compress_message(self, msg: Dict) -> Dict:
        """递归压缩消息中的所有潜在长文本字段。"""
        # 浅拷贝，避免修改原数据
        new_msg = msg.copy()

        # 1. 压缩 content
        if "content" in new_msg and new_msg["content"]:
            new_msg["content"] = self._compress_text(new_msg["content"])

        # 2. 压缩 reasoning_content
        if "reasoning_content" in new_msg and new_msg["reasoning_content"]:
            new_msg["reasoning_content"] = self._compress_text(
                new_msg["reasoning_content"]
            )

        # 3. 压缩 tool_calls 中的 arguments
        if "tool_calls" in new_msg and isinstance(new_msg["tool_calls"], list):
            new_tool_calls = []
            for call in new_msg["tool_calls"]:
                new_call = call.copy()
                if "function" in new_call and "arguments" in new_call["function"]:
                    args = new_call["function"]["arguments"]
                    new_call["function"]["arguments"] = self._compress_text(args)
                new_tool_calls.append(new_call)
            new_msg["tool_calls"] = new_tool_calls

        return new_msg

    def run_data_frame(
        self, df: pd.DataFrame, input_trajectory_key: str, output_key: str
    ):
        rtn = []
        for x in df.to_dict(orient="records"):
            trajectory_data = x.get(input_trajectory_key)
            if trajectory_data is None:
                x[output_key] = None
                rtn.append(x)
                continue

            # 兼容包裹格式
            if isinstance(trajectory_data, dict) and "trajectory" in trajectory_data:
                messages = trajectory_data["trajectory"]
            elif isinstance(trajectory_data, list):
                messages = trajectory_data
            else:
                messages = None

            if isinstance(messages, list):
                # 压缩所有消息，生成一个新的轨迹列表
                compressed_messages = [self._compress_message(m) for m in messages]
                x[output_key] = compressed_messages
            else:
                x[output_key] = trajectory_data

            rtn.append(x)
        return pd.DataFrame(rtn)

    def run(
        self, storage: DataFlowStorage, input_trajectory_key: str, output_key: str
    ) -> str:
        df = storage.read("dataframe")
        compressed_df = self.run_data_frame(df, input_trajectory_key, output_key)
        storage.write(compressed_df)
        return output_key
