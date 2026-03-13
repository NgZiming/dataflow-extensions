"""FlowUs JSON 模板 Prompt 生成器 Operator.

从 FlowUs JSON 模板目录中随机采样模板，使用 LLM 根据模板结构和行数据生成新的 prompt。

Workflow:
1. 初始化时加载 flowus_json_dir 目录下的所有 JSON 文件（可选）
2. 初始化时加载 aspect_ratios_file 配置（可选）
3. 对每一行数据：
   - 从缓存的模板中随机选择一个 JSON 作为模板
   - 从行的 input_topic_key 字段获取主题
   - 准备 LLM prompt
4. 批量调用 LLM 生成所有 prompt
5. 将生成的 prompt 写入 storage

Usage:
```python
from dataflow_extensions.operators.infographic.flowus_prompt_generator import (
    FlowUsPromptGenerator
)

# 创建算子实例（可选设置 seed、模板目录和宽高比配置）
generator = FlowUsPromptGenerator(
    llm_serving=llm,
    seed=42,
    flowus_json_dir="./data/flowus_json",
    aspect_ratios_file="metadata/aspect_ratios.json"
)

# 在 pipeline 中执行
generator.run(
    storage,
    input_topic_key="topic",
    output_key="generated_prompt",
    language="zh",
)
```
"""

from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow import get_logger
from dataflow.utils.storage import DataFlowStorage
from dataflow.core import OperatorABC, LLMServingABC

import re
import pandas as pd
import json
import random
from pathlib import Path
from typing import Any, Dict, List, Tuple


