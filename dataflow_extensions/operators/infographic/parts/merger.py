import pandas as pd

from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow import get_logger
from dataflow.utils.storage import DataFlowStorage
from dataflow.core import OperatorABC


@OPERATOR_REGISTRY.register()
class InfographicPromptMerger(OperatorABC):
    """
    信息图提示词合并器。

    将多个独立的信息图部分合并为一个完整的 JSON 对象。

    依赖关系说明：
        - 输入依赖通过具名 kwargs `**input_previous_outputs_key` 传递
        - 这样依赖分析系统可以直接识别参数名，准确追踪数据流
    """

    def __init__(self):
        self.logger = get_logger()

    @staticmethod
    def get_desc(lang: str = "zh"):
        if lang == "zh":
            return (
                "合并多个独立的信息图部分为一个完整的 JSON 对象。\n"
                "输入参数：\n"
                "- input_topic_key: 输入主题字段名\n"
                "- input_content_key: 输入内容字段名\n"
                "- input_style_key: 输入样式字段名\n"
                "- **input_previous_outputs_key: 前序输出字段（可变参数）\n"
                "- output_key: 输出字段名\n"
                "输出字段：\n"
                "- generated_prompt: 合并后的完整 JSON 对象"
            )
        else:
            return (
                "Merges multiple infographic parts into a single complete JSON object.\n"
                "Input fields: topic, content, style, and variable previous outputs\n"
                "Output field: generated_prompt"
            )

    def run(
        self,
        storage: DataFlowStorage,
        input_topic_key: str,
        input_content_key: str,
        input_style_key: str,
        output_key: str = "generated_prompt",
        **input_previous_outputs_key,
    ):
        """
        合并多个部分为一个完整的 JSON 对象。

        依赖字段通过具名 kwargs 传递，以便依赖分析系统准确追踪数据流：
            - **input_previous_outputs_key: 前序输出字段名（可变参数）

        调用示例：
            merger.run(
                storage=storage,
                input_topic_key="prompt",
                input_content_key="response",
                input_style_key="selected_style",
                output_key="generated_prompt",
                input_prev_1="part12_config_style",
                input_prev_2="part34_text_system",
                input_prev_3="part5_nodes",
                input_prev_4="part78_final_constraints",
            )

        Args:
            storage: DataFlowStorage 实例
            input_topic_key: 输入主题字段名
            input_content_key: 输入内容字段名
            input_style_key: 输入样式字段名
            output_key: 输出字段名（默认为 "generated_prompt"）
            **input_previous_outputs_key: 前序输出字段名（可变参数）
                - 键名需以 `input_` 开头
                - 值为实际的字段名
                - 包含所有需要合并的部分输出

        Returns:
            str: 输出字段名
        """
        self.output_key = output_key
        self.logger.info(f"▶️ 运行 {self.__class__.__name__}...")

        dataframe: pd.DataFrame = storage.read("dataframe")
        self.logger.info(f"📊 加载 {len(dataframe)} 行用于合并")

        # 检查存在的部分（通过 kwargs 值获取实际字段名）
        existing_parts = [
            k for k in input_previous_outputs_key.values() if k in dataframe.columns
        ]
        self.logger.info(f"✅ 找到 {len(existing_parts)} 个部分：{existing_parts}")

        if len(existing_parts) == 0:
            self.logger.error("❌ 未找到可合并的部分")
            return self.output_key

        # 合并部分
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
            self.logger.error("❌ 无有效数据可合并")

        storage.write(pd.DataFrame(rtns))
        self.logger.info(f"💾 保存 {len(rtns)} 行合并结果")

        return self.output_key
