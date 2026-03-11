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
    Base class for Infographic Part Generators

    Generates a single section of the infographic prompt.
    Subclasses should define the specific prompt template and output key.

    DO NOT register this class - it's abstract.
    """

    PROMPT_TEMPLATE = ""
    OUTPUT_KEY = "part_output"
    PART_NAME = "base"

    # Default aspect ratio weights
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
                "- input_topic_key: 输入主题字段名\n"
                "- input_content_key: 输入内容字段名\n"
                "- input_previous_outputs_key: 输入前序输出字段列表（包含 style_selector 输出）\n"
                "- output_key: 输出字段名\n"
                "输出参数：\n"
                "- DataFrame 包含生成的部分 JSON\n"
            )
        else:
            return f"Generates the {OPERATOR_REGISTRY.register.__name__} section of infographic prompt."

    def _clean_json_output(self, text: str) -> str:
        """Clean LLM output, remove Markdown code block markers"""
        if not text or not isinstance(text, str):
            return ""
        cleaned = re.sub(r"^```\s*json\s*\n?", "", text, flags=re.IGNORECASE)
        cleaned = re.sub(r"\n?```$", "", cleaned, flags=re.IGNORECASE)
        cleaned = cleaned.strip()
        return cleaned

    def _get_random_aspect_ratio(self) -> str:
        """Get a random aspect ratio based on weights"""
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
        """Format the prompt with input values"""
        prompt = (
            self.PROMPT_TEMPLATE.replace("{topic}", topic)
            .replace("{aspect_ratio}", aspect_ratio)
            .replace("{language}", language)
            .replace("{content_description}", content_description)
            .replace("{previous_output}", previous_output)
        )

        # Inject style_selector output if available
        if style_selector_output:
            prompt = prompt.replace(
                "{Visual_Aesthetics}",
                style_selector_output.get("Visual_Aesthetics", ""),
            )
            prompt = prompt.replace(
                "{Medium_and_Material}",
                style_selector_output.get("Medium_and_Material", ""),
            )
            prompt = prompt.replace(
                "{Atmosphere_Setting}",
                style_selector_output.get("Atmosphere_Setting", ""),
            )
            prompt = prompt.replace(
                "{Image_Quality}",
                style_selector_output.get("Image_Quality", ""),
            )

        return prompt

    def run(
        self,
        storage: DataFlowStorage,
        input_topic_key: str,
        input_content_key: str,
        input_previous_outputs_key: list[str],
        output_key: str,
    ):
        """
        Generate a single part of the infographic prompt

        Args:
            storage: DataFlowStorage instance
            input_topic_key: Input topic field name
            input_content_key: Input content description field name
            input_previous_outputs_key: Input previous part output field names (including style_selector)
            output_key: Output field name

        Returns:
            output_key: The output field name
        """
        self.output_key = output_key or self.OUTPUT_KEY
        class_name = self.__class__.__name__
        self.logger.info(f"Running {class_name}...")

        # Read data
        dataframe: pd.DataFrame = storage.read("dataframe")
        self.logger.info(f"Loaded dataframe with {len(dataframe)} rows")

        # Prepare inputs
        llm_inputs = []
        input_indices = []

        for index, row in dataframe.iterrows():
            topic = row.get(input_topic_key, {})
            if isinstance(topic, dict):
                topic = topic.get("title", "")

            content_description = row.get(input_content_key, "")

            # Get random aspect ratio based on weights
            aspect_ratio = self._get_random_aspect_ratio()

            # Use instance variable for language
            language = self.language

            # Get previous output if provided
            previous_output = ""
            style_selector_output = None

            if input_previous_outputs_key:
                prev_data = {}
                for k in input_previous_outputs_key:
                    prev_data.update(row.get(k, {}))

                # Extract style_selector output if it exists
                if "selected_style" in prev_data:
                    style_data = prev_data["selected_style"]
                    if isinstance(style_data, dict):
                        style_selector_output = {
                            "Visual_Aesthetics": style_data.get(
                                "Visual_Aesthetics", ""
                            ),
                            "Medium_and_Material": style_data.get(
                                "Medium_and_Material", ""
                            ),
                            "Atmosphere_Setting": style_data.get(
                                "Atmosphere_Setting", ""
                            ),
                            "Image_Quality": style_data.get("Image_Quality", ""),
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

        # Generate
        try:
            self.logger.info(f"Generating {self.PART_NAME} part...")
            generated_outputs = self.llm_serving.generate_from_input(
                user_inputs=llm_inputs,
                system_prompt="Output pure JSON only.",
                json_schema=None,
            )
            self.logger.info(f"{self.PART_NAME} part generation completed.")
        except Exception as e:
            self.logger.error(f"Error during {self.PART_NAME} generation: {e}")
            return self.output_key

        # Parse and validate
        valid_outputs = {}
        for i, output in enumerate(generated_outputs):
            original_idx = input_indices[i]

            cleaned = self._clean_json_output(output)

            try:
                parsed = json.loads(cleaned)
                valid_outputs[original_idx] = parsed
            except json.JSONDecodeError as e:
                self.logger.warning(f"Row {original_idx}: JSON decode failed: {e}")

        # Update dataframe
        if len(valid_outputs) == 0:
            self.logger.error(f"No valid {self.PART_NAME} outputs generated")
            dataframe = dataframe.head(0)
        else:
            valid_indices = sorted(valid_outputs.keys())
            dataframe = dataframe.iloc[valid_indices].copy()
            dataframe[self.output_key] = [valid_outputs[idx] for idx in valid_indices]
            prompt_column_name = f".prompt.{output_key}"
            dataframe[prompt_column_name] = [llm_inputs[idx] for idx in valid_indices]

        # Save
        output_file = storage.write(dataframe)
        self.logger.info(f"Saved {len(dataframe)} rows to {output_file}")

        return self.output_key