@OPERATOR_REGISTRY.register()
class FlowUsPromptGenerator(OperatorABC):
    """
    FlowUs JSON 模板 Prompt 生成器

    从 FlowUs JSON 模板目录中随机采样模板，使用 LLM 根据模板结构和行数据生成新的 prompt。

    支持：
    - 从目录随机选择 JSON 模板
    - 从行的 input_topic_key 字段获取主题
    - 保持模板 JSON 结构
    - 支持中英文生成
    - 批量处理模式（一次性发送所有请求）
    - 模板和宽高比配置在初始化时加载，避免重复 IO
    """

    # 默认路径配置
    DEFAULT_ASPECT_RATIOS_FILE = "metadata/aspect_ratios.json"

    # 系统 Prompt 模板
    SYSTEM_PROMPT_ZH_TEMPLATE = (
        "按照下面 json 的结构，保持视觉美学和布局架构不变，以{topic}为核心主题，"
        "并围绕核心主题生成其它要填充的内容，生成也是一样的 json 格式。\n"
        "以下是参考 json 的详细内容：\n{json_content}\n"
        "请以json格式回复，不能输出额外的内容。"
    )

    SYSTEM_PROMPT_EN_TEMPLATE = (
        "Follow the JSON structure below, keep the visual aesthetics and layout architecture unchanged, "
        "use {topic} as the core theme, and generate other fill-in content around this core topic using English. "
        "The output must remain in the same JSON format.\n"
        "Here is the detailed content of the reference JSON:\n{json_content}\n"
        "Reponse in json format without any extra content."
    )

    def __init__(
        self,
        llm_serving: LLMServingABC,
        flowus_json_dir: str,
        aspect_ratios_file: str,
        seed: int = 42,
    ):
        """
        初始化生成器

        Args:
            llm_serving: LLM 服务对象
            seed: 随机种子（可选，设置后每次 run 结果可复现）
            flowus_json_dir: FlowUs JSON 模板目录路径（可选，初始化时加载模板）
            aspect_ratios_file: 宽高比配置文件路径（可选，初始化时加载配置）
        """
        self.llm_serving = llm_serving
        self.logger = get_logger()
        self.rng = random.Random(seed)

        # 缓存模板
        self._templates: List[Dict[str, Any]] = []
        self._templates = self._load_templates(flowus_json_dir)

        # 缓存宽高比配置
        self._ratio_values: List[str] = []
        self._ratio_weights: List[float] = []
        self._ratio_values, self._ratio_weights = self._load_aspect_ratios(
            aspect_ratios_file
        )

    @staticmethod
    def _clean_json_output(text: str) -> str:
        """Clean LLM output, remove Markdown code block markers"""
        if not text or not isinstance(text, str):
            return ""
        cleaned = re.sub(r"^```\s*json\s*\n?", "", text, flags=re.IGNORECASE)
        cleaned = re.sub(r"\n?```$", "", cleaned, flags=re.IGNORECASE)
        cleaned = cleaned.strip()
        return cleaned

    @staticmethod
    def get_desc(lang: str = "zh") -> str:
        """获取算子描述"""
        if lang == "zh":
            return (
                "从 FlowUs JSON 模板目录生成 prompt，随机选择模板并使用行的 topic 字段。\n"
                "采用批量处理模式，一次性发送所有请求以提高效率。\n"
                "模板和宽高比配置在初始化时加载，避免重复 IO。\n"
                "输入参数：\n"
                "- llm_serving: LLM 服务对象\n"
                "- seed: 随机种子（可选，设置后结果可复现）\n"
                "- flowus_json_dir: FlowUs JSON 模板目录路径（可选，初始化时加载）\n"
                "- aspect_ratios_file: 宽高比配置文件路径（可选，初始化时加载）\n"
                "- input_topic_key: 主题字段名\n"
                "- output_key: 输出字段名\n"
                "- language: 生成语言（zh/en）\n"
            )
        else:
            return "Generate prompts from FlowUs JSON templates with batch processing."

    def _load_templates(self, flowus_json_dir: str) -> List[Dict[str, Any]]:
        """
        加载目录下所有 JSON 模板

        Args:
            flowus_json_dir: FlowUs JSON 目录路径

        Returns:
            模板列表
        """
        dir_path = Path(flowus_json_dir)
        if not dir_path.exists():
            raise FileNotFoundError(
                f"FlowUs JSON directory not found: {flowus_json_dir}"
            )
        if not dir_path.is_dir():
            raise ValueError(f"Not a directory: {flowus_json_dir}")

        # 递归查找所有 JSON 文件
        json_files = sorted(dir_path.rglob("*.json"))

        if not json_files:
            raise FileNotFoundError(f"No JSON files found in: {flowus_json_dir}")

        self.logger.info(
            f"Found {len(json_files)} JSON template files in {flowus_json_dir}"
        )

        # 加载所有模板
        templates = []
        for json_file in json_files:
            try:
                with json_file.open("r", encoding="utf-8") as f:
                    template = json.load(f)
                templates.append(
                    {
                        "path": json_file,
                        "content": template,
                    }
                )
            except Exception as e:
                self.logger.warning(f"Failed to load {json_file}: {e}")

        self.logger.info(f"Loaded {len(templates)} valid templates")
        return templates

    def _load_aspect_ratios(
        self, aspect_ratios_file: str
    ) -> Tuple[List[str], List[float]]:
        """
        加载宽高比配置

        Args:
            aspect_ratios_file: 宽高比配置文件路径

        Returns:
            (ratios, weights) 元组

        Raises:
            FileNotFoundError: 文件不存在时抛出异常
            ValueError: 文件格式无效时抛出异常
        """
        file_path = Path(aspect_ratios_file)
        if not file_path.exists():
            raise FileNotFoundError(
                f"Aspect ratios file not found: {aspect_ratios_file}"
            )

        with file_path.open("r", encoding="utf-8") as f:
            payload = json.load(f)

        ratios = payload.get("ratios", [])
        if not isinstance(ratios, list) or not ratios:
            raise ValueError(
                f"'ratios' must be a non-empty list in {aspect_ratios_file}"
            )

        ratio_values: List[str] = []
        ratio_weights: List[float] = []

        for item in ratios:
            if not isinstance(item, dict):
                continue
            ratio = item.get("ratio")
            weight = item.get("weight")
            if not isinstance(ratio, str) or not ratio.strip():
                continue
            if not isinstance(weight, (int, float)) or float(weight) <= 0:
                continue
            ratio_values.append(ratio.strip())
            ratio_weights.append(float(weight))

        if not ratio_values:
            raise ValueError(f"No valid ratio entries in {aspect_ratios_file}")

        self.logger.info(
            f"Loaded {len(ratio_values)} aspect ratios from {aspect_ratios_file}"
        )
        return ratio_values, ratio_weights

    def _build_system_prompt(
        self,
        language: str,
        topic: str,
        template_payload: Any,
    ) -> str:
        """
        构建系统 Prompt

        Args:
            language: 语言（zh/en）
            topic: 主题
            template_payload: 模板 JSON 内容

        Returns:
            系统 Prompt 字符串
        """
        json_content = json.dumps(template_payload, ensure_ascii=False, indent=2)

        if language == "en":
            return self.SYSTEM_PROMPT_EN_TEMPLATE.format(
                topic=topic,
                json_content=json_content,
            )
        return self.SYSTEM_PROMPT_ZH_TEMPLATE.format(
            topic=topic,
            json_content=json_content,
        )

    def run(
        self,
        storage: DataFlowStorage,
        input_topic_key: str = "topic",
        output_key: str = "generated_prompt",
        language: str = "zh",
    ) -> str:
        """
        执行生成（批量处理模式）

        所有 prompts 先准备完成，然后一次性发送 LLM 批量请求。

        Args:
            storage: DataFlowStorage 实例
            flowus_json_dir: FlowUs JSON 模板目录路径（可选，覆盖初始化时的设置）
            input_topic_key: 主题字段名（从 dataframe 行中读取）
            output_key: 输出字段名
            language: 生成语言（zh/en）
            count: 生成数量（None 表示处理所有行）
            seed: 随机种子（可选，覆盖初始化时的 seed）
            aspect_ratios_file: 宽高比配置文件路径（可选，覆盖初始化时的设置）

        Returns:
            输出字段名
        """
        self.logger.info(f"Running {self.__class__.__name__}...")

        # 参数验证
        if language not in {"zh", "en"}:
            raise ValueError(f"--language must be one of: zh, en, got {language}")

        # 读取数据
        dataframe: pd.DataFrame = storage.read("dataframe")
        self.logger.info(f"Loaded dataframe with {len(dataframe)} rows")

        # 验证 input_topic_key 是否存在
        if input_topic_key not in dataframe.columns:
            raise ValueError(
                f"Column '{input_topic_key}' not found in dataframe. Available columns: {list(dataframe.columns)}"
            )

        if dataframe.empty:
            self.logger.warning("Empty dataframe, nothing to process")
            storage.write(dataframe)
            return output_key

        # Step 1: 准备所有 prompts
        self.logger.info("Preparing prompts for batch processing...")
        system_prompts: List[str] = []
        template_infos: List[Tuple[str, Any]] = []  # (template_path, template_content)
        topics: List[str] = []
        aspect_ratios_used: List[str] = []

        request_dicts: List[Dict] = []
        for row in dataframe.to_dict(orient="records"):
            topic = row.get(input_topic_key, None)
            if isinstance(topic, dict):
                topic = topic.get("topic", None)

            if not topic:
                continue

            request_dicts.append(row)
            # 随机选择一个模板
            template_info = self.rng.choice(self._templates)
            template = template_info["content"]
            template_path = str(template_info["path"])

            # 随机选择一个宽高比
            aspect_ratio = self.rng.choices(
                self._ratio_values,
                weights=self._ratio_weights,
                k=1,
            )[0]

            # 构建系统 prompt
            system_prompt = self._build_system_prompt(language, topic, template)
            system_prompts.append(system_prompt)
            template_infos.append((template_path, template))
            topics.append(topic)
            aspect_ratios_used.append(aspect_ratio)

        self.logger.info(f"Prepared {len(system_prompts)} prompts for batch processing")

        # Step 2: 批量发送 LLM 请求
        self.logger.info("Sending batch request to LLM...")
        generated_outputs = self.llm_serving.generate_from_input(
            user_inputs=system_prompts,
            system_prompt=(
                "你是一位专业信息图视觉设计专家。"
                if language == "zh"
                else "You are an expert in professional infographic visual design."
            ),
        )
        self.logger.info(
            f"Batch LLM response received: {len(generated_outputs)} outputs"
        )

        # Step 3: 解析结果
        results = []
        for d, output, template_info, aspect_ratio in zip(
            request_dicts,
            generated_outputs,
            template_infos,
            aspect_ratios_used,
        ):
            try:
                d[output_key] = {
                    "aspect_ratio": aspect_ratio,
                    "template_path": template_info[0],
                    "generated_prompt": json.loads(
                        FlowUsPromptGenerator._clean_json_output(output)
                    ),
                }
                results.append(d)
            except:
                self.logger.exception(f"process prompt failed, {output}")

        output_df = pd.DataFrame(results)
        output_file = storage.write(output_df)

        self.logger.info(f"Saved {len(output_df)} rows to {output_file}")

        return output_key
