import copy
import json
import pandas as pd

from typing import Any, List, Dict

import jieba_fast

from tqdm import tqdm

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
    - 采用基于 token 计数的滑动窗口分片处理长轨迹,防止超出 LLM 上下文限制。
    - 批量调用 LLMServingABC 实现高效精炼。
    """

    def __init__(
        self,
        llm_serving: LLMServingABC,
        max_tokens: int = 10000,
        overlap_tokens: int = 1000,
        system_prompt: str = "You are an expert data scientist specializing in AI agent trajectory refinement.",
        prompt_template: str | None = None,
    ):
        self.logger = get_logger()
        self.max_tokens = max_tokens
        self.overlap_tokens = overlap_tokens
        self.system_prompt = system_prompt
        self.prompt_template = prompt_template or (
            "You are reviewing a **compressed fragment (chunk)** of a larger dialogue trajectory. "
            "Please note: To fit within context limits, the input has undergone preliminary token-level compression. "
            "This means some non-essential descriptive details may be simplified, but all critical tool calls, execution results, "
            "and core logic chains have been strictly preserved.\n\n"
            "Your task is to perform **semantic refinement**. Instead of returning the full messages, you must only output a **decision map** of which message IDs to keep or drop.\n\n"
            "### Goals:\n"
            "1. **Identify and Drop Performative Narrations [PERFORM]**: Turns containing filler words, habitual AI phrases (e.g., 'Let me first check...'), or unnecessary self-confirmations.\n"
            "2. **Identify and Drop Failure Spirals [SPIRAL]**: Sequences where the agent repeatedly attempts the same failing action without strategy change.\n"
            "3. **Identify and Drop Redundancies [REDUNDANT]**: Turns that repeat information already present or provide no new logical value.\n"
            "4. **Strictly Preserve Core Logic**: All critical tool calls, successful results, and final reasoning MUST be kept.\n\n"
            "### Output Format (Strict JSON):\n"
            "Return ONLY a JSON object with two keys:\n"
            "- `keep`: A list of IDs for messages that MUST be preserved.\n"
            "- `drop`: A dictionary where keys are IDs of dropped messages and values are brief reasons using tags like [PERFORM], [SPIRAL], or [REDUNDANT].\n\n"
            "Example:\n"
            "{{\n"
            '  "keep": ["m1", "m4"],\n'
            '  "drop": {{"m2": "[PERFORM] filler words", "m3": "[SPIRAL] repetitive fail"}}\n'
            "}}\n\n"
            "### Trajectory Chunk to Refine:\n"
            "{messages_str}"
        )
        self.llm_serving: LLMServingABC = llm_serving

    @staticmethod
    def get_desc(lang: str = "zh"):
        if lang == "zh":
            return "使用 LLM 对轨迹进行语义精炼:剔除表演性叙述和无效失败循环。"
        return "Use LLM to refine trajectories semantically: remove performative narrations and invalid failure spirals."

    def _get_token_count(self, text: str) -> int:
        """使用 jieba_fast 快速估算 token 数量。"""
        return sum([1 for _ in jieba_fast.cut(text)])

    def _clean_json_response(self, resp: str) -> str:
        """Simply remove markdown json tags if present."""
        resp = resp.strip()
        if resp.startswith("```json"):
            resp = resp[7:]
        if resp.startswith("```"):
            resp = resp[3:]
        if resp.endswith("```"):
            resp = resp[:-3]
        return resp.strip()

    def _build_prompt(self, chunk_messages: List[Dict]) -> str:
        """构建分片精炼 Prompt。"""
        messages_str = json.dumps(chunk_messages, ensure_ascii=False, indent=2)
        return self.prompt_template.format(messages_str=messages_str)

    def _split_trajectory(self, messages: List[Dict]) -> List[List[Dict]]:
        """使用基于 token 计数的滑动窗口将轨迹切分为 Chunk。
        优化：预计算所有消息的 token 长度以提升性能。
        """
        chunks = []
        if not messages:
            return chunks

        # 预计算每条消息的 Token 长度，避免在循环中重复调用分词器
        token_lengths = [
            self._get_token_count(json.dumps(m, ensure_ascii=False))
            for m in tqdm(messages)
        ]

        start_idx = 0
        while start_idx < len(messages):
            chunk_messages = []
            current_tokens = 0

            for i in range(start_idx, len(messages)):
                msg_tokens = token_lengths[i]

                if current_tokens + msg_tokens > self.max_tokens and chunk_messages:
                    break

                chunk_messages.append(messages[i])
                current_tokens += msg_tokens

            chunks.append(chunk_messages)

            end_idx = start_idx + len(chunk_messages)
            if end_idx >= len(messages):
                break

            # 回溯以实现 overlap_tokens
            overlap_sum = 0
            backtrack_count = 0
            for i in range(end_idx - 1, start_idx - 1, -1):
                overlap_sum += token_lengths[i]
                backtrack_count += 1
                if overlap_sum >= self.overlap_tokens:
                    break

            start_idx = max(start_idx + 1, end_idx - backtrack_count)

            # 安全检查：防止单条消息过大导致死循环
            if (
                len(chunk_messages) == 1
                and token_lengths[start_idx if start_idx < len(token_lengths) else -1]
                > self.max_tokens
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

    def _resolve_messages(self, trajectory_data: Any) -> Any:
        """辅助函数：统一解析轨迹数据中的消息列表。"""
        if isinstance(trajectory_data, dict):
            if "messages" in trajectory_data:
                return trajectory_data["messages"]
            if "trajectory" in trajectory_data:
                inner = trajectory_data["trajectory"]
                return inner["messages"] if isinstance(inner, dict) else inner
        return trajectory_data if isinstance(trajectory_data, list) else None

    def _collect_chunks(
        self, records: List[Dict], input_compressed_trajectory_key: str
    ) -> tuple[List[str], List[tuple[int, int]]]:
        """1. 从所有记录中收集需要处理的轨迹分片。"""
        all_prompts = []
        mapping = []  # (record_index, chunk_index)

        for idx, x in tqdm(enumerate(records), total=len(records)):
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

    def _process_responses(
        self, responses: List[str], mapping: List[tuple[int, int]], num_records: int
    ) -> List[List[tuple[int, List[str]]]]:
        """2. 将 LLM 的响应（决策映射）映射回对应的记录和分片。"""
        traj_chunk_results = [[] for _ in range(num_records)]

        for (rec_idx, chunk_idx), resp in zip(mapping, responses):
            try:
                cleaned_resp = self._clean_json_response(resp)
                decision = json.loads(cleaned_resp)

                # 提取 keep 列表作为最终保留的 ID 集合
                keep_ids = decision.get("keep", [])
                if isinstance(keep_ids, list):
                    traj_chunk_results[rec_idx].append((chunk_idx, keep_ids))
                else:
                    self.logger.warning(
                        f"LLM returned invalid 'keep' format for record {rec_idx} chunk {chunk_idx}."
                    )
            except json.JSONDecodeError:
                self.logger.warning(
                    f"LLM returned invalid JSON for record {rec_idx} chunk {chunk_idx}."
                )
        return traj_chunk_results

    def _finalize_records(
        self,
        records: List[Dict],
        traj_chunk_results: List[List[tuple[int, List[str]]]],
        input_full_trajectory_key: str,
        input_compressed_trajectory_key: str,
        output_full_key: str,
        output_compressed_key: str,
    ) -> List[Dict]:
        """3. 根据保留 ID 集合还原完整和压缩的轨迹。"""
        for idx, x in enumerate(records):
            chunks_for_this_traj = traj_chunk_results[idx]

            full_msgs = self._resolve_messages(x.get(input_full_trajectory_key))
            comp_msgs = self._resolve_messages(x.get(input_compressed_trajectory_key))

            if not chunks_for_this_traj or full_msgs is None or comp_msgs is None:
                x[output_full_key] = []
                x[output_compressed_key] = []
                continue

            # 收集所有分片中被标记为 'keep' 的 ID
            seen_ids = set()
            chunks_for_this_traj.sort(key=lambda item: item[0])
            for _, keep_ids in chunks_for_this_traj:
                seen_ids.update(keep_ids)

            # 根据 ID 集合过滤原消息，保证顺序
            full_refined = [msg for msg in full_msgs if msg.get("id") in seen_ids]
            compressed_refined = [msg for msg in comp_msgs if msg.get("id") in seen_ids]

            x[output_full_key] = copy.copy(x[input_full_trajectory_key])
            x[output_full_key]["message"] = full_refined
            x[output_full_key]["total_steps"] = len(full_refined)

            x[output_compressed_key] = copy.copy(x[input_compressed_trajectory_key])
            x[output_compressed_key]["message"] = compressed_refined
            x[output_compressed_key]["total_steps"] = len(compressed_refined)

        return records

    def run_data_frame(
        self,
        df: pd.DataFrame,
        input_full_trajectory_key: str,
        input_compressed_trajectory_key: str,
        output_full_key: str,
        output_compressed_key: str,
    ):
        assert self.llm_serving is not None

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
                system_prompt=self.system_prompt,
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
    ) -> list[str]:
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
