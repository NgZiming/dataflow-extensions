"""
WorkflowExploder - Workflow 数组展开算子

将包含多个 workflow 的单行数据展开为多行，每行包含一个 workflow，
并提取 tools 列表到独立字段。

使用场景：
- 输入数据中每个样本包含多个 workflow，需要为每个 workflow 生成独立轨迹
- 需要将 tools 从 workflow 中提取出来，方便后续算子使用

作者：Generated with enhancements
"""

from typing import Any

import pandas as pd

from dataflow import get_logger
from dataflow.core import OperatorABC
from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.utils.storage import DataFlowStorage


@OPERATOR_REGISTRY.register()
class WorkflowExploder(OperatorABC):
    """
    Workflow 数组展开算子。

    将包含多个 workflow 的单行数据展开为多行，每行包含一个 workflow。

    主要功能：
    1. 读取输入数据中的 workflow 数组字段
    2. 对每个 workflow 生成独立的一行数据
    3. 在 warc_record_id 后追加 workflow 索引（如 id_0, id_1），保证唯一性
    4. 提取每个 workflow 的 tools 列表到独立字段（output_tools_key）
    5. 在 workflow 字段中移除 tools，避免数据重复

    数据转换示例：
        输入：
        {
            "warc_record_id": "sample_001",
            "workflow": {
                "workflows": [
                    {"tools": [tool1, tool2], "description": "Workflow A"},
                    {"tools": [tool3], "description": "Workflow B"}
                ]
            },
            "text": "任务描述..."
        }

        输出（2 行）：
        {
            "warc_record_id": "sample_001_0",
            "current_task": {"description": "Workflow A"},  # tools 已移除
            "candidate_tools": [tool1, tool2],
            "text": "任务描述..."
        }
        {
            "warc_record_id": "sample_001_1",
            "current_task": {"description": "Workflow B"},
            "candidate_tools": [tool3],
            "text": "任务描述..."
        }
    """

    def __init__(self):
        """
        初始化 WorkflowExploder。

        注意：
        所有配置参数都在 run 方法中指定，不在初始化时传入。
        这样做的好处是方便框架进行依赖分析，因为参数位置固定。
        """
        self.logger = get_logger()
        self.logger.info("WorkflowExploder 初始化完成")

    @staticmethod
    def get_desc(lang: str = "zh") -> str:
        """
        获取算子描述，用于文档和帮助信息。

        Args:
            lang: 语言代码，"zh" 为中文，"en" 为英文

        Returns:
            算子描述字符串
        """
        if lang == "zh":
            return (
                "Workflow 数组展开算子\n\n"
                "功能说明：\n"
                "1. 读取输入数据中的 workflow 数组\n"
                "2. 对每个 workflow 生成独立的一行\n"
                "3. 在 warc_record_id 后追加 workflow 索引，保证唯一性\n"
                "4. 提取每个 workflow 的 tools 列表到独立字段\n"
                "5. workflow 字段中移除 tools，避免数据重复\n\n"
                "运行参数：\n"
                "- input_workflows_key: 输入 workflow 数组的字段名（默认 'workflow'）\n"
                "- output_workflow_key: 输出 workflow 的字段名（默认 'current_task'）\n"
                "- output_tools_key: 输出 tools 的字段名（默认 'candidate_tools'）\n\n"
                "数据示例：\n"
                "输入：{warc_record_id: 'id1', workflow: {workflows: [{tools: [...], description: '...'}]}}\n"
                "输出：N 行（N = workflows 数量），每行包含独立的 workflow 和 tools"
            )
        elif lang == "en":
            return (
                "Workflow array exploder operator\n\n"
                "Features:\n"
                "1. Reads workflow array from input data\n"
                "2. Generates one row per workflow\n"
                "3. Appends workflow index to warc_record_id for uniqueness\n"
                "4. Extracts tools list to a separate field\n"
                "5. Removes tools from workflow field to avoid duplication\n\n"
                "Run Parameters:\n"
                "- input_workflows_key: Input workflow array field (default: 'workflow')\n"
                "- output_workflow_key: Output workflow field (default: 'current_task')\n"
                "- output_tools_key: Output tools field (default: 'candidate_tools')\n\n"
                "Example:\n"
                "Input: {warc_record_id: 'id1', workflow: {workflows: [{tools: [...], description: '...'}]}}\n"
                "Output: N rows (N = number of workflows), each with separate workflow and tools"
            )
        else:
            return "Explodes workflow arrays into individual rows with extracted tools."

    def _get_nested_field(self, obj: Any, path: str) -> Any:
        """
        从嵌套对象中获取字段值，支持点号路径。

        Args:
            obj: 输入对象（dict 或 list）
            path: 字段路径，如 "workflow.workflows" 或 "data.items.0"

        Returns:
            字段值，如果路径不存在则返回 None

        示例：
            >>> obj = {"a": {"b": [1, 2, 3]}}
            >>> _get_nested_field(obj, "a.b.1")
            2
        """
        if not path:
            return obj

        keys = path.split(".")
        value = obj

        for key in keys:
            if value is None:
                return None
            if isinstance(value, dict) and key in value:
                value = value[key]
            elif isinstance(value, list) and key.isdigit():
                idx = int(key)
                if 0 <= idx < len(value):
                    value = value[idx]
                else:
                    return None
            else:
                return None

        return value

    def _remove_field_from_dict(self, obj: Any, field_to_remove: str) -> Any:
        """
        从字典中递归移除指定字段，返回新字典。

        使用递归处理嵌套的 dict 和 list，确保深层嵌套的字段也能被移除。

        Args:
            obj: 输入对象（dict、list 或其他类型）
            field_to_remove: 要移除的字段名

        Returns:
            移除指定字段后的新对象

        示例：
            >>> _remove_field_from_dict({"a": 1, "tools": [1,2], "b": {"tools": 3}}, "tools")
            {"a": 1, "b": {}}
        """
        if isinstance(obj, dict):
            new_dict = {}
            for key, value in obj.items():
                if key != field_to_remove:
                    new_dict[key] = self._remove_field_from_dict(value, field_to_remove)
            return new_dict
        elif isinstance(obj, list):
            return [self._remove_field_from_dict(item, field_to_remove) for item in obj]
        else:
            return obj

    def run(
        self,
        storage: DataFlowStorage,
        input_workflows_key: str = "workflow",
        output_workflow_key: str = "current_task",
        output_tools_key: str = "candidate_tools",
    ) -> list[str]:
        """
        运行算子，展开 workflow 数组并提取 tools。

        Args:
            storage: DataFlowStorage 实例，用于读写数据
            input_workflows_key: 输入 workflow 数组的字段名
                - 默认值："workflow"
                - 说明：该字段应包含一个 workflow 数组
            output_workflow_key: 输出 workflow 的字段名
                - 默认值："current_task"
                - 说明：workflow 中的 tools 字段会被移除
            output_tools_key: 输出 tools 的字段名
                - 默认值："candidate_tools"
                - 说明：从 workflow 中提取的 tools 列表

        Returns:
            输出字段名列表 [output_tools_key, output_workflow_key]，
            用于框架的依赖分析

        日志输出：
            - INFO: 读取输入数据、展开行数、输出行数
            - WARNING: 空数据、无效 workflow 数组、空 workflow 数组
        """
        # 记录输入参数，方便调试
        self.logger.info(
            f"WorkflowExploder 开始运行 | "
            f"input_workflows_key={input_workflows_key}, "
            f"output_workflow_key={output_workflow_key}, "
            f"output_tools_key={output_tools_key}"
        )

        # 读取输入数据（DataFlow 框架约定使用 "dataframe" 作为标准字段名）
        df: pd.DataFrame = storage.read("dataframe")
        input_count = len(df)
        self.logger.info(f"读取输入数据完成 | 行数：{input_count}")

        # 处理空数据情况
        if df.empty:
            self.logger.warning("输入 DataFrame 为空，无需展开")
            storage.write(df)
            return [output_tools_key, output_workflow_key]

        # 展开 workflow 数组
        exploded_rows: list[dict] = []
        skipped_rows: int = 0

        for idx, row in enumerate(df.to_dict("records")):
            # 获取 workflow 数组
            workflows = row.get(input_workflows_key)

            # 验证 workflow 数组有效性
            if workflows is None or not isinstance(workflows, list):
                self.logger.warning(
                    f"第 {idx} 行：未找到有效的 workflow 数组（字段：{input_workflows_key}），跳过"
                )
                skipped_rows += 1
                continue

            if len(workflows) == 0:
                self.logger.warning(f"第 {idx} 行：workflow 数组为空，跳过")
                skipped_rows += 1
                continue

            # 获取原始 ID，用于生成唯一 ID
            original_id = row.get("warc_record_id", f"unknown_{idx}")

            # 对每个 workflow 生成独立的一行
            for wf_index, workflow in enumerate(workflows):
                new_row: dict = {}

                # 生成唯一 ID：original_id + "_" + workflow 索引
                new_id = f"{original_id}_{wf_index}"
                new_row["warc_record_id"] = new_id

                # 提取 tools 列表
                tools = workflow.get("tools", []) if isinstance(workflow, dict) else []
                new_row[output_tools_key] = tools

                # 从 workflow 中移除 tools 字段，避免数据重复
                if isinstance(workflow, dict):
                    workflow_without_tools = self._remove_field_from_dict(workflow, "tools")
                else:
                    workflow_without_tools = workflow
                new_row[output_workflow_key] = workflow_without_tools

                # 保留其他字段（text, multistep_analysis 等）
                for key, value in row.items():
                    if key not in new_row:
                        new_row[key] = value

                exploded_rows.append(new_row)

        # 创建输出 DataFrame
        output_count = len(exploded_rows)
        if exploded_rows:
            exploded_df = pd.DataFrame(exploded_rows)
            expansion_ratio = output_count / input_count if input_count > 0 else 0
            self.logger.info(
                f"Workflow 展开完成 | "
                f"输入：{input_count} 行 → 输出：{output_count} 行 | "
                f"扩展倍数：{expansion_ratio:.1f}x | "
                f"跳过：{skipped_rows} 行"
            )
        else:
            exploded_df = pd.DataFrame()
            self.logger.warning(
                f"没有生成任何输出行 | "
                f"输入：{input_count} 行，跳过：{skipped_rows} 行"
            )

        # 写回数据（DataFlow 框架约定使用 "dataframe" 作为标准字段名）
        storage.write(exploded_df)
        self.logger.info(f"输出数据写入完成")

        # 返回输出字段名列表，用于框架依赖分析
        return [output_tools_key, output_workflow_key]
