import json
import re
from typing import Any

import pandas as pd

from dataflow import get_logger
from dataflow.core import OperatorABC
from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.utils.storage import DataFlowStorage


@OPERATOR_REGISTRY.register()
class TrajectoryRuleValidator(OperatorABC):
    """
    基于规则的轨迹验证器。

    验证内容：
    1. 所有工具按照 OpenAI 格式正确定义
    2. 每个工具调用都对应于指定工具集中的有效函数，参数名称和类型与定义相匹配
    3. 验证对话格式（turn order、标签闭合等）
    """

    # OpenAI schema 必需字段
    TOOL_REQUIRED_FIELDS = ["name", "description", "inputSchema"]
    SCHEMA_REQUIRED_FIELDS = ["type", "properties", "required"]

    # 有效的参数类型
    VALID_PARAM_TYPES = {"string", "number", "integer", "boolean", "array", "object"}

    # Python 类型映射
    TYPE_MAP = {
        "string": str,
        "number": (int, float),
        "integer": int,
        "boolean": bool,
        "array": list,
        "object": dict,
    }

    def __init__(
        self,
        tool_definition_rules: dict | None = None,
        tool_call_rules: dict | None = None,
        format_rules: dict | None = None,
        output_config: dict | None = None,
    ):
        self.logger = get_logger()
        self.logger.info("Initializing TrajectoryRuleValidator")

        # 工具定义规则
        self.tool_required_fields = (tool_definition_rules or {}).get(
            "required_fields", self.TOOL_REQUIRED_FIELDS
        )
        self.schema_required_fields = (tool_definition_rules or {}).get(
            "schema_required_fields", self.SCHEMA_REQUIRED_FIELDS
        )
        self.name_pattern = re.compile(
            (tool_definition_rules or {}).get("name_pattern", "^[a-z][a-z0-9_]*$")
        )
        self.unique_names = (tool_definition_rules or {}).get("unique_names", True)
        self.valid_param_types = set(
            (tool_definition_rules or {}).get(
                "valid_param_types", list(self.VALID_PARAM_TYPES)
            )
        )

        # 工具调用规则
        self.validate_tool_names = (tool_call_rules or {}).get(
            "validate_tool_names", True
        )
        self.validate_required_params = (tool_call_rules or {}).get(
            "validate_required_params", True
        )
        self.validate_param_types = (tool_call_rules or {}).get(
            "validate_param_types", True
        )
        self.reject_unknown_params = (tool_call_rules or {}).get(
            "reject_unknown_params", True
        )

        # 格式规则
        self.first_message_must_be_system = (format_rules or {}).get(
            "first_message_must_be_system", True
        )
        self.validate_turn_order = (format_rules or {}).get("validate_turn_order", True)
        self.valid_transitions = set(
            tuple(t)
            for t in (format_rules or {}).get(
                "valid_transitions",
                [
                    ["system", "user"],
                    ["user", "assistant"],
                    ["assistant", "tool"],
                    ["tool", "assistant"],
                ],
            )
        )
        self.invalid_transitions = set(
            tuple(t)
            for t in (format_rules or {}).get(
                "invalid_transitions",
                [
                    ["tool", "user"],
                    ["assistant", "assistant"],
                    ["user", "user"],
                    ["system", "system"],
                    ["system", "tool"],
                    ["system", "assistant"],
                ],
            )
        )

        # 输出配置
        self.include_error_details = (output_config or {}).get(
            "include_error_details", True
        )
        self.include_suggestions = (output_config or {}).get(
            "include_suggestions", False
        )
        self.drop_failed_entries = (output_config or {}).get(
            "drop_failed_entries", True
        )

    @staticmethod
    def get_desc(lang: str = "zh"):
        if lang == "zh":
            return (
                "基于规则验证多轮工具调用轨迹的格式和正确性。\n"
                "验证内容：\n"
                "1. 工具定义是否符合 OpenAI schema 格式\n"
                "2. 工具调用是否使用有效的工具名和正确的参数\n"
                "3. 对话格式是否正确（turn order、消息顺序等）\n\n"
                "初始化参数：\n"
                "- tool_definition_rules: 工具定义验证规则\n"
                "- tool_call_rules: 工具调用验证规则\n"
                "- format_rules: 对话格式验证规则\n"
                "- output_config: 输出配置\n\n"
                "run 方法参数：\n"
                "- input_candidate_tools_key: 工具定义字段名\n"
                "- input_trajectory_key: 轨迹字段名\n"
                "- output_key: 输出字段名\n\n"
                "使用场景：\n"
                "在 Stage 4 (Trajectory Refinement) 之后验证生成的轨迹。"
            )
        elif lang == "en":
            return (
                "Validate multi-turn tool-use trajectories using rule-based checks.\n"
                "Validates: tool definitions (OpenAI schema), tool calls (valid names/params), dialogue format.\n\n"
                "Init parameters:\n"
                "- tool_definition_rules: Tool definition validation rules\n"
                "- tool_call_rules: Tool call validation rules\n"
                "- format_rules: Dialogue format validation rules\n"
                "- output_config: Output configuration\n\n"
                "run method parameters:\n"
                "- input_candidate_tools_key: Tool definitions field name\n"
                "- input_trajectory_key: Trajectory field name\n"
                "- output_key: Output field name\n\n"
                "Use case:\n"
                "Validate trajectories after Stage 4 (Trajectory Refinement)."
            )
        else:
            return "TrajectoryRuleValidator"

    def _validate_tool_definitions(self, tools: list[dict], errors: list[dict]) -> bool:
        """验证工具定义是否符合 OpenAI schema 格式。"""
        all_valid = True
        tool_names = set()

        for idx, tool in enumerate(tools):
            tool_name = tool.get("name", f"unknown_{idx}")

            # 检查必需字段
            for field in self.tool_required_fields:
                if field not in tool:
                    errors.append(
                        {
                            "type": "tool_definition_error",
                            "location": f"tool_{idx}",
                            "message": f"Tool '{tool_name}' missing required field: {field}",
                        }
                    )
                    all_valid = False

            # 检查工具名格式
            if "name" in tool and not self.name_pattern.match(tool["name"]):
                errors.append(
                    {
                        "type": "tool_definition_error",
                        "location": f"tool_{idx}",
                        "message": f"Tool name '{tool['name']}' does not match valid pattern",
                    }
                )
                all_valid = False

            # 检查工具名唯一性
            if self.unique_names and "name" in tool:
                if tool["name"] in tool_names:
                    errors.append(
                        {
                            "type": "tool_definition_error",
                            "location": f"tool_{idx}",
                            "message": f"Duplicate tool name: {tool['name']}",
                        }
                    )
                    all_valid = False
                tool_names.add(tool["name"])

            # 检查 inputSchema
            if "inputSchema" in tool:
                schema = tool["inputSchema"]

                # 检查 schema 必需字段
                for field in self.schema_required_fields:
                    if field not in schema:
                        errors.append(
                            {
                                "type": "tool_definition_error",
                                "location": f"tool_{idx}_schema",
                                "message": f"Schema for '{tool_name}' missing required field: {field}",
                            }
                        )
                        all_valid = False

                # 检查参数类型
                if "properties" in schema:
                    for param_name, param_def in schema["properties"].items():
                        if "type" in param_def:
                            param_type = param_def["type"]
                            # 处理 type 可能是数组的情况（如 ["string", "null"] 表示可选字段）
                            if isinstance(param_type, list):
                                # 数组形式：检查所有类型是否都有效
                                for t in param_type:
                                    if t not in self.valid_param_types:
                                        errors.append(
                                            {
                                                "type": "tool_definition_error",
                                                "location": f"tool_{idx}_param_{param_name}",
                                                "message": f"Invalid parameter type '{t}' for '{param_name}'",
                                            }
                                        )
                                        all_valid = False
                            elif param_type not in self.valid_param_types:
                                errors.append(
                                    {
                                        "type": "tool_definition_error",
                                        "location": f"tool_{idx}_param_{param_name}",
                                        "message": f"Invalid parameter type '{param_type}' for '{param_name}'",
                                    }
                                )
                                all_valid = False

        return all_valid

    def _validate_tool_calls(
        self,
        trajectory: list[dict],
        tool_set: set[str],
        tool_schemas: dict[str, dict],
        errors: list[dict],
    ) -> bool:
        """验证工具调用是否有效。"""
        all_valid = True

        for msg_idx, msg in enumerate(trajectory):
            if msg.get("role") != "assistant":
                continue

            tool_calls = msg.get("tool_calls", [])
            if not tool_calls:
                continue

            for call_idx, call in enumerate(tool_calls):
                # 检查工具名是否存在
                if self.validate_tool_names:
                    tool_name = call.get("name", "")
                    if tool_name not in tool_set:
                        errors.append(
                            {
                                "type": "tool_call_error",
                                "location": f"message_{msg_idx}_call_{call_idx}",
                                "message": f"Tool '{tool_name}' not found in toolset",
                            }
                        )
                        all_valid = False
                        continue

                    # 检查参数
                    if tool_name in tool_schemas:
                        schema = tool_schemas[tool_name].get("inputSchema", {})
                        required_params = set(schema.get("required", []))
                        properties = schema.get("properties", {})
                        provided_params = set(call.get("arguments", {}).keys())

                        # 检查必需参数
                        if self.validate_required_params:
                            missing_params = required_params - provided_params
                            if missing_params:
                                errors.append(
                                    {
                                        "type": "tool_call_error",
                                        "location": f"message_{msg_idx}_call_{call_idx}",
                                        "message": f"Missing required parameters: {missing_params}",
                                    }
                                )
                                all_valid = False

                        # 检查未知参数
                        if self.reject_unknown_params:
                            unknown_params = provided_params - set(properties.keys())
                            if unknown_params:
                                errors.append(
                                    {
                                        "type": "tool_call_error",
                                        "location": f"message_{msg_idx}_call_{call_idx}",
                                        "message": f"Unknown parameters: {unknown_params}",
                                    }
                                )
                                all_valid = False

                        # 检查参数类型
                        if self.validate_param_types:
                            arguments = call.get("arguments", {})
                            for param_name, param_value in arguments.items():
                                if param_name in properties:
                                    expected_type = properties[param_name].get(
                                        "type", ""
                                    )
                                    if not self._check_param_type(
                                        param_value, expected_type
                                    ):
                                        errors.append(
                                            {
                                                "type": "tool_call_error",
                                                "location": f"message_{msg_idx}_call_{call_idx}_param_{param_name}",
                                                "message": f"Parameter '{param_name}' type mismatch: expected {expected_type}",
                                            }
                                        )
                                        all_valid = False

        return all_valid

    def _check_param_type(self, value: Any, expected_type: str | list) -> bool:
        """检查参数值是否符合预期类型。"""
        # 处理 type 可能是数组的情况（JSON Schema 允许 ["string", "null"] 表示可选字段）
        if isinstance(expected_type, list):
            # 数组形式：只要值符合其中一种类型就算有效
            for t in expected_type:
                if t in self.TYPE_MAP:
                    expected_python_type = self.TYPE_MAP[t]
                    if isinstance(value, expected_python_type):
                        return True
            # 如果 value 是 None，检查是否允许 null 类型
            if value is None and "null" in expected_type:
                return True
            return False  # 不符合任何预期类型
        
        # 字符串形式的类型检查
        if expected_type not in self.TYPE_MAP:
            return True  # 未知类型，跳过检查

        expected_python_type = self.TYPE_MAP[expected_type]
        return isinstance(value, expected_python_type)

    def _validate_dialogue_format(
        self, trajectory: list[dict], errors: list[dict]
    ) -> bool:
        """验证对话格式是否正确。"""
        all_valid = True

        if not trajectory:
            errors.append(
                {
                    "type": "format_error",
                    "location": "trajectory",
                    "message": "Empty trajectory",
                }
            )
            return False

        # 检查第一条消息是否是 system
        if self.first_message_must_be_system:
            if trajectory[0].get("role") != "system":
                errors.append(
                    {
                        "type": "format_error",
                        "location": "message_0",
                        "message": "First message must be from 'system' role",
                    }
                )
                all_valid = False

        # 检查 turn order
        if self.validate_turn_order and len(trajectory) > 1:
            for i in range(len(trajectory) - 1):
                current_role = trajectory[i].get("role", "")
                next_role = trajectory[i + 1].get("role", "")
                transition = (current_role, next_role)

                # 检查是否在无效转场列表中
                if transition in self.invalid_transitions:
                    errors.append(
                        {
                            "type": "format_error",
                            "location": f"message_{i}_to_{i+1}",
                            "message": f"Invalid transition: {current_role} -> {next_role}",
                        }
                    )
                    all_valid = False

        return all_valid

    def run_data_frame(self, df: pd.DataFrame):
        rtn: list[dict] = []
        total_count = len(df)
        validation_failures: dict[str, int] = {}

        for x in df.to_dict(orient="records"):
            try:
                # 检查输入字段是否存在
                if (
                    self.candidate_tools_key not in x
                    or self.trajectory_key not in x
                    or x[self.candidate_tools_key] is None
                    or x[self.trajectory_key] is None
                ):
                    continue

                # 解析工具定义
                try:
                    if isinstance(x[self.candidate_tools_key], str):
                        tools = json.loads(x[self.candidate_tools_key])
                    else:
                        tools = x[self.candidate_tools_key]
                except (json.JSONDecodeError, TypeError):
                    continue

                # 解析轨迹
                try:
                    if isinstance(x[self.trajectory_key], str):
                        trajectory = json.loads(x[self.trajectory_key])
                    else:
                        trajectory = x[self.trajectory_key]
                except (json.JSONDecodeError, TypeError):
                    continue

                trajectory = trajectory[self.trajectory_key]
                # 确保是列表
                if not isinstance(trajectory, list):
                    continue
                if not isinstance(tools, list):
                    continue

                # 执行验证
                all_errors = []
                tools_valid = self._validate_tool_definitions(tools, all_errors)

                # 构建工具集合和 schema 映射
                tool_set = {t.get("name", "") for t in tools}
                tool_schemas = {t.get("name", ""): t for t in tools}

                calls_valid = self._validate_tool_calls(
                    trajectory, tool_set, tool_schemas, all_errors
                )
                format_valid = self._validate_dialogue_format(trajectory, all_errors)

                is_valid = tools_valid and calls_valid and format_valid

                # 统计失败原因
                if not is_valid:
                    for error in all_errors:
                        error_type = error.get("type", "other")
                        validation_failures[error_type] = (
                            validation_failures.get(error_type, 0) + 1
                        )

                # 构建输出
                output = {
                    "is_valid": is_valid,
                    "tools_validated": tools_valid,
                    "tool_calls_validated": calls_valid,
                    "format_validated": format_valid,
                }

                if self.include_error_details and all_errors:
                    output["errors"] = all_errors

                x[self.output_key] = output

                if is_valid:
                    rtn.append(x)
                elif not self.drop_failed_entries:
                    # 如果配置为不丢弃失败条目，也加入输出（带 is_valid=False 标记）
                    rtn.append(x)
            except Exception as e:
                self.logger.warning(f"Skipping entry due to exception: {e}")
                continue

        # 构建统计信息
        stats_parts = [
            f"Total: {total_count}",
            f"Passed: {len(rtn)}",
            f"Failed: {total_count - len(rtn)}",
        ]
        for failure_type, count in validation_failures.items():
            stats_parts.append(f"{failure_type}: {count}")

        if self.drop_failed_entries:
            stats_parts.append(f"Dropped: {total_count - len(rtn)}")
        self.logger.info(f"Validation complete. " + ", ".join(stats_parts))

        filtered_df = pd.DataFrame(rtn)
        return filtered_df

    def run(
        self,
        storage: DataFlowStorage,
        input_candidate_tools_key: str,
        input_trajectory_key: str,
        output_key: str,
    ) -> str:
        """运行验证器。"""
        self.candidate_tools_key = input_candidate_tools_key
        self.trajectory_key = input_trajectory_key
        self.output_key = output_key

        df: pd.DataFrame = storage.read("dataframe")
        filtered_df = self.run_data_frame(df)
        storage.write(filtered_df)
        return output_key


