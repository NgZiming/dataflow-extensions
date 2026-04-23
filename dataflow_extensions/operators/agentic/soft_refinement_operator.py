import json
import pandas as pd
from typing import Any, List, Dict

from dataflow import get_logger
from dataflow.core import OperatorABC, LLMServingABC
from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.utils.storage import DataFlowStorage


@OPERATOR_REGISTRY.register()
class SoftRefinementOperator(OperatorABC):
    """
    针对合成轨迹数据的语义精炼算子 (LLM-based)。

    主要功能:
    1. 剔除表演性叙述:删除 AI 习惯性的填充词、无意义的自我确认等。
    2. 剔除无效失败螺旋:识别并删除反复尝试同一错误操作且无进展的循环。
    3. 语义压缩:在保留核心逻辑链条的前提下,精简冗余的对话轮次。

    实现机制:
    - 采用滑动窗口分片处理长轨迹,防止超出 LLM 上下文限制。
    - 批量调用 LLMServingABC 实现高效精炼。
    """

    def __init__(self, config: dict | None = None):
        self.logger = get_logger()
        self.config = config or {}
        self.max_chars = self.config.get("max_chars", 10000)
        self.overlap_chars = self.config.get("overlap_chars", 1000)
        self.system_prompt = self.config.get(
            "system_prompt",
            "You are an expert data scientist specializing in AI agent trajectory refinement.",
        )
        self.prompt_template = self.config.get(
            "prompt_template",
            "You are reviewing a **fragment (chunk)** of a larger dialogue trajectory. "
            "Your task is to refine this specific segment by removing redundant or low-value turns while ensuring that the logical flow remains intact for the overall trajectory.\n\n"
            "### Goals:\n"
            "1. **Remove Performative Narrations**: Delete turns that contain filler words, "
            "habitual AI phrases (e.g., 'Let me first check...', 'Now that I have...'), "
            "or unnecessary self-confirmations that do not add logical value.\n"
            "2. **Eliminate Failure Spirals**: Identify and remove sequences where the agent "
            "repeatedly attempts the same failing action without any change in strategy or "
            "new information, keeping only the first failure and the eventual resolution/pivot.\n"
            "3. **Preserve Core Logic & Boundaries**: Ensure all critical tool calls, successful "
            "results, and the final reasoning chain are strictly preserved. Since this is a chunk, "
            "be cautious not to remove steps at the beginning or end of this fragment that may be "
            "essential for the continuity of the preceding or following chunks.\n\n"
            "### Constraints:\n"
            "- Return the refined trajectory as a JSON list of messages.\n"
            "- Do NOT change the content of the messages you keep.\n"
            "- Do NOT add any explanations or preamble. Return ONLY the JSON list.\n\n"
            "### Trajectory Chunk to Refine:\n"
            "{messages_str}",
        )
        self.llm_serving: LLMServingABC | None = None

    @staticmethod
    def get_desc(lang: str = "zh"):
        if lang == "zh":
            return "使用 LLM 对轨迹进行语义精炼:剔除表演性叙述和无效失败循环。"
        return "Use LLM to refine trajectories semantically: remove performative narrations and invalid failure spirals."

    def _clean_json_response(self, resp: str) -> str:
        """Simply remove markdown json tags if present."""
        resp = resp.strip()
        if resp.startswith("```json"):
            resp = resp[7:]
        if resp.endswith("```"):
            resp = resp[:-3]
        return resp.strip()

    def _build_prompt(self, chunk_messages: List[Dict]) -> str:
        """构建分片精炼 Prompt。"""
        messages_str = json.dumps(chunk_messages, ensure_ascii=False, indent=2)
        return self.prompt_template.format(messages_str=messages_str)

    def _split_trajectory(self, messages: List[Dict]) -> List[List[Dict]]:
        """使用基于字符长度的滑动窗口将轨迹切分为 Chunk。"""
        chunks = []
        if not messages:
            return chunks

        current_chunk = []
        current_length = 0

        # To handle overlap, we keep track of the messages that can be carried over
        start_idx = 0
        while start_idx < len(messages):
            # Build a chunk until it hits max_chars
            chunk_messages = []
            chunk_len = 0

            for i in range(start_idx, len(messages)):
                msg_str = json.dumps(messages[i], ensure_ascii=False)
                msg_len = len(msg_str)

                if chunk_len + msg_len > self.max_chars and chunk_messages:
                    break

                chunk_messages.append(messages[i])
                chunk_len += msg_len

            chunks.append(chunk_messages)

            # Move start_idx forward.
            # To implement overlap, we need to go back from the current end by overlap_chars
            end_idx = start_idx + len(chunk_messages)
            if end_idx >= len(messages):
                break

            # Find the new start_idx that provides approx overlap_chars of content
            overlap_sum = 0
            backtrack_count = 0
            for i in range(end_idx - 1, start_idx - 1, -1):
                msg_len = len(json.dumps(messages[i], ensure_ascii=False))
                overlap_sum += msg_len
                backtrack_count += 1
                if overlap_sum >= self.overlap_chars:
                    break

            start_idx = end_idx - backtrack_count

            # Safety break to prevent infinite loops if a single message is larger than max_chars
            if (
                len(chunk_messages) == 1
                and len(json.dumps(messages[start_idx], ensure_ascii=False))
                > self.max_chars
            ):
                start_idx += 1

        return chunks

    def _merge_chunks(self, chunks_results: List[List[Dict]]) -> List[str]:
        """合并分片结果并提取保留的消息 ID。"""
        merged_ids = []
        seen_ids = set()

        for chunk in chunks_results:
            for msg in chunk:
                msg_id = msg.get("id")
                if not msg_id:
                    continue
                if msg_id in seen_ids:
                    continue
                seen_ids.add(msg_id)
                merged_ids.append(msg_id)
        return merged_ids

    def run_data_frame(
        self, df: pd.DataFrame, input_trajectory_key: str, output_key: str
    ):
        # Initialize LLM service
        if self.llm_serving is None:
            # Assume LLMServingABC instance is injected or handled in run()
            pass

        records = df.to_dict(orient="records")
        all_prompts = []
        mapping = []  # (record_index, chunk_index)

        # 1. Collect all chunks from all trajectories
        for idx, x in enumerate(records):
            trajectory_data = x.get(input_trajectory_key)
            if trajectory_data is None:
                continue

            if isinstance(trajectory_data, dict):
                # Primary: Look for 'messages' directly in the trajectory object (per Schema)
                if "messages" in trajectory_data:
                    messages = trajectory_data["messages"]
                # Secondary: Handle cases where it might be nested under another 'trajectory' key
                elif "trajectory" in trajectory_data:
                    inner = trajectory_data["trajectory"]
                    if isinstance(inner, dict) and "messages" in inner:
                        messages = inner["messages"]
                    elif isinstance(inner, list):
                        messages = inner
                    else:
                        messages = None
                else:
                    messages = None
            elif isinstance(trajectory_data, list):
                messages = trajectory_data
            else:
                messages = None

            if isinstance(messages, list) and self.llm_serving:
                chunks = self._split_trajectory(messages)
                for c_idx, chunk in enumerate(chunks):
                    all_prompts.append(self._build_prompt(chunk))
                    mapping.append((idx, c_idx))

        if not all_prompts:
            # No valid trajectories to refine, just copy or handle as needed
            for x in records:
                x[output_key] = x.get(input_trajectory_key)
            return pd.DataFrame(records)

        # 2. Batch generate all responses
        try:
            responses = self.llm_serving.generate_from_input(
                user_inputs=all_prompts,
                system_prompt="You are an expert data scientist specializing in AI agent trajectory refinement.",
            )
        except Exception as e:
            self.logger.error(f"LLM batch generate failed: {e}")
            for x in records:
                x[output_key] = x.get(input_trajectory_key)
            return pd.DataFrame(records)

        # 3. Map responses back to trajectories
        # Pre-initialize chunk lists for each record
        traj_chunk_results = [[] for _ in range(len(records))]

        for (rec_idx, chunk_idx), resp in zip(mapping, responses):
            try:
                cleaned_resp = self._clean_json_response(resp)
                cleaned_chunk = json.loads(cleaned_resp)
                if isinstance(cleaned_chunk, list):
                    traj_chunk_results[rec_idx].append((chunk_idx, cleaned_chunk))
            except json.JSONDecodeError:
                self.logger.warning(
                    f"LLM returned invalid JSON for record {rec_idx} chunk {chunk_idx}."
                )

        # 4. Merge chunks for each trajectory
        for idx, x in enumerate(records):
            chunks_for_this_traj = traj_chunk_results[idx]
            if not chunks_for_this_traj:
                x[output_key] = []
                continue

            # Sort by chunk index to maintain order before merging
            chunks_for_this_traj.sort(key=lambda item: item[0])
            ordered_chunks = [item[1] for item in chunks_for_this_traj]
            x[output_key] = self._merge_chunks(ordered_chunks)

        return pd.DataFrame(records)

    def run(
        self,
        storage: DataFlowStorage,
        input_trajectory_key: str,
        output_key: str,
        llm_serving: LLMServingABC,
    ) -> str:
        self.llm_serving = llm_serving
        df = storage.read("dataframe")
        refined_df = self.run_data_frame(df, input_trajectory_key, output_key)
        storage.write(refined_df)
        return output_key
