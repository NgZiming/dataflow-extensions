from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow import get_logger

from dataflow.utils.storage import DataFlowStorage
from dataflow.core import OperatorABC
from dataflow.core import LLMServingABC

import json
import re
import random

import pandas as pd


class InfographicPartBaseGenerator(OperatorABC):
    """
    信息图各部分提示词生成基类。

    生成信息图提示的单个部分。子类应定义具体的提示词模板和输出键。

    依赖关系说明：
        - 输入依赖通过具名 kwargs `**input_previous_outputs_key` 传递
        - 这样依赖分析系统可以直接识别参数名，准确追踪数据流

    注意：此类为抽象类，不应注册到 OPERATOR_REGISTRY。
    """

    PROMPT_TEMPLATE = ""
    OUTPUT_KEY = "part_output"
    PART_NAME = "base"

    # 默认宽高比权重
    ASPECT_RATIO_WEIGHTS = [
        {"ratio": "1:1", "weight": 0.2},
        {"ratio": "9:16", "weight": 0.2},
        {"ratio": "16:9", "weight": 0.2},
        {"ratio": "3:4", "weight": 0.06},
        {"ratio": "4:3", "weight": 0.06},
        {"ratio": "3:2", "weight": 0.06},
        {"ratio": "2:3", "weight": 0.06},
        {"ratio": "5:4", "weight": 0.06},
        {"ratio": "4:5", "weight": 0.06},
        {"ratio": "21:9", "weight": 0.04},
    ]

    def __init__(
        self,
        llm_serving: LLMServingABC,
        language: str = "Simplified Chinese",
    ):
        self.logger = get_logger()
        self.llm_serving = llm_serving
        self.language = language

    @staticmethod
    def get_desc(lang: str = "zh"):
        if lang == "zh":
            return (
                f"生成信息图提示的 {OPERATOR_REGISTRY.register.__name__} 部分。\n"
                "输入参数：\n"
                "- llm_serving: LLM 服务对象\n"
                "- language: 语言，默认 'Simplified Chinese'\n"
                "- 依赖字段通过具名 kwargs 传递：\n"
                "  - input_topic_key: 输入主题字段名\n"
                "  - input_content_key: 输入内容字段名\n"
                "  - **input_previous_outputs_key: 前序输出字段（可变参数）\n"
                "  - output_key: 输出字段名\n"
                "输出参数：\n"
                "- DataFrame 包含生成的部分 JSON\n"
            )
        else:
            return f"Generates the {OPERATOR_REGISTRY.register.__name__} section of infographic prompt."

    def _clean_json_output(self, text: str) -> str:
        """清理 LLM 输出，移除 Markdown 代码块标记。

        Args:
            text: LLM 原始输出文本

        Returns:
            str: 清理后的 JSON 字符串
        """
        if not text or not isinstance(text, str):
            return ""
        cleaned = re.sub(r"^```\s*json\s*\n?", "", text, flags=re.IGNORECASE)
        cleaned = re.sub(r"\n?```$", "", text, flags=re.IGNORECASE)
        cleaned = cleaned.strip()
        return cleaned

    def _get_random_aspect_ratio(self) -> str:
        """根据权重随机选择一个宽高比。

        Returns:
            str: 选中的宽高比（如 "16:9"）
        """
        ratios = [item["ratio"] for item in self.ASPECT_RATIO_WEIGHTS]
        weights = [item["weight"] for item in self.ASPECT_RATIO_WEIGHTS]
        return random.choices(ratios, weights=weights, k=1)[0]

    def _format_prompt(
        self,
        topic: str,
        aspect_ratio: str,
        language: str,
        content_description: str,
        previous_output: str = "",
        style_selector_output: dict = None,
    ) -> str:
        """用输入值格式化提示词模板。

        Args:
            topic: 主题内容
            aspect_ratio: 宽高比
            language: 语言
            content_description: 内容描述
            previous_output: 前序输出（JSON 字符串）
            style_selector_output: style_selector 的输出字典

        Returns:
            str: 格式化后的完整提示词
        """
        prompt = (
            self.PROMPT_TEMPLATE.replace("{topic}", topic)
            .replace("{aspect_ratio}", aspect_ratio)
            .replace("{language}", language)
            .replace("{content_description}", content_description)
            .replace("{previous_output}", previous_output)
        )

        # 注入 style_selector 输出（如果可用）
        if style_selector_output:
            prompt = prompt.replace(
                "{Visual_Aesthetics}",
                json.dumps(
                    style_selector_output.get("Visual_Aesthetics", []),
                    ensure_ascii=False,
                ),
            )
            prompt = prompt.replace(
                "{Medium_and_Material}",
                json.dumps(
                    style_selector_output.get("Medium_and_Material", []),
                    ensure_ascii=False,
                ),
            )
            prompt = prompt.replace(
                "{Atmosphere_Setting}",
                json.dumps(
                    style_selector_output.get("Atmosphere_Setting", []),
                    ensure_ascii=False,
                ),
            )
            prompt = prompt.replace(
                "{Image_Quality}",
                json.dumps(
                    style_selector_output.get("Image_Quality", []), ensure_ascii=False
                ),
            )

        return prompt

    def run(
        self,
        storage: DataFlowStorage,
        input_topic_key: str,
        input_content_key: str,
        output_key: str,
        **input_previous_outputs_key,
    ):
        """
        生成信息图提示的一个部分。

        依赖字段通过具名 kwargs 传递，以便依赖分析系统准确追踪数据流：
            - **input_previous_outputs_key: 前序输出字段名（可变参数）

        调用示例：
            operator.run(
                storage=storage,
                input_topic_key="topic",
                input_content_key="content",
                output_key="part_output",
                input_prev_1="style_selector_output",  # 前序依赖字段
                input_prev_2="another_output",         # 可以有多个
            )

        Args:
            storage: DataFlowStorage 实例
            input_topic_key: 输入主题字段名
            input_content_key: 输入内容描述字段名
            output_key: 输出字段名
            **input_previous_outputs_key: 前序输出字段名（可变参数）
                - 键名需以 `input_` 开头
                - 值为实际的字段名
                - 可选，不提供时不依赖前序输出

        Returns:
            str: 输出字段名
        """
        self.output_key = output_key or self.OUTPUT_KEY
        class_name = self.__class__.__name__
        self.logger.info(f"▶️ 运行 {class_name}...")

        # 读取数据
        dataframe: pd.DataFrame = storage.read("dataframe")
        self.logger.info(f"📊 加载数据：{len(dataframe)} 行")

        # 准备输入
        llm_inputs = []
        input_indices = []

        for index, row in dataframe.iterrows():
            topic = row.get(input_topic_key, {})
            if isinstance(topic, dict):
                topic = topic.get("title", "")

            content_description = row.get(input_content_key, "")

            # 根据权重随机选择宽高比
            aspect_ratio = self._get_random_aspect_ratio()

            # 使用实例变量的语言设置
            language = self.language

            # 获取前序输出（如果提供）
            previous_output = ""
            style_selector_output = None

            if input_previous_outputs_key:
                for k in input_previous_outputs_key.keys():
                    assert k.startswith("input_")
                prev_data = {}
                for k in input_previous_outputs_key.values():
                    prev_data.update(row.get(k, {}))

                style_selector_output = {
                    "Visual_Aesthetics": prev_data.get("Visual_Aesthetics", []),
                    "Medium_and_Material": prev_data.get("Medium_and_Material", []),
                    "Atmosphere_Setting": prev_data.get("Atmosphere_Setting", []),
                    "Image_Quality": prev_data.get("Image_Quality", []),
                }

                previous_output = json.dumps(prev_data, ensure_ascii=False, indent=2)

            llm_input = self._format_prompt(
                topic=topic,
                aspect_ratio=aspect_ratio,
                language=language,
                content_description=content_description,
                previous_output=previous_output,
                style_selector_output=style_selector_output,
            )

            llm_inputs.append(llm_input)
            input_indices.append(index)

        # 生成
        try:
            self.logger.info(f"🔄 生成 {self.PART_NAME} 部分...")
            generated_outputs = self.llm_serving.generate_from_input(
                user_inputs=llm_inputs,
                system_prompt="Output pure JSON only.",
                json_schema=None,
            )
            self.logger.info(f"✅ {self.PART_NAME} 部分生成完成")
        except Exception as e:
            self.logger.error(f"❌ {self.PART_NAME} 生成错误：{e}")
            return self.output_key

        # 解析和验证
        valid_outputs = {}
        for i, output in enumerate(generated_outputs):
            original_idx = input_indices[i]

            cleaned = self._clean_json_output(output)

            try:
                parsed = json.loads(cleaned)
                valid_outputs[original_idx] = parsed
            except json.JSONDecodeError as e:
                self.logger.warning(f"⚠️ 行 {original_idx}: JSON 解析失败：{e}")

        # 更新 DataFrame
        if len(valid_outputs) == 0:
            self.logger.error(f"❌ 未生成有效的 {self.PART_NAME} 输出")
            dataframe = dataframe.head(0)
        else:
            valid_indices = sorted(valid_outputs.keys())
            dataframe = dataframe.iloc[valid_indices].copy()
            dataframe[self.output_key] = [valid_outputs[idx] for idx in valid_indices]
            prompt_column_name = f".prompt.{output_key}"
            dataframe[prompt_column_name] = [llm_inputs[idx] for idx in valid_indices]

        # 保存
        output_file = storage.write(dataframe)
        self.logger.info(f"💾 保存 {len(dataframe)} 行到 {output_file}")

        return self.output_key
