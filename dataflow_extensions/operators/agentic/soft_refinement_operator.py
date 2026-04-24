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

    def __init__(self, llm_serving: LLMServingABC, config: dict | None = None):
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
        self.llm_serving: LLMServingABC = llm_serving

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

    def _merge_chunks(
        self,
        chunks_results: List[List[Dict]],
        full_messages: List[Dict],
        compressed_messages: List[Dict],
    ) -> Dict[str, Any]:
        """合并分片结果，并分别从完整轨迹和压缩轨迹中还原内容。"""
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

        # 还原完整内容 (从 full_messages 还原)
        full_refined = [msg for msg in full_messages if msg.get("id") in seen_ids]

        # 还原压缩内容 (从 compressed_messages 还原)
        compressed_refined = [
            msg for msg in compressed_messages if msg.get("id") in seen_ids
        ]

        return {"full": full_refined, "compressed": compressed_refined}

    def _collect_chunks(
        self, records: List[Dict], input_compressed_trajectory_key: str
    ) -> tuple[List[str], List[tuple[int, int]]]:
        """1. 从所有记录中收集需要处理的轨迹分片。"""
        all_prompts = []
        mapping = []  # (record_index, chunk_index)

        for idx, x in enumerate(records):
            compressed_data = x.get(input_compressed_trajectory_key)
            if compressed_data is None:
                continue

            messages = self._resolve_messages(compressed_data)

            if isinstance(messages, list) and self.llm_serving:
                chunks = self._split_trajectory(messages)
                for c_idx, chunk in enumerate(chunks):
                    all_prompts.append(self._build_prompt(chunk))
                    mapping.append((idx, c_idx))

        return all_prompts, mapping

    def _resolve_messages(self, trajectory_data: Any) -> Any:
        """辅助函数：统一解析轨迹数据中的消息列表。"""
        if isinstance(trajectory_data, dict):
            if "messages" in trajectory_data:
                return trajectory_data["messages"]
            if "trajectory" in trajectory_data:
                inner = trajectory_data["trajectory"]
                return inner["messages"] if isinstance(inner, dict) else inner
        return trajectory_data if isinstance(trajectory_data, list) else None

    def _process_responses(
        self, responses: List[str], mapping: List[tuple[int, int]], num_records: int
    ) -> List[List[tuple[int, List[Dict]]]]:
        """2. 将 LLM 的响应映射回对应的记录和分片。"""
        traj_chunk_results = [[] for _ in range(num_records)]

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
        return traj_chunk_results

    def _finalize_records(
        self,
        records: List[Dict],
        traj_chunk_results: List[List[tuple[int, List[Dict]]]],
        input_full_trajectory_key: str,
        input_compressed_trajectory_key: str,
        output_full_key: str,
        output_compressed_key: str,
    ) -> List[Dict]:
        """3. 合并分片结果，还原完整和压缩的轨迹。"""
        for idx, x in enumerate(records):
            chunks_for_this_traj = traj_chunk_results[idx]

            full_msgs = self._resolve_messages(x.get(input_full_trajectory_key))
            comp_msgs = self._resolve_messages(x.get(input_compressed_trajectory_key))

            if not chunks_for_this_traj or full_msgs is None or comp_msgs is None:
                x[output_full_key] = []
                x[output_compressed_key] = []
                continue

            chunks_for_this_traj.sort(key=lambda item: item[0])
            ordered_chunks = [item[1] for item in chunks_for_this_traj]

            merge_result = self._merge_chunks(ordered_chunks, full_msgs, comp_msgs)
            x[output_full_key] = merge_result["full"]
            x[output_compressed_key] = merge_result["compressed"]

        return records

    def run_data_frame(
        self,
        df: pd.DataFrame,
        input_full_trajectory_key: str,
        input_compressed_trajectory_key: str,
        output_full_key: str,
        output_compressed_key: str,
    ):
        records = df.to_dict(orient="records")

        # Step 1: Collect
        all_prompts, mapping = self._collect_chunks(
            records, input_compressed_trajectory_key
        )

        if not all_prompts:
            for x in records:
                x[output_full_key] = x.get(input_full_trajectory_key)
                x[output_compressed_key] = x.get(input_compressed_trajectory_key)
            return pd.DataFrame(records)

        # Step 2: Generate (The only part that depends on external LLM)
        try:
            responses = self.llm_serving.generate_from_input(
                user_inputs=all_prompts,
                system_prompt="You are an expert data scientist specializing in AI agent trajectory refinement.",
            )
        except Exception as e:
            self.logger.error(f"LLM batch generate failed: {e}")
            for x in records:
                x[output_full_key] = x.get(input_full_trajectory_key)
                x[output_compressed_key] = x.get(input_compressed_trajectory_key)
            return pd.DataFrame(records)

        # Step 3: Process Responses
        traj_chunk_results = self._process_responses(responses, mapping, len(records))

        # Step 4: Finalize
        final_records = self._finalize_records(
            records,
            traj_chunk_results,
            input_full_trajectory_key,
            input_compressed_trajectory_key,
            output_full_key,
            output_compressed_key,
        )

        return pd.DataFrame(final_records)

    def run(
        self,
        storage: DataFlowStorage,
        input_full_trajectory_key: str,
        input_compressed_trajectory_key: str,
        output_full_key: str,
        output_compressed_key: str,
        llm_serving: LLMServingABC,
    ) -> list[str]:
        self.llm_serving = llm_serving
        df = storage.read("dataframe")
        refined_df = self.run_data_frame(
            df,
            input_full_trajectory_key,
            input_compressed_trajectory_key,
            output_full_key,
            output_compressed_key,
        )
        storage.write(refined_df)
        return [output_full_key, output_compressed_key]
