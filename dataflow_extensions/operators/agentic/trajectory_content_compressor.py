import json
import copy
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

    def __init__(
        self,
        max_content_len: int = 2000,
        keep_len: int = 1000,
        **kwargs,
    ):
        self.logger = get_logger()
        self.max_content_len = max_content_len
        self.keep_len = keep_len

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
        # 使用深拷贝，彻底避免修改原输入数据的引用污染
        new_msg = copy.deepcopy(msg)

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
            for call in new_msg["tool_calls"]:
                if "function" in call and "arguments" in call["function"]:
                    args = call["function"]["arguments"]
                    try:
                        # 尝试规范化 JSON 字符串，避免压缩时截断不一致
                        args = json.dumps(json.loads(args), ensure_ascii=False)
                    except:
                        pass
                    call["function"]["arguments"] = self._compress_text(args)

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

            # 严格遵循标准包裹格式: {"messages": [...], ...}
            if isinstance(trajectory_data, dict) and "messages" in trajectory_data:
                messages = trajectory_data["messages"]
                # 压缩消息
                compressed_messages = [self._compress_message(m) for m in messages]

                # 保持原字典结构，仅替换 messages 内容
                new_trajectory_data = trajectory_data.copy()
                new_trajectory_data["messages"] = compressed_messages
                x[output_key] = new_trajectory_data
            else:
                # 如果不符合标准包裹格式，则视为不可压缩或异常数据，原样返回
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
