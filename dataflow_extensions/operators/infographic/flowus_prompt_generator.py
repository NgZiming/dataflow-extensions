"""FlowUs JSON 模板 Prompt 生成器 Operator.

从 FlowUs JSON 模板目录中随机采样模板，使用 LLM 根据模板结构和行数据生成新的 prompt。

Workflow:
1. 扫描 flowus_json_dir 目录下的所有 JSON 文件
2. 对每一行数据：
   - 从目录中随机选择一个 JSON 作为模板
   - 从行的 input_topic_key 字段获取主题
   - 使用 LLM 根据模板和主题生成新 prompt
3. 将生成的 prompt 写入 storage

Usage:
```python
from dataflow_extensions.operators.infographic.flowus_prompt_generator import (
    FlowUsPromptGenerator
)

# 创建算子实例（可选设置 seed 以复现结果）
generator = FlowUsPromptGenerator(llm_serving=llm, seed=42)

# 在 pipeline 中执行
generator.run(
    storage,
    flowus_json_dir="./data/flowus_json",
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

import pandas as pd
import json
import random
from pathlib import Path
from typing import Any, Dict, List, Optional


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
    - 批量处理模式
    """
    
    # 默认路径配置
    DEFAULT_ASPECT_RATIOS_FILE = "metadata/aspect_ratios.json"
    
    # 系统 Prompt 模板
    SYSTEM_PROMPT_ZH_TEMPLATE = (
        "按照下面 json 的结构，保持视觉美学和布局架构不变，以{topic}为核心主题，"
        "并围绕核心主题生成其它要填充的内容，生成也是一样的 json 格式。\n"
        "以下是参考 json 的详细内容：\n{json_content}"
    )
    
    SYSTEM_PROMPT_EN_TEMPLATE = (
        "Follow the JSON structure below, keep the visual aesthetics and layout architecture unchanged, "
        "use {topic} as the core theme, and generate other fill-in content around this core topic using English. "
        "The output must remain in the same JSON format.\n"
        "Here is the detailed content of the reference JSON:\n{json_content}"
    )
    
    def __init__(self, llm_serving: LLMServingABC, seed: Optional[int] = None):
        """
        初始化生成器
        
        Args:
            llm_serving: LLM 服务对象
            seed: 随机种子（可选，设置后每次 run 结果可复现）
        """
        self.llm_serving = llm_serving
        self.logger = get_logger()
        self.seed = seed
        self.rng = random.Random(seed) if seed is not None else random.Random()
    
    @staticmethod
    def get_desc(lang: str = "zh") -> str:
        """获取算子描述"""
        if lang == "zh":
            return (
                "从 FlowUs JSON 模板目录生成 prompt，随机选择模板并使用行的 topic 字段。\n"
                "输入参数：\n"
                "- llm_serving: LLM 服务对象\n"
                "- seed: 随机种子（可选，设置后结果可复现）\n"
                "- flowus_json_dir: FlowUs JSON 模板目录路径\n"
                "- input_topic_key: 主题字段名\n"
                "- output_key: 输出字段名\n"
                "- language: 生成语言（zh/en）\n"
            )
        else:
            return "Generate prompts from FlowUs JSON templates with random template and row topic."
    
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
            raise FileNotFoundError(f"FlowUs JSON directory not found: {flowus_json_dir}")
        if not dir_path.is_dir():
            raise ValueError(f"Not a directory: {flowus_json_dir}")
        
        # 递归查找所有 JSON 文件
        json_files = sorted(dir_path.rglob("*.json"))
        
        if not json_files:
            raise FileNotFoundError(f"No JSON files found in: {flowus_json_dir}")
        
        self.logger.info(f"Found {len(json_files)} JSON template files in {flowus_json_dir}")
        
        # 加载所有模板
        templates = []
        for json_file in json_files:
            try:
                with json_file.open("r", encoding="utf-8") as f:
                    template = json.load(f)
                templates.append({
                    "path": json_file,
                    "content": template,
                })
            except Exception as e:
                self.logger.warning(f"Failed to load {json_file}: {e}")
        
        self.logger.info(f"Loaded {len(templates)} valid templates")
        return templates
    
    def _extract_prompt_field(self, payload: Any) -> str:
        """
        从嵌套 JSON 中提取 prompt 字段
        
        Args:
            payload: JSON 对象
            
        Returns:
            prompt 字符串，如果不存在则返回空字符串
        """
        if isinstance(payload, dict):
            if isinstance(payload.get("prompt"), str) and payload["prompt"].strip():
                return payload["prompt"].strip()
            for value in payload.values():
                found = self._extract_prompt_field(value)
                if found:
                    return found
        elif isinstance(payload, list):
            for item in payload:
                found = self._extract_prompt_field(item)
                if found:
                    return found
        return ""
    
    def _build_system_prompt(self, language: str, topic: str, template_payload: Any) -> str:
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
                json_content=json_content
            )
        return self.SYSTEM_PROMPT_ZH_TEMPLATE.format(
            topic=topic,
            json_content=json_content
        )
    
    def _generate_prompt(
        self,
        template_payload: Any,
        topic: str,
        language: str,
        original_prompt: str = ""
    ) -> str:
        """
        使用 LLM 生成单个 prompt
        
        Args:
            template_payload: 模板 JSON 内容
            topic: 主题
            language: 语言
            original_prompt: 原始 prompt（可选）
            
        Returns:
            生成的 prompt
        """
        system_prompt = self._build_system_prompt(language, topic, template_payload)
        
        user_text = original_prompt.strip() if original_prompt else "请输出生成的 JSON 内容。"
        
        result = self.llm_serving.generate_from_input(
            user_inputs=[user_text],
            system_prompt=system_prompt,
            json_schema=None,
        )
        
        if result and len(result) > 0:
            return result[0].content.strip()
        return ""
    
    def run(
        self,
        storage: DataFlowStorage,
        flowus_json_dir: str,
        input_topic_key: str = "topic",
        output_key: str = "generated_prompt",
        language: str = "zh",
        count: Optional[int] = None,
        seed: Optional[int] = None,
        **kwargs
    ) -> str:
        """
        执行生成
        
        Args:
            storage: DataFlowStorage 实例
            flowus_json_dir: FlowUs JSON 模板目录路径
            input_topic_key: 主题字段名（从 dataframe 行中读取）
            output_key: 输出字段名
            language: 生成语言（zh/en）
            count: 生成数量（None 表示处理所有行）
            seed: 随机种子（可选，覆盖初始化时的 seed）
            
        Returns:
            输出字段名
        """
        self.logger.info(f"Running {self.__class__.__name__}...")
        
        # 参数验证
        if language not in {"zh", "en"}:
            raise ValueError(f"--language must be one of: zh, en, got {language}")
        
        # 使用 run 时传入的 seed 或初始化时的 seed
        current_seed = seed if seed is not None else self.seed
        rng = random.Random(current_seed) if current_seed is not None else random.Random()
        
        # 加载模板
        templates = self._load_templates(flowus_json_dir)
        
        # 读取数据
        dataframe: pd.DataFrame = storage.read("dataframe")
        self.logger.info(f"Loaded dataframe with {len(dataframe)} rows")
        
        # 验证 input_topic_key 是否存在
        if input_topic_key not in dataframe.columns:
            raise ValueError(f"Column '{input_topic_key}' not found in dataframe. Available columns: {list(dataframe.columns)}")
        
        # 限制处理行数
        if count is not None and count > 0:
            dataframe = dataframe.head(count)
            self.logger.info(f"Processing {count} rows (limited by count parameter)")
        
        if dataframe.empty:
            self.logger.warning("Empty dataframe, nothing to process")
            storage.write(dataframe)
            return output_key
        
        # 为每行生成 prompt
        results = []
        success_count = 0
        failed_count = 0
        
        for idx, row in dataframe.iterrows():
            try:
                # 从行中获取主题
                topic = row.get(input_topic_key, "")
                if isinstance(topic, dict):
                    topic = topic.get("title", str(topic))
                topic = str(topic).strip()
                
                if not topic:
                    self.logger.warning(f"Row {idx}: Empty topic in column '{input_topic_key}'")
                
                # 随机选择一个模板
                template_info = rng.choice(templates)
                template = template_info["content"]
                template_path = template_info["path"]
                
                # 提取原始 prompt（如果有）
                original_prompt = self._extract_prompt_field(template)
                
                # 生成 prompt
                generated = self._generate_prompt(template, topic, language, original_prompt)
                
                if generated:
                    success_count += 1
                else:
                    failed_count += 1
                    self.logger.warning(f"Row {idx}: Empty generation result")
                
                results.append({
                    "index": idx,
                    "topic": topic,
                    "template_path": str(template_path),
                    "generated_prompt": generated,
                    "original_prompt": original_prompt,
                })
                
            except Exception as e:
                failed_count += 1
                self.logger.error(f"Row {idx}: Generation failed: {e}")
                results.append({
                    "index": idx,
                    "topic": "",
                    "template_path": "",
                    "generated_prompt": "",
                    "original_prompt": "",
                    "error": str(e),
                })
        
        # 更新 dataframe
        dataframe[output_key] = [r["generated_prompt"] for r in results]
        dataframe["template_used"] = [r["template_path"] for r in results]
        
        # 保存
        output_file = storage.write(dataframe)
        
        self.logger.info(
            f"Saved {len(dataframe)} rows to {output_file} "
            f"(templates={len(templates)}, seed={current_seed}, success={success_count}, failed={failed_count})"
        )
        
        return output_key
