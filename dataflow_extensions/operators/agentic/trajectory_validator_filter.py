import re
from typing import Any

import pandas as pd

from dataflow import get_logger
from dataflow.core import OperatorABC
from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.utils.storage import DataFlowStorage


@OPERATOR_REGISTRY.register()
class TrajectoryRuleValidatorFilter(OperatorABC):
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
        self.logger.info("Initializing TrajectoryRuleValidatorFilter")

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
        self.first_message_must_be_system = (format_rules or {}).get(
            "first_message_must_be_system", True
        )
        self.validate_turn_order = (format_rules or {}).get("validate_turn_order", True)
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
            return "TrajectoryRuleValidatorFilter"

    def _add_error(
        self, errors: list[dict], error_type: str, location: str, message: str
    ):
        """辅助函数：添加错误信息。"""
        errors.append({"type": error_type, "location": location, "message": message})

    def _validate_tool_definitions(self, tools: list[dict], errors: list[dict]) -> bool:
        """验证工具定义是否符合 OpenAI schema 格式。"""
        all_valid = True
        tool_names = set()

        for idx, tool in enumerate(tools):
            tool_name = tool.get("name", f"unknown_{idx}")

            for field in self.tool_required_fields:
                if field not in tool:
                    self._add_error(
                        errors,
                        "tool_definition_error",
                        f"tool_{idx}",
                        f"Tool '{tool_name}' missing required field: {field}",
                    )
                    all_valid = False

            if "name" in tool:
                if not self.name_pattern.match(tool["name"]):
                    self._add_error(
                        errors,
                        "tool_definition_error",
                        f"tool_{idx}",
                        f"Tool name '{tool['name']}' does not match pattern",
                    )
                    all_valid = False
                if self.unique_names and tool["name"] in tool_names:
                    self._add_error(
                        errors,
                        "tool_definition_error",
                        f"tool_{idx}",
                        f"Duplicate tool name: {tool['name']}",
                    )
                    all_valid = False
                tool_names.add(tool["name"])

            # 检查 inputSchema
            if "inputSchema" in tool:
                schema = tool["inputSchema"]

                for field in self.schema_required_fields:
                    if field not in schema:
                        self._add_error(
                            errors,
                            "tool_definition_error",
                            f"tool_{idx}_schema",
                            f"Schema missing required field: {field}",
                        )
                        all_valid = False

                if "properties" in schema:
                    for param_name, param_def in schema["properties"].items():
                        if "type" in param_def:
                            param_type = param_def["type"]
                            types_to_check = (
                                param_type
                                if isinstance(param_type, list)
                                else [param_type]
                            )
                            for t in types_to_check:
                                if t not in self.valid_param_types:
                                    self._add_error(
                                        errors,
                                        "tool_definition_error",
                                        f"tool_{idx}_param_{param_name}",
                                        f"Invalid parameter type '{t}'",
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
                        self._add_error(
                            errors,
                            "tool_call_error",
                            f"message_{msg_idx}_call_{call_idx}",
                            f"Tool '{tool_name}' not found in toolset",
                        )
                        all_valid = False
                        continue

                    if tool_name in tool_schemas:
                        schema = tool_schemas[tool_name].get("inputSchema", {})
                        required_params = set(schema.get("required", []))
                        properties = schema.get("properties", {})
                        provided_params = set(call.get("arguments", {}).keys())

                        if self.validate_required_params:
                            missing = required_params - provided_params
                            if missing:
                                self._add_error(
                                    errors,
                                    "tool_call_error",
                                    f"message_{msg_idx}_call_{call_idx}",
                                    f"Missing params: {missing}",
                                )
                                all_valid = False

                        if self.reject_unknown_params:
                            unknown = provided_params - set(properties.keys())
                            if unknown:
                                self._add_error(
                                    errors,
                                    "tool_call_error",
                                    f"message_{msg_idx}_call_{call_idx}",
                                    f"Unknown params: {unknown}",
                                )
                                all_valid = False

                        if self.validate_param_types:
                            for param_name, param_value in call.get(
                                "arguments", {}
                            ).items():
                                if param_name in properties:
                                    expected_type = properties[param_name].get(
                                        "type", ""
                                    )
                                    if not self._check_param_type(
                                        param_value, expected_type
                                    ):
                                        self._add_error(
                                            errors,
                                            "tool_call_error",
                                            f"message_{msg_idx}_call_{call_idx}_param_{param_name}",
                                            f"Type mismatch for '{param_name}'",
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
        if not trajectory:
            self._add_error(errors, "format_error", "trajectory", "Empty trajectory")
            return False

        all_valid = True
        if self.first_message_must_be_system and trajectory[0].get("role") != "system":
            self._add_error(
                errors, "format_error", "message_0", "First message must be 'system'"
            )
            all_valid = False

        if self.validate_turn_order and len(trajectory) > 1:
            for i in range(len(trajectory) - 1):
                cur = trajectory[i].get("role", "")
                nxt = trajectory[i + 1].get("role", "")
                if (cur, nxt) in self.invalid_transitions:
                    self._add_error(
                        errors,
                        "format_error",
                        f"message_{i}_to_{i+1}",
                        f"Invalid transition: {cur} -> {nxt}",
                    )
                    all_valid = False
        return all_valid

    def run_data_frame(self, df: pd.DataFrame):
        rtn: list[dict] = []
        total_count = len(df)
        validation_failures: dict[str, int] = {}

        for x in df.to_dict(orient="records"):
            try:
                if (
                    self.candidate_tools_key not in x
                    or self.trajectory_key not in x
                    or x[self.candidate_tools_key] is None
                    or x[self.trajectory_key] is None
                ):
                    continue

                tools = x[self.candidate_tools_key]
                trajectory = x[self.trajectory_key].get(self.trajectory_key, [])

                if not isinstance(trajectory, list) or not isinstance(tools, list):
                    continue

                all_errors = []
                tools_valid = self._validate_tool_definitions(tools, all_errors)
                tool_set = {t.get("name", "") for t in tools}
                tool_schemas = {t.get("name", ""): t for t in tools}

                calls_valid = self._validate_tool_calls(
                    trajectory, tool_set, tool_schemas, all_errors
                )
                format_valid = self._validate_dialogue_format(trajectory, all_errors)
                is_valid = tools_valid and calls_valid and format_valid

                if not is_valid:
                    for error in all_errors:
                        validation_failures[error.get("type", "other")] = (
                            validation_failures.get(error.get("type", "other"), 0) + 1
                        )

                output = {
                    "is_valid": is_valid,
                    "tools_validated": tools_valid,
                    "tool_calls_validated": calls_valid,
                    "format_validated": format_valid,
                }
                if self.include_error_details and all_errors:
                    output["errors"] = all_errors

                x[self.output_key] = output
                if is_valid or not self.drop_failed_entries:
                    rtn.append(x)
            except Exception as e:
                self.logger.warning(f"Skipping entry: {e}")
                continue

        stats = [
            f"Total: {total_count}",
            f"Passed: {len(rtn)}",
            f"Failed: {total_count - len(rtn)}",
        ]
        stats.extend(f"{k}: {v}" for k, v in validation_failures.items())
        if self.drop_failed_entries:
            stats.append(f"Dropped: {total_count - len(rtn)}")
        self.logger.info("Validation complete. " + ", ".join(stats))

        return pd.DataFrame(rtn)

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
