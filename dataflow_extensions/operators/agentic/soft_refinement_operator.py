import copy
import json
import pandas as pd

from typing import Any, List, Dict, Optional

from dataflow import get_logger
from dataflow.core import OperatorABC, LLMServingABC
from dataflow.core.llm_serving import MessageDict, TrajectoryDict
from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.utils.storage import DataFlowStorage


@OPERATOR_REGISTRY.register()
class SoftRefinementOperator(OperatorABC):
    """
    针对合成轨迹数据的语义精炼算子 (LLM-based)。

    主要功能:
    1. 剔除表演性叙述：删除 AI 习惯性的填充词、无意义的自我确认等。
    2. 剔除无效失败螺旋：识别并删除反复尝试同一错误操作且无进展的循环。
    3. 语义压缩：在保留核心逻辑链条的前提下，精简冗余的对话轮次。

    实现机制:
    - 输入为压缩后的轨迹（~80k tokens），一次性处理，无需分片。
    - 接收检索点标注（retrieval_points_annotation）强制保留关键消息。
    - 批量调用 LLMServingABC 实现高效精炼。
    """

    def __init__(
        self,
        llm_serving: LLMServingABC,
        system_prompt: str = "你是一个轨迹分析专家，负责精炼轨迹。已标注关键推理点，必须严格保留。",
        prompt_template: str | None = None,
    ):
        self.logger = get_logger()
        self.system_prompt = system_prompt
        self.prompt_template = prompt_template or (
            "你是一个轨迹分析专家，负责精炼轨迹以提取推理点。\n\n"
            "### ⚠️ 重要：输入内容已被压缩\n"
            "某些消息的 content/reasoning_content/tool_calls.arguments 可能被截断，带有：\n"
            "`... [Content truncated for refinement: total length XXX chars] ...`\n\n"
            "### ⚠️ 重要：推理点标注的指导意义\n"
            "以下标注结果来自 `op_retrieval_point_annotator`，它告诉你哪些消息包含关键推理点：\n\n"
            "**critical_message_ids**：必须保留的 message_id 列表（与 messages[].id 对齐）。这些消息包含：\n"
            "- 搜索/检索工具调用\n"
            "- 推理陈述（initial_exploration/gap_identification/hypothesis_testing/course_correction）\n"
            "- 关键发现或验证结果\n"
            "**删除这些消息会导致推理链断裂，训练数据质量严重下降**！\n\n"
            "**retrieval_points**：每个检索点的详细信息，包括：\n"
            "- message_id: 检索点对应的消息 ID（与 messages[].id 对齐）\n"
            "- reasoning_pattern: 推理模式类型（用于确保多样性）\n"
            "- related_message_ids: 与该推理点相关的消息 ID（需要一起保留）\n"
            "- compression_notes: 标注该点是否有压缩影响\n\n"
            "### 压缩内容的处理原则：\n"
            "1. **不要基于被压缩的内容做精确判断** - 中间信息已丢失\n"
            "2. **优先保留工具调用和关键结果** - 即使内容被压缩\n"
            '3. **如果推理链不完整** - 标记为 [KEEP] 但记录"推理链可能不完整"\n'
            "4. **被压缩的长工具返回** - 如果工具调用本身成功，保留该消息\n"
            "5. **被压缩的 reasoning_content** - 如果前后文有推理模式线索，保留该消息\n\n"
            "### 任务目标：\n"
            "1. **必须保留**（优先级最高）：\n"
            "   - 所有 `critical_message_ids` 中的消息（这些是标注的关键推理点）\n"
            "   - 所有 `retrieval_points` 中的 `related_message_ids`\n"
            "   - 所有搜索/检索工具调用（即使不在标注中）\n"
            "2. **应该保留**（优先级高）：\n"
            "   - 所有推理陈述（initial_exploration/gap_identification/hypothesis_testing/course_correction）\n"
            "   - 关键发现或验证结果\n"
            "3. **可以删除**（优先级低）：\n"
            '   - [PERFORM] 表演性叙述（"让我检查一下...", "好的，我来搜索一下..."）\n'
            "   - [SPIRAL] 重复失败循环（同一问题重复 3 次以上）\n"
            "   - [REDUNDANT] 重复信息（但保留第一次出现的）\n\n"
            "### 精炼原则：\n"
            "- **推理链完整性优先**：宁可保留冗余，不要删除关键推理\n"
            "- **标注结果必须遵守**：`critical_message_ids` 中的消息绝对不能删除\n"
            "- **推理模式多样性**：确保保留至少 3 种不同的推理模式\n\n"
            "### 输出格式（严格 JSON）：\n"
            "Return ONLY a JSON object with three keys:\n"
            "- `keep`: A list of message IDs that MUST be preserved.\n"
            "- `drop`: A dictionary where keys are message IDs of dropped messages and values are brief reasons using tags like [PERFORM], [SPIRAL], or [REDUNDANT].\n"
            "- `preservation_notes`: A string summarizing what was preserved.\n\n"
            "Example:\n"
            "{{\n"
            '  "keep": ["a7f3k9m2", "b4x8n1p5", "c2y6q3r8"],\n'
            '  "drop": {{"d9z5t7w1": "[PERFORM] filler words", "e3v1u4j6": "[SPIRAL] repetitive fail"}},\n'
            '  "preservation_notes": "保留了所有 critical_message_ids 中的 5 条消息，推理模式分布：{{initial_exploration: 1, hypothesis_testing: 3}}" \n'
            "}}\n\n"
            "### 推理点标注结果：\n"
            "{retrieval_points_annotation}\n\n"
            "### 轨迹片段：\n"
            "{messages_str}"
        )
        self.llm_serving: LLMServingABC = llm_serving

    @staticmethod
    def get_desc(lang: str = "zh") -> str:
        if lang == "zh":
            return "使用 LLM 对轨迹进行语义精炼：剔除表演性叙述和无效失败循环。"
        return "Use LLM to refine trajectories semantically: remove performative narrations and invalid failure spirals."

    def _clean_json_response(self, resp: str) -> str:
        """Remove markdown json tags if present."""
        resp = resp.strip()
        if resp.startswith("```json"):
            resp = resp[7:]
        if resp.startswith("```"):
            resp = resp[3:]
        if resp.endswith("```"):
            resp = resp[:-3]
        return resp.strip()

    def _resolve_messages(self, trajectory_data: Any) -> Optional[List[MessageDict]]:
        """统一解析轨迹数据中的消息列表。"""
        if isinstance(trajectory_data, dict):
            if "messages" in trajectory_data:
                return trajectory_data["messages"]
            if "trajectory" in trajectory_data:
                inner = trajectory_data["trajectory"]
                if isinstance(inner, dict) and "messages" in inner:
                    return inner["messages"]
        if isinstance(trajectory_data, list):
            return trajectory_data
        return None

    def _build_prompt(
        self, messages: List[MessageDict], retrieval_points: Optional[Dict] = None
    ) -> str:
        """构建精炼 Prompt。"""
        messages_str = json.dumps(messages, ensure_ascii=False, indent=2)

        # 如果有检索点标注，格式化后添加到 prompt
        retrieval_points_str = ""
        if retrieval_points:
            retrieval_points_str = json.dumps(
                retrieval_points, ensure_ascii=False, indent=2
            )

        return self.prompt_template.format(
            retrieval_points_annotation=retrieval_points_str, messages_str=messages_str
        )

    def run_data_frame(
        self,
        df: pd.DataFrame,
        input_full_trajectory_key: str,
        input_compressed_trajectory_key: str,
        output_full_key: str,
        output_compressed_key: str,
        input_retrieval_points_key: Optional[str] = None,
    ) -> pd.DataFrame:
        """
        对 DataFrame 中的每条记录进行语义精炼。

        Args:
            df: 输入 DataFrame
            input_full_trajectory_key: 完整轨迹的字段名
            input_compressed_trajectory_key: 压缩轨迹的字段名
            output_full_key: 输出完整精炼轨迹的字段名
            output_compressed_key: 输出压缩精炼轨迹的字段名
            input_retrieval_points_key: 检索点标注的字段名（可选）

        Returns:
            处理后的 DataFrame
        """
        assert self.llm_serving is not None

        records = df.to_dict(orient="records")

        # Step 1: 收集所有需要处理的轨迹
        all_prompts = []
        all_full_messages = []
        all_compressed_messages = []
        all_retrieval_points = []

        for x in records:
            # 解析压缩轨迹
            compressed_data = x.get(input_compressed_trajectory_key)
            if compressed_data is None:
                continue

            compressed_messages = self._resolve_messages(compressed_data)
            if (
                not isinstance(compressed_messages, list)
                or len(compressed_messages) == 0
            ):
                continue

            # 解析完整轨迹
            full_data = x.get(input_full_trajectory_key)
            full_messages = self._resolve_messages(full_data)
            if not isinstance(full_messages, list) or len(full_messages) == 0:
                # 如果完整轨迹缺失，使用压缩轨迹作为 fallback
                full_messages = compressed_messages

            # 解析检索点标注
            retrieval_points = None
            if input_retrieval_points_key:
                retrieval_points = x.get(input_retrieval_points_key)

            # 构建 prompt
            prompt = self._build_prompt(compressed_messages, retrieval_points)

            all_prompts.append(prompt)
            all_full_messages.append(full_messages)
            all_compressed_messages.append(compressed_messages)
            all_retrieval_points.append(retrieval_points)

        # 如果没有需要处理的轨迹，直接返回
        if not all_prompts:
            for x in records:
                x[output_full_key] = x.get(input_full_trajectory_key)
                x[output_compressed_key] = x.get(input_compressed_trajectory_key)
            return pd.DataFrame(records)

        # Step 2: 批量调用 LLM
        try:
            self.logger.info(f"Batch refining {len(all_prompts)} trajectories...")
            responses = self.llm_serving.generate_from_input(
                user_inputs=all_prompts,
                system_prompt=self.system_prompt,
            )
        except Exception as e:
            self.logger.error(f"LLM batch refine failed: {e}")
            for x in records:
                x[output_full_key] = x.get(input_full_trajectory_key)
                x[output_compressed_key] = x.get(input_compressed_trajectory_key)
            return pd.DataFrame(records)

        # Step 3: 解析 LLM 响应并过滤轨迹
        for idx, x in enumerate(records):
            if idx >= len(responses):
                continue

            response = responses[idx]
            full_messages = all_full_messages[idx]
            compressed_messages = all_compressed_messages[idx]

            # 解析 JSON 响应
            try:
                cleaned_response = self._clean_json_response(response)
                decision = json.loads(cleaned_response)

                # 提取 keep 列表
                keep_ids = decision.get("keep", [])
                if not isinstance(keep_ids, list):
                    self.logger.warning(
                        f"Record {idx}: 'keep' is not a list, keeping all messages."
                    )
                    keep_ids = [msg.get("id") for msg in full_messages if msg.get("id")]

                # 过滤完整轨迹
                full_refined = [
                    msg for msg in full_messages if msg.get("id") in keep_ids
                ]

                # 过滤压缩轨迹
                compressed_refined = [
                    msg for msg in compressed_messages if msg.get("id") in keep_ids
                ]

                # 构建输出
                full_trajectory_data = x.get(input_full_trajectory_key)
                if isinstance(full_trajectory_data, dict):
                    output_full = full_trajectory_data.copy()
                    output_full["messages"] = full_refined
                    output_full["total_steps"] = len(full_refined)
                else:
                    output_full = {
                        "messages": full_refined,
                        "total_steps": len(full_refined),
                    }

                compressed_trajectory_data = x.get(input_compressed_trajectory_key)
                if isinstance(compressed_trajectory_data, dict):
                    output_compressed = compressed_trajectory_data.copy()
                    output_compressed["messages"] = compressed_refined
                    output_compressed["total_steps"] = len(compressed_refined)
                else:
                    output_compressed = {
                        "messages": compressed_refined,
                        "total_steps": len(compressed_refined),
                    }

                x[output_full_key] = output_full
                x[output_compressed_key] = output_compressed

                # 记录精炼信息
                drop_info = decision.get("drop", {})
                preservation_notes = decision.get("preservation_notes", "")
                self.logger.debug(
                    f"Record {idx}: kept {len(keep_ids)} messages, "
                    f"dropped {len(drop_info)} messages. {preservation_notes}"
                )

            except json.JSONDecodeError as e:
                self.logger.warning(
                    f"Record {idx}: Failed to parse LLM response as JSON: {e}"
                )
                # 如果解析失败，保留所有消息
                x[output_full_key] = x.get(input_full_trajectory_key)
                x[output_compressed_key] = x.get(input_compressed_trajectory_key)

        return pd.DataFrame(records)

    def run(
        self,
        storage: DataFlowStorage,
        input_full_trajectory_key: str,
        input_compressed_trajectory_key: str,
        output_full_key: str,
        output_compressed_key: str,
        input_retrieval_points_key: Optional[str] = None,
    ) -> List[str]:
        """
        从 Storage 读取数据，进行精炼，然后写回 Storage。

        Args:
            storage: 数据存储对象
            input_full_trajectory_key: 完整轨迹的字段名
            input_compressed_trajectory_key: 压缩轨迹的字段名
            output_full_key: 输出完整精炼轨迹的字段名
            output_compressed_key: 输出压缩精炼轨迹的字段名
            input_retrieval_points_key: 检索点标注的字段名（可选）

        Returns:
            输出字段名列表
        """
        df = storage.read("dataframe")
        refined_df = self.run_data_frame(
            df,
            input_full_trajectory_key,
            input_compressed_trajectory_key,
            output_full_key,
            output_compressed_key,
            input_retrieval_points_key,
        )
        storage.write(refined_df)
        return [output_full_key, output_compressed_key]
