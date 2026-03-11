import pandas as pd

from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow import get_logger
from dataflow.utils.storage import DataFlowStorage
from dataflow.core import OperatorABC


@OPERATOR_REGISTRY.register()
class InfographicPromptMerger(OperatorABC):
    """
    Infographic Prompt Merger

    Merges 4 combined parts into a single complete JSON object.
    """

    def __init__(self):
        self.logger = get_logger()

    @staticmethod
    def get_desc(lang: str = "zh"):
        if lang == "zh":
            return (
                "合并 4 个独立的信息图部分为一个完整的 JSON 对象。\n"
                "输入字段：part12_config_style, part34_text_system, part5_nodes, part78_final_constraints\n"
                "输出字段：generated_prompt"
            )
        else:
            return (
                "Merges 4 combined infographic parts into a single complete JSON object.\n"
                "Input fields: part12_config_style, part34_text_system, part5_nodes, part78_final_constraints\n"
                "Output field: generated_prompt"
            )

    def run(
        self,
        storage: DataFlowStorage,
        input_topic_key: str,
        input_content_key: str,
        input_style_key: str,
        input_previous_outputs_key: list[str],
        output_key: str = "generated_prompt",
    ):
        """
        Merge 4 combined parts into a single JSON object

        Args:
            storage: DataFlowStorage instance
            output_key: Output field name (defaults to "generated_prompt")

        Returns:
            output_key: The output field name
        """
        self.output_key = output_key
        self.logger.info(f"Running {self.__class__.__name__}...")

        dataframe: pd.DataFrame = storage.read("dataframe")
        self.logger.info(f"Loaded {len(dataframe)} rows for merging")

        # Check which parts exist (new combined parts)
        existing_parts = [
            k for k in input_previous_outputs_key if k in dataframe.columns
        ]
        self.logger.info(f"Found {len(existing_parts)} parts: {existing_parts}")

        if len(existing_parts) == 0:
            self.logger.error("No parts found to merge")
            return self.output_key

        # Merge parts
        rtns: list[dict] = []

        for _, row in dataframe.iterrows():
            merged = {}
            has_data = False

            for part_key in existing_parts:
                part_value = row.get(part_key)
                if part_value and isinstance(part_value, dict):
                    merged.update(part_value)
                    has_data = True

            if has_data:
                topic = row.get(input_topic_key, "")
                if isinstance(topic, dict):
                    topic = topic.get("title", "")
                rtns.append(
                    {
                        "id": row.get("id", None),
                        "topic": topic,
                        "content": row.get(input_content_key, ""),
                        "style": row.get(input_style_key, {}),
                        self.output_key: merged,
                    }
                )

        if not rtns:
            self.logger.error("No valid data to merge")

        storage.write(pd.DataFrame(rtns))
        self.logger.info(f"Saved {len(rtns)} merged rows")

        return self.output_key