if __name__ == "__main__":
    rv = TrajectoryRuleValidator(
        tool_definition_rules={
            "required_fields": ["name", "description", "inputSchema"],
            "schema_required_fields": ["type", "properties", "required"],
            "name_pattern": "^[a-z][a-z0-9_]*$",
            "unique_names": True,
            "valid_param_types": [
                "string",
                "number",
                "integer",
                "boolean",
                "array",
                "object",
            ],
        },
        # 工具调用验证规则
        tool_call_rules={
            "validate_tool_names": True,
            "validate_required_params": True,
            "validate_param_types": True,
            "reject_unknown_params": True,
        },
        # 对话格式验证规则
        format_rules={
            "first_message_must_be_system": True,
            "validate_turn_order": True,
            "valid_transitions": [
                ["system", "user"],  # system 必须是第一条消息，之后只能跟 user
                ["user", "assistant"],  # user 消息后必须跟 assistant
                ["assistant", "tool"],  # assistant 有 tool_call 后跟 tool
                ["tool", "assistant"],  # tool 结果后必须跟 assistant
                ["assistant", "user"],  # assistant 无 tool_call 后跟 user
            ],
            "invalid_transitions": [
                [
                    "tool",
                    "user",
                ],  # 论文明确禁止：Tool result cannot followed by user message
                ["assistant", "assistant"],  # assistant 后不能直接跟另一个 assistant
                ["user", "user"],  # user 后不能直接跟另一个 user
                ["system", "system"],  # system 后只能跟 user
                ["system", "tool"],  # system 后只能跟 user
                ["system", "assistant"],  # system 后只能跟 user
                ["user", "system"],  # system 只能作为第一条消息
                ["user", "tool"],  # user 后必须是 assistant
                ["assistant", "system"],  # system 只能作为第一条消息
                ["tool", "system"],  # system 只能作为第一条消息
                ["tool", "tool"],  # tool 后必须是 assistant
            ],
        },
        # 输出配置
        output_config={
            "include_error_details": True,
            "include_suggestions": False,
        },
    )
    rv.candidate_tools_key = "candidate_tools"
    rv.trajectory_key = "refined_trajectory"
    rv.output_key = "validated_result"
    from pathlib import Path

    ds = []
    for line in open(
        Path("/data/wuziming/trajectory-generation-flow/v0006/00000005/00000001.jsonl")
    ):
        d = json.loads(line)
        ds.append(d)
    new_df = rv.run_data_frame(pd.DataFrame(ds))
    # for x in new_df.to_dict("records"):
    #     print(json.dumps(x, ensure_ascii=False, indent=2))
    print(len(list(new_df.to_dict("records"))))
