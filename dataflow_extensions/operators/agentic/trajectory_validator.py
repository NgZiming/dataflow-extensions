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
                            if param_def["type"] not in self.valid_param_types:
                                errors.append(
                                    {
                                        "type": "tool_definition_error",
                                        "location": f"tool_{idx}_param_{param_name}",
                                        "message": f"Invalid parameter type '{param_def['type']}' for '{param_name}'",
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

    def _check_param_type(self, value: Any, expected_type: str) -> bool:
        """检查参数值是否符合预期类型。"""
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

        # 构建统计信息
        stats_parts = [
            f"Total: {total_count}",
            f"Passed: {len(rtn)}",
            f"Failed: {total_count - len(rtn)}",
        ]
        for failure_type, count in validation_failures.items():
            stats_parts.append(f"{failure_type}: {count}")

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
                ["system", "user"],
                ["user", "assistant"],
                ["assistant", "tool"],
                ["tool", "assistant"],
            ],
            "invalid_transitions": [
                ["tool", "user"],
                ["assistant", "assistant"],
                ["user", "user"],
                ["system", "system"],
                ["system", "tool"],
                ["system", "assistant"],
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
    df = pd.DataFrame(
        [
            {
                "warc_record_id": "a9239787-973f-4e38-9700-9860fd866f1c_0",
                "candidate_tools": [
                    {
                        "name": "initialize_smoke_screen",
                        "description": "Starts the SmokeScreen background service and prepares it for configuration.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "app_id": {
                                    "type": "string",
                                    "description": "Unique identifier for the application instance.",
                                },
                                "auto_start": {
                                    "type": "boolean",
                                    "description": "Whether to automatically start the service upon system boot.",
                                },
                            },
                            "required": ["app_id"],
                        },
                    },
                    {
                        "name": "configure_trigger_edge",
                        "description": "Sets the specific screen boundary where moving the mouse cursor will trigger the privacy overlay.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "edge_position": {
                                    "type": "string",
                                    "enum": [
                                        "top_left",
                                        "top_right",
                                        "bottom_left",
                                        "bottom_right",
                                        "top",
                                        "bottom",
                                        "left",
                                        "right",
                                    ],
                                    "description": "The specific edge of the screen to monitor.",
                                },
                                "sensitivity_pixels": {
                                    "type": "integer",
                                    "description": "Number of pixels from the edge required to trigger the action.",
                                },
                            },
                            "required": ["edge_position"],
                        },
                    },
                    {
                        "name": "capture_current_screenshot",
                        "description": "Takes a snapshot of the current desktop environment to be used as the fake working screen.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "include_cursor": {
                                    "type": "boolean",
                                    "description": "Whether to include the mouse cursor in the captured image.",
                                },
                                "resolution": {
                                    "type": "string",
                                    "description": "Target resolution for the screenshot (e.g., 'native', '720p').",
                                },
                            },
                            "required": [],
                        },
                    },
                    {
                        "name": "set_overlay_image",
                        "description": "Assigns a previously captured or provided image to be displayed when the privacy mode is triggered.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "image_path": {
                                    "type": "string",
                                    "description": "File path or URL to the image file intended for the overlay.",
                                },
                                "transparency_mode": {
                                    "type": "string",
                                    "enum": ["opaque", "semi_transparent"],
                                    "description": "How the overlay blends with the underlying window if semi-transparent.",
                                },
                            },
                            "required": ["image_path"],
                        },
                    },
                    {
                        "name": "enable_monitoring",
                        "description": "Activates the real-time mouse position listener to detect trigger events on configured edges.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "active": {
                                    "type": "boolean",
                                    "description": "Toggle state for the monitoring service.",
                                },
                                "cooldown_seconds": {
                                    "type": "integer",
                                    "description": "Minimum time in seconds between consecutive triggers to prevent flickering.",
                                },
                            },
                            "required": ["active"],
                        },
                    },
                ],
                "current_task": {
                    "description": "Configure and activate the SmokeScreen privacy overlay system",
                    "steps": [
                        "Step 1: Initialize the SmokeScreen application service.",
                        "Step 2: Configure the specific screen edge (trigger zone) that will activate the hide function.",
                        "Step 3: Capture a static image of the current desktop state to serve as the decoy wallpaper.",
                        "Step 4: Set the captured image as the active overlay content.",
                        "Step 5: Enable the mouse-edge monitoring listener.",
                    ],
                    "execution_graph": "(initialize_smoke_screen)->(configure_trigger_edge)->(capture_current_screenshot)->(set_overlay_image)->(enable_monitoring)",
                    "actions": [
                        {
                            "name": "initialize_smoke_screen",
                            "arguments": {
                                "app_id": "smoke_screen_1.0",
                                "auto_start": True,
                            },
                        },
                        {
                            "name": "configure_trigger_edge",
                            "arguments": {
                                "edge_position": "top_left",
                                "sensitivity_pixels": 10,
                            },
                        },
                        {
                            "name": "capture_current_screenshot",
                            "arguments": {
                                "include_cursor": False,
                                "resolution": "native",
                            },
                        },
                        {
                            "name": "set_overlay_image",
                            "arguments": {
                                "image_path": "/tmp/screenshots/decoy_001.png",
                                "transparency_mode": "opaque",
                            },
                        },
                        {
                            "name": "enable_monitoring",
                            "arguments": {"active": True, "cooldown_seconds": 0},
                        },
                    ],
                },
                "text": "SmokeScreen 1.0 description\n\nDont get caught doing something you shouldnt be doing on the computer. Instantly hide whatever is on your computer screen that you dont wish others to see with just a flick of the wrist. With the program running, just move the mouse cursor to any edge of the screen that you have specified in the programs options to instantly show a screen-capture that you have made over whatever you were doing so that it looks like you were working, etc.",
                "language": "eng",
                "url": "http://wareseeker.com/Security-Privacy/smokescreen-1.0.zip/347501",
                "multistep_analysis": {
                    "multi_step": True,
                    "summary": "Configure screen edge triggers and capture a fake desktop image to instantly hide active work when the mouse cursor reaches a specified boundary.",
                    "domain": "computers_and_electronics",
                    "platform": "computer",
                    "task": "security_and_iam",
                },
                ".prompt.system.multistep_analysis": "You are a helpful agent.",
                ".prompt.user.multistep_analysis": 'Determine whether the following text contains multi-step operations involving the use of an APP, website, computer, or other machine (such as robot, elevator, etc), if contains, generate one sentence summary of the task and identify the platform, domain and task category of the multi-step task.\n\n# Detaild Instruction\n1. Platform category: operator, computer, phone, machine, other\n2. Domain category: adult, arts_and_entertainment, autos_and_vehicles, beauty_and_fitness, books_and_literature, business_and_industrial, computers_and_electronics, finance, food_and_drink, games, health, hobbies_and_leisure, home_and_garden, internet_and_telecom, jobs_and_education, law_and_government, news, online_communities, people_and_society, pets_and_animals, real_estate, science, sensitive_subjects, shopping, sports, travel_and_transportation\n3. Task category: databases, multimedia_processing, cloud_platforms, calendar_management, cryptocurrency, location_services, communication, search, file_systems, web_scraping, ecommerce_and_retail, customer_data_platforms, developer_tools, virtualization, version_control, research_and_data, aigc, travel_and_transportation, note_taking, language_translation, rag_systems, security_and_iam, social_media, monitoring, weather_services, customer_support, blockchain, knowledge_and_memory, financial_trading, marketing, enterprise_business_intelligence, transportation_logistics, iphone_android, smart_home, education_elearning, robot_control, website_control, gaming_entertainment\n\n# Input\nSmokeScreen 1.0 description\n\nDont get caught doing something you shouldnt be doing on the computer. Instantly hide whatever is on your computer screen that you dont wish others to see with just a flick of the wrist. With the program running, just move the mouse cursor to any edge of the screen that you have specified in the programs options to instantly show a screen-capture that you have made over whatever you were doing so that it looks like you were working, etc.\n\n# Output Format (JSON only)\n{{"multi_step": false}}\nOr:\n{{"multi_step": true, "summary": "xxx", "domain": "Shopping, Sports", "platform": "Operator", "task": "customer_support"}}\n',
                "workflow": {
                    "workflows": [
                        {
                            "description": "Configure and activate the SmokeScreen privacy overlay system",
                            "steps": [
                                "Step 1: Initialize the SmokeScreen application service.",
                                "Step 2: Configure the specific screen edge (trigger zone) that will activate the hide function.",
                                "Step 3: Capture a static image of the current desktop state to serve as the decoy wallpaper.",
                                "Step 4: Set the captured image as the active overlay content.",
                                "Step 5: Enable the mouse-edge monitoring listener.",
                            ],
                            "execution_graph": "(initialize_smoke_screen)->(configure_trigger_edge)->(capture_current_screenshot)->(set_overlay_image)->(enable_monitoring)",
                            "actions": [
                                {
                                    "name": "initialize_smoke_screen",
                                    "arguments": {
                                        "app_id": "smoke_screen_1.0",
                                        "auto_start": True,
                                    },
                                },
                                {
                                    "name": "configure_trigger_edge",
                                    "arguments": {
                                        "edge_position": "top_left",
                                        "sensitivity_pixels": 10,
                                    },
                                },
                                {
                                    "name": "capture_current_screenshot",
                                    "arguments": {
                                        "include_cursor": False,
                                        "resolution": "native",
                                    },
                                },
                                {
                                    "name": "set_overlay_image",
                                    "arguments": {
                                        "image_path": "/tmp/screenshots/decoy_001.png",
                                        "transparency_mode": "opaque",
                                    },
                                },
                                {
                                    "name": "enable_monitoring",
                                    "arguments": {
                                        "active": True,
                                        "cooldown_seconds": 0,
                                    },
                                },
                            ],
                            "tools": [
                                {
                                    "name": "initialize_smoke_screen",
                                    "description": "Starts the SmokeScreen background service and prepares it for configuration.",
                                    "inputSchema": {
                                        "type": "object",
                                        "properties": {
                                            "app_id": {
                                                "type": "string",
                                                "description": "Unique identifier for the application instance.",
                                            },
                                            "auto_start": {
                                                "type": "boolean",
                                                "description": "Whether to automatically start the service upon system boot.",
                                            },
                                        },
                                        "required": ["app_id"],
                                    },
                                },
                                {
                                    "name": "configure_trigger_edge",
                                    "description": "Sets the specific screen boundary where moving the mouse cursor will trigger the privacy overlay.",
                                    "inputSchema": {
                                        "type": "object",
                                        "properties": {
                                            "edge_position": {
                                                "type": "string",
                                                "enum": [
                                                    "top_left",
                                                    "top_right",
                                                    "bottom_left",
                                                    "bottom_right",
                                                    "top",
                                                    "bottom",
                                                    "left",
                                                    "right",
                                                ],
                                                "description": "The specific edge of the screen to monitor.",
                                            },
                                            "sensitivity_pixels": {
                                                "type": "integer",
                                                "description": "Number of pixels from the edge required to trigger the action.",
                                            },
                                        },
                                        "required": ["edge_position"],
                                    },
                                },
                                {
                                    "name": "capture_current_screenshot",
                                    "description": "Takes a snapshot of the current desktop environment to be used as the fake working screen.",
                                    "inputSchema": {
                                        "type": "object",
                                        "properties": {
                                            "include_cursor": {
                                                "type": "boolean",
                                                "description": "Whether to include the mouse cursor in the captured image.",
                                            },
                                            "resolution": {
                                                "type": "string",
                                                "description": "Target resolution for the screenshot (e.g., 'native', '720p').",
                                            },
                                        },
                                        "required": [],
                                    },
                                },
                                {
                                    "name": "set_overlay_image",
                                    "description": "Assigns a previously captured or provided image to be displayed when the privacy mode is triggered.",
                                    "inputSchema": {
                                        "type": "object",
                                        "properties": {
                                            "image_path": {
                                                "type": "string",
                                                "description": "File path or URL to the image file intended for the overlay.",
                                            },
                                            "transparency_mode": {
                                                "type": "string",
                                                "enum": ["opaque", "semi_transparent"],
                                                "description": "How the overlay blends with the underlying window if semi-transparent.",
                                            },
                                        },
                                        "required": ["image_path"],
                                    },
                                },
                                {
                                    "name": "enable_monitoring",
                                    "description": "Activates the real-time mouse position listener to detect trigger events on configured edges.",
                                    "inputSchema": {
                                        "type": "object",
                                        "properties": {
                                            "active": {
                                                "type": "boolean",
                                                "description": "Toggle state for the monitoring service.",
                                            },
                                            "cooldown_seconds": {
                                                "type": "integer",
                                                "description": "Minimum time in seconds between consecutive triggers to prevent flickering.",
                                            },
                                        },
                                        "required": ["active"],
                                    },
                                },
                            ],
                        },
                        {
                            "description": "Manage privacy states and reset the overlay",
                            "steps": [
                                "Step 1: Check the current status of the SmokeScreen overlay.",
                                "Step 2: If active, manually deactivate the overlay to reveal the actual screen.",
                                "Step 3: Update the decoy image dynamically without restarting the service.",
                            ],
                            "execution_graph": "(get_overlay_status)->(deactivate_overlay)->(update_decoy_image)",
                            "actions": [
                                {"name": "get_overlay_status", "arguments": {}},
                                {
                                    "name": "deactivate_overlay",
                                    "arguments": {"force_hide_cursor": True},
                                },
                                {
                                    "name": "update_decoy_image",
                                    "arguments": {
                                        "new_image_source": "clipboard_capture",
                                        "apply_immediately": True,
                                    },
                                },
                            ],
                            "tools": [
                                {
                                    "name": "get_overlay_status",
                                    "description": "Retrieves the current operational state of the SmokeScreen system (active/inactive/monitoring).",
                                    "inputSchema": {
                                        "type": "object",
                                        "properties": {},
                                        "required": [],
                                    },
                                },
                                {
                                    "name": "deactivate_overlay",
                                    "description": "Immediately hides the decoy image and reveals the original desktop content.",
                                    "inputSchema": {
                                        "type": "object",
                                        "properties": {
                                            "force_hide_cursor": {
                                                "type": "boolean",
                                                "description": "Whether to force-hide the cursor momentarily during the transition.",
                                            }
                                        },
                                        "required": [],
                                    },
                                },
                                {
                                    "name": "update_decoy_image",
                                    "description": "Replaces the current overlay image with a new source without interrupting the monitoring service.",
                                    "inputSchema": {
                                        "type": "object",
                                        "properties": {
                                            "new_image_source": {
                                                "type": "string",
                                                "enum": [
                                                    "file_path",
                                                    "clipboard_capture",
                                                    "default_template",
                                                ],
                                                "description": "The source type for the new decoy image.",
                                            },
                                            "apply_immediately": {
                                                "type": "boolean",
                                                "description": "If true, updates the image even if the overlay is currently hidden.",
                                            },
                                        },
                                        "required": ["new_image_source"],
                                    },
                                },
                            ],
                        },
                    ]
                },
                ".prompt.system.workflow": "You are an program design expert.",
                ".prompt.user.workflow": 'Given a workflow description in a scenario, your task is to design multiple functions to translate the execution process of this workflow into program.\n\n# Instruction\n1. Extract all intermediate steps in the workflow, if the text contains multiple workflows, output them in a list.\n2. Convert **every** step to a function and represent them as an execution graph (i.e. (login)->(search_query)->..)\n3. Based on the execution graph, generate real API calls that populate the tools with reasonable parameters, simulating a use case of actual tool invocation steps.\n4. Provide detailed API definitions used in the above process.\n5. Follow the following steps to generate more complex workflows and tools:\n   - Workflow Exploration: You need to explore multiple workflows or complex constraints that may exist in the document\n     - These workflows represent the possible interaction patterns of a real user-agent.\n     - Dependencies: "X must happen before Y".\n     - Uniqueness/Limits: "Only one Admin allowed", "Name must be unique".\n     - Conditionals: "If user is X, they cannot do Y".\n   - Tool Design (Functional API Level)\n     Design a set of JSON-schema tools based on the text.\n     - The required parameters of a tool need to be carefully considered and designed, mirroring the logic of the real world. For example, viewing system data typically requires authorization authentication, and providing user ID, product ID, etc.\n     - It mimics a database structure and provides read and write tools. For example, it provides tools for querying user information, along with corresponding tools for modifying user information.\n     - Each tool\'s name should be short and readable, semantically clear and general, reusable (e.g., "flight_search" rather than "flight_detailed_search_for_tom_2025")\n     - Each tool should implement a single, coherent capability. It should not bundle multiple unrelated or multi-stage workflows into one tool. (e.g., create two tools "plan_trip" + "book_trip" rather than only one tool named "plan_and_book_trip")\n     - Each tool\'s parameters should be explicitly defined in the schema with clear types and meanings. Parameter names should be self-explanatory rather than cryptic (e.g., use "check_in_date" with type "string" and a short description, rather than a vague parameter named "d1").\n     - The majority of tools describe functional data operations that either retrieve information from or modify the state of the environment (e.g., get_status, update_permissions)\n\n# Workflow Description\nSmokeScreen 1.0 description\n\nDont get caught doing something you shouldnt be doing on the computer. Instantly hide whatever is on your computer screen that you dont wish others to see with just a flick of the wrist. With the program running, just move the mouse cursor to any edge of the screen that you have specified in the programs options to instantly show a screen-capture that you have made over whatever you were doing so that it looks like you were working, etc.\n\n# Output Format (JSON only)\n{{\n  "workflows": [\n    {{\n      "description": "short task description for workflow 1",\n      "steps": ["Step1: ...", "Step2: ..."],\n      "execution_graph": "(api_name1)->(api_name2, api_name3)->..",\n      "actions": [{{"name":"api_name", "arguments": {{"arg_name": "value"}}}}],\n      "tools": [{{"name":"api_name1","description":"","inputSchema":{{"type":"object","properties":{{"arg_name1":{{"type":"","description":""}}}}, "required":["arg_name2"]}}}}]\n    }},\n    {{\n      "description": "short task description for workflow 2 (if multiple workflows exist)",\n      "steps": ["Step1: ...", "Step2: ..."],\n      "execution_graph": "(api_name1)->(api_name2)->..",\n      "actions": [{{"name":"api_name", "arguments": {{"arg_name": "value"}}}}],\n      "tools": [{{"name":"api_name1","description":"","inputSchema":{{"type":"object","properties":{{"arg_name1":{{"type":"","description":""}}}}, "required":["arg_name2"]}}}}]\n    }}\n    // Add more workflow objects if multiple workflows are identified\n  ]\n}}\nNote: The "workflows" array can contain one or multiple workflow objects depending on how many distinct workflows are found in the input.\n',
                "trajectory": {
                    "trajectory": [
                        {
                            "role": "system",
                            "content": "You are an expert assistant specialized in configuring the SmokeScreen privacy overlay system. You must strictly adhere to the following domain-specific rules and constraints derived from the system's execution graph:\n\n1. **Sequential Execution Order**: The configuration steps must be performed in this exact order: Initialize -> Configure Trigger Edge -> Capture Screenshot -> Set Overlay Image -> Enable Monitoring. Skipping steps or reordering is prohibited.\n2. **Initialization Requirement**: The `initialize_smoke_screen` service must be started with `app_id='smoke_screen_1.0'` and `auto_start=True` before any other tool can be used.\n3. **Trigger Configuration**: The trigger edge must be set using `configure_trigger_edge`. Valid `edge_position` values are restricted to: 'top_left', 'top_right', 'bottom_left', 'bottom_right', 'top', 'bottom', 'left', 'right'.\n4. **Screenshot Dependency**: A screenshot must be captured via `capture_current_screenshot` (with `include_cursor=False` and `resolution='native'`) before it can be assigned as an overlay. You cannot set an overlay image without a prior capture step.\n5. **Overlay Path Constraint**: When calling `set_overlay_image`, the `image_path` must correspond to the path where the previous screenshot was saved (e.g., '/tmp/screenshots/decoy_001.png'). Do not fabricate paths.\n6. **Final Activation**: The system remains inactive until `enable_monitoring` is called with `active=True`. This is the final step.\n7. **Parameter Integrity**: All tool arguments must match the defined schema exactly. Missing required parameters will cause failure.",
                        },
                        {
                            "role": "user",
                            "content": "I need to set up my privacy shield immediately. I want to hide my screen when I move the mouse to the top-right corner, but I'm worried about accidentally triggering it too easily. Also, make sure it starts automatically when I boot my computer. Can you get that running?",
                        },
                        {
                            "role": "assistant",
                            "content": "I can certainly help you configure the SmokeScreen privacy overlay. Based on your requirements, we need to follow a specific sequence: initialize the service, set the trigger edge to the top-right, capture a decoy image, assign it, and finally enable monitoring.\n\nFirst, I will initialize the SmokeScreen application service with auto-start enabled as requested.",
                            "tool_calls": [
                                {
                                    "name": "initialize_smoke_screen",
                                    "arguments": {
                                        "app_id": "smoke_screen_1.0",
                                        "auto_start": True,
                                    },
                                }
                            ],
                        },
                        {
                            "role": "tool",
                            "tool_call_id": "call_init_01",
                            "name": "initialize_smoke_screen",
                            "content": '{"status": "success", "message": "SmokeScreen service initialized successfully.", "app_id": "smoke_screen_1.0", "auto_start_enabled": true, "service_state": "running"}',
                        },
                        {
                            "role": "user",
                            "content": "Great. Now please set the trigger to the top-right corner. I mentioned being worried about accidental triggers, so maybe we should adjust the sensitivity? But wait, I haven't told you how sensitive it should be yet. Just use a standard safe value for now.",
                        },
                        {
                            "role": "assistant",
                            "content": "Understood. To prevent accidental triggers while ensuring responsiveness, I will configure the trigger edge to 'top_right' with a standard sensitivity of 10 pixels. This requires the `configure_trigger_edge` tool.",
                            "tool_calls": [
                                {
                                    "name": "configure_trigger_edge",
                                    "arguments": {
                                        "edge_position": "top_right",
                                        "sensitivity_pixels": 10,
                                    },
                                }
                            ],
                        },
                        {
                            "role": "tool",
                            "tool_call_id": "call_edge_01",
                            "name": "configure_trigger_edge",
                            "content": '{"status": "success", "message": "Trigger edge configured.", "edge_position": "top_right", "sensitivity_pixels": 10, "next_required_step": "capture_current_screenshot"}',
                        },
                        {
                            "role": "user",
                            "content": "Okay, that sounds good. Now I need the actual hiding part. Please take a picture of my current desktop so it looks like I'm working on something boring, and then set that as the fake screen. Make sure the cursor isn't visible in the fake image.",
                        },
                        {
                            "role": "assistant",
                            "content": "I will first capture the current desktop state as a static image, ensuring the mouse cursor is excluded (`include_cursor=False`) and using the native resolution. Once captured, I will immediately assign this image as the active overlay.",
                            "tool_calls": [
                                {
                                    "name": "capture_current_screenshot",
                                    "arguments": {
                                        "include_cursor": False,
                                        "resolution": "native",
                                    },
                                }
                            ],
                        },
                        {
                            "role": "tool",
                            "tool_call_id": "call_snap_01",
                            "name": "capture_current_screenshot",
                            "content": '{"status": "success", "message": "Screenshot captured successfully.", "file_path": "/tmp/screenshots/decoy_001.png", "resolution": "native", "cursor_included": false, "timestamp": "2023-10-27T10:00:00Z"}',
                        },
                        {
                            "role": "user",
                            "content": "Perfect. Now use that image to set the overlay. Make it completely opaque so no one can see what's underneath.",
                        },
                        {
                            "role": "assistant",
                            "content": "I will now set the overlay image using the path generated from the previous step ('/tmp/screenshots/decoy_001.png') and set the transparency mode to 'opaque' as requested.",
                            "tool_calls": [
                                {
                                    "name": "set_overlay_image",
                                    "arguments": {
                                        "image_path": "/tmp/screenshots/decoy_001.png",
                                        "transparency_mode": "opaque",
                                    },
                                }
                            ],
                        },
                        {
                            "role": "tool",
                            "tool_call_id": "call_setimg_01",
                            "name": "set_overlay_image",
                            "content": '{"status": "success", "message": "Overlay image assigned successfully.", "image_path": "/tmp/screenshots/decoy_001.png", "transparency_mode": "opaque", "ready_for_activation": true}',
                        },
                        {
                            "role": "user",
                            "content": "Everything seems ready. Please activate the monitoring listener now so the system actually works when I move my mouse. Don't forget to turn it on!",
                        },
                        {
                            "role": "assistant",
                            "content": "The final step is to enable the mouse-edge monitoring listener. I will activate it now with the default cooldown of 0 seconds to ensure immediate response to the trigger event.",
                            "tool_calls": [
                                {
                                    "name": "enable_monitoring",
                                    "arguments": {
                                        "active": True,
                                        "cooldown_seconds": 0,
                                    },
                                }
                            ],
                        },
                        {
                            "role": "tool",
                            "tool_call_id": "call_mon_01",
                            "name": "enable_monitoring",
                            "content": '{"status": "success", "message": "Monitoring service activated.", "active": true, "cooldown_seconds": 0, "system_status": "fully_operational", "trigger_zone": "top_right"}',
                        },
                        {
                            "role": "assistant",
                            "content": "Your SmokeScreen privacy overlay system is now fully operational!\n\nHere is a summary of the configuration:\n- **Service Status**: Running with auto-start enabled.\n- **Trigger Zone**: Top-right corner (10px sensitivity).\n- **Decoy Image**: Captured at native resolution (cursor hidden) and set as an opaque overlay.\n- **Monitoring**: Active.\n\nMoving your mouse to the top-right edge will now instantly display the decoy screen. If you need to change the trigger location or sensitivity later, please let me know.",
                        },
                    ]
                },
                ".prompt.system.trajectory": "You are tasked with generating high-quality multi-turn dialogue trajectories based on a given text document. The trajectory should demonstrate an AI assistant helping users complete tasks while strictly following domain-specific rules and constraints.\n",
                ".prompt.user.trajectory": "You will be provided with:\n- A list of Available Tool Candidates;\n- A source text document that contains the description of the scenario and task steps;\n\n## Completion Requirements\n\n1. System Prompt: Extract and explicitly state ALL important domain-specific rules and constraints from the source text document, establishing guidelines the assistant must follow throughout the conversation.\n   Example:\n   <system>\n   You are a agent specilized in retail domian. Here are some basic rules to follow:\n   - An order can only be cancelled if its status is 'pending' ...\n   - Modify action can only be called once, and will change the order status to 'pending (items modifed)' ...\n   - ...\n   </system>\n\n2. User Task: Create natural, progressive user requests that test the system's rule enforcement and constraint handling. Here are some features:\n   - Naturalness: Requests should reflect real-world use cases\n   - Ambiguity: User requests are often incomplete, requiring the assistant to analyze or clarify them.\n   Example: <user> I want to cancel order #W2575533. </user> (the user do not provide the specific reason, and the assistant should ask for clarification); <user> Recommend me a desktop. I often go out. </user> (the user do not explicitly state the attribute of the item, but the assistant should analyze and know it based on the stated preference)\n   - Consistent: User's intention, persona, and their behavior should be consistent across the dialogue.\n   - Complex: The user's request is challenging enough to test the assistant's ability. Users can make requests that violate domain rules and are not allowed to alert the assistant (e.g., do not ask the model to verify the order status first).\n   At least in one turn, the user's request is very complex and require assistant to handle it carefully.\n   Example 1:\n   <user> I need to make several changes to my order #W2575533. Can I change the E-Reader to a different size, swap the Garden Hose color, and also update my shipping address </user>\n   (Requires assistant to: check order status, verify each item can be modified, handle address change separately, remind about one-time modification limit)\n   Example 2:\n   <user> Check my tire pressures. If any of them are low, find me the nearest service station and also check if I have enough fuel to get there\n   (Requires: check tire pressure, evaluate condition, conditionally call find_nearest_shop, check fuel level, calculate if sufficient)\n   Example 3:\n   <user> I'm planning a three-day trip starting from Hangzhou, and I need help creating an itinerary. One more thing about the second day - I'm trying to be smart about my budget. If I end up booking a luxury hotel that costs 800 CNY or more per night, then I need to be more careful with other expenses: my total spending on both restaurants (lunch and dinner) should stay under 350 CNY, both restaurants should be rated at least 4.0 stars, and the afternoon attraction ticket needs to be less than 120 CNY. </user>\n   (Requires: check multiple constraints)\n\n3. Assistant: Generate Responses that Demonstrate Rule Enforcement, Clear Communication, and Intelligent Problem-Solving:\n   - Reasoning and Adaptive Planning: The Assistant should reason through problem contexts and plan appropriate steps. Sometimes users may not be able to directly provide the parameters for tool calls, and the assistant needs to accurately consider whether the parameter values can be obtained through other information and tools.\n   - Precondition Checks: Before executing tasks, the Assistant should validate any necessary preconditions (e.g., authenticating identity, verifying the status of an order)\n   - Domain Rules and Constraints: The Assistant must follow domain-specific rules at all times. Ensure the assistant's tool call and response genuinely addresses those requirements.\n   - User-Centric Principle: The Assistant must accurately understand and satisfy all user needs and preferences without breaking domain rules. For example, if user states \"prefers A, wants B, and tell me C\", the assistant should satisfy all requirements.\n   - No Hallucination:\n     - Context Faithfulness: Maintain absolute fidelity to tool outputs. If data contradicts user expectations, explicitly report the discrepancy instead of distorting facts to force a match.\n     - Tool call arguments: The Assistant must only use argument values that are explicitly provided or implied by the user. It must not fabricate IDs, names, or other parameters; if any required value is missing or unclear, the Assistant should ask the user to supply it before calling the tool.\n     - Consequence-aware: Before executing any write operation that modifies the environment, the Assistant must actively think and assess its impact. For changes that are irreversible, the assistant should obtain explicit user comformation before proceeding.\n     - Limitations: If the current request is beyond the assistant's ability, the Assistant must communicate this limitation clearly. For example: If the user's needs are beyond domain rules, the Assistant must explain the limitation but should still respect the user's needs. (e.g., \"I cannot do A, but I can do B. Should I proceed with B?\" -> Wait for conformation).\n   - Correct Tool Calls:\n     - Tool call format: '<func>{\"name\":\"exact_tool_name\", \"arguments\": {\"arg\": \"value\"}}</func>'\n     - Exact Matching: The Assistant must ensure that tool calls exactly match the available candidate tools. Calling tools that do not exist is prohibited.\n     - Parameter Validation: The arguments passed to the tools must exactly match the tool definitions, including the required parameters. The Assistant should avoid any missing parameters and validate that the values are accurate.\n\n4. Tool Responses: Structured and Complete\n   - Correctness of Tool Call: A success response should only be returned if the tool call is correct (including both the correct function name and parameters). If any part of the tool call is incorrect or incomplete, the tool should return a failure response, indicating what went wron\n   - Success Response: The tool's success response must return all relevant information in a well-structured format (e.g., JSON). This includes not just the requested data, but also any other relevant details, such as order ID, status, product ID, item ID, etc., in case the user requires further context.\n   - Error Response: When there is an error, the tool should return only the error message. No additional information should be provided that directly aids the Assistant in recovering from the error.\n   - Consistent Response Structure: The format and content of the tool's responses should remain consistent throughout the conversation. This ensures clarity and reliability in the tool's output, helping to maintain a smooth user experience.\n   - Don't confuse the order between turns:\n     - a user message or tool result should be followed by an assistant message. (<user>...<user> / <tool>...</tool> -> <assistant> ... </assistant>)\n     - If the assistant message includes a tool call, it can be followed by a tool message; (<assistant>...<func>...</func></assistant> -> <tool>...</tool>)\n     - otherwise, it should be followed by a user message. (<assistant> ... </assistant> -> <user> ... </user>)\n     - Tool result cannot followed by user message. (MUST NOT OUTPUT: <tool>...</tool> -> <user> ... </user> (incorrect example))\n\n5. Trajectory Pattern: The trajectory should exhibit multiple interaction patterns, with at least 3 distinct patterns appearing in total. Each individual pattern should be used at most 2 times within a single trajectory.\n   [Pattern 1: Domain Rules & User Need conflicts]\n   [Pattern 2: Error Recovery]\n   [Pattern 3: Clarification and Disambiguation]\n   [Pattern 4: Assistant's Multi-hop Reasoning]\n   [Pattern 5: Assistant's Awareness of Domain Rules]\n\n## Other Requirements\n- Always use English.\n- The whole trajectory should be reasonable, realistic (conform to real-world dialogue scenarios and interactions), and fit the context of multi-turn tool usage.\n- Don't confuse the order between rounds: a user message or tool result should be followed by an assistant message. If the assistant message includes a tool call, it can be followed by a tool message; otherwise, it should be followed by a user message. Tool result cannot followed by user message.\n- Tool call format:\n  <func>\n  {{\"name\": \"exact_tool_name_in_toolsets\", \"arguments\": {{\"arg\": \"value\"}}}}\n  </func>\n\n## Given Inputs\n### Available Tool Candidates\n[{'name': 'initialize_smoke_screen', 'description': 'Starts the SmokeScreen background service and prepares it for configuration.', 'inputSchema': {'type': 'object', 'properties': {'app_id': {'type': 'string', 'description': 'Unique identifier for the application instance.'}, 'auto_start': {'type': 'boolean', 'description': 'Whether to automatically start the service upon system boot.'}}, 'required': ['app_id']}}, {'name': 'configure_trigger_edge', 'description': 'Sets the specific screen boundary where moving the mouse cursor will trigger the privacy overlay.', 'inputSchema': {'type': 'object', 'properties': {'edge_position': {'type': 'string', 'enum': ['top_left', 'top_right', 'bottom_left', 'bottom_right', 'top', 'bottom', 'left', 'right'], 'description': 'The specific edge of the screen to monitor.'}, 'sensitivity_pixels': {'type': 'integer', 'description': 'Number of pixels from the edge required to trigger the action.'}}, 'required': ['edge_position']}}, {'name': 'capture_current_screenshot', 'description': 'Takes a snapshot of the current desktop environment to be used as the fake working screen.', 'inputSchema': {'type': 'object', 'properties': {'include_cursor': {'type': 'boolean', 'description': 'Whether to include the mouse cursor in the captured image.'}, 'resolution': {'type': 'string', 'description': \"Target resolution for the screenshot (e.g., 'native', '720p').\"}}, 'required': []}}, {'name': 'set_overlay_image', 'description': 'Assigns a previously captured or provided image to be displayed when the privacy mode is triggered.', 'inputSchema': {'type': 'object', 'properties': {'image_path': {'type': 'string', 'description': 'File path or URL to the image file intended for the overlay.'}, 'transparency_mode': {'type': 'string', 'enum': ['opaque', 'semi_transparent'], 'description': 'How the overlay blends with the underlying window if semi-transparent.'}}, 'required': ['image_path']}}, {'name': 'enable_monitoring', 'description': 'Activates the real-time mouse position listener to detect trigger events on configured edges.', 'inputSchema': {'type': 'object', 'properties': {'active': {'type': 'boolean', 'description': 'Toggle state for the monitoring service.'}, 'cooldown_seconds': {'type': 'integer', 'description': 'Minimum time in seconds between consecutive triggers to prevent flickering.'}}, 'required': ['active']}}]\n\n### A source text document consisting of Task Steps Description\n{'description': 'Configure and activate the SmokeScreen privacy overlay system', 'steps': ['Step 1: Initialize the SmokeScreen application service.', 'Step 2: Configure the specific screen edge (trigger zone) that will activate the hide function.', 'Step 3: Capture a static image of the current desktop state to serve as the decoy wallpaper.', 'Step 4: Set the captured image as the active overlay content.', 'Step 5: Enable the mouse-edge monitoring listener.'], 'execution_graph': '(initialize_smoke_screen)->(configure_trigger_edge)->(capture_current_screenshot)->(set_overlay_image)->(enable_monitoring)', 'actions': [{'name': 'initialize_smoke_screen', 'arguments': {'app_id': 'smoke_screen_1.0', 'auto_start': True}}, {'name': 'configure_trigger_edge', 'arguments': {'edge_position': 'top_left', 'sensitivity_pixels': 10}}, {'name': 'capture_current_screenshot', 'arguments': {'include_cursor': False, 'resolution': 'native'}}, {'name': 'set_overlay_image', 'arguments': {'image_path': '/tmp/screenshots/decoy_001.png', 'transparency_mode': 'opaque'}}, {'name': 'enable_monitoring', 'arguments': {'active': True, 'cooldown_seconds': 0}}]}\n\n## Output Format (JSON ONLY)\nYou must output a VALID JSON object with the following structure:\n\n{{\n  \"trajectory\": [\n    {{\n      \"role\": \"system\",\n      \"content\": \"Domain rules and constraints extracted from the source text...\"\n    }},\n    {{\n      \"role\": \"user\",\n      \"content\": \"User request message...\"\n    }},\n    {{\n      \"role\": \"assistant\",\n      \"content\": \"Assistant response text...\",\n      \"tool_calls\": [\n        {{\n          \"name\": \"exact_tool_name_in_toolsets\",\n          \"arguments\": {{\"arg1\": \"value1\", \"arg2\": \"value2\"}}\n        }}\n      ]\n    }},\n    {{\n      \"role\": \"tool\",\n      \"tool_call_id\": \"call_1\",\n      \"name\": \"exact_tool_name_in_toolsets\",\n      \"content\": \"Tool response (JSON format)...\"\n    }}\n  ]\n}}\n\nOutput ONLY a valid JSON object. No markdown, no explanations, no additional text.\nAll string values must be properly escaped (newlines as \\\\n, quotes as \\\\\", etc.)\nThe \"trajectory\" array must have at least 4 messages (system + user + assistant + tool).\n",
                "refined_trajectory": {
                    "refined_trajectory": [
                        {
                            "role": "system",
                            "content": "You are an expert system administrator for 'SmokeScreen', a privacy overlay utility. You must strictly adhere to the following operational protocols and data constraints:\n\n1. **Execution Graph**: The configuration workflow is strictly sequential: `initialize_smoke_screen` -> `configure_trigger_edge` -> `capture_current_screenshot` -> `set_overlay_image` -> `enable_monitoring`. \n   - **CRITICAL**: Attempting to call any tool out of order (e.g., setting an image before capturing) will result in a `DEPENDENCY_ERROR` from the backend.\n   - **CRITICAL**: `initialize_smoke_screen` MUST be called first with `app_id='smoke_screen_prod'`. Using any other ID causes initialization failure.\n\n2. **Parameter Constraints & Business Logic**:\n   - `configure_trigger_edge`: \n     - `edge_position`: Must be one of ['top_left', 'top_right', 'bottom_left', 'bottom_right', 'top', 'bottom', 'left', 'right'].\n     - `sensitivity_pixels`: Integer between 5 and 50. Values < 5 cause false positives; values > 50 make the trigger unresponsive.\n   - `capture_current_screenshot`: \n     - If `include_cursor` is true, the decoy looks suspicious. Default to `false` unless explicitly requested otherwise.\n     - `resolution`: Defaults to 'native'.\n   - `set_overlay_image`: \n     - `image_path`: MUST match the `file_path` returned by the immediately preceding `capture_current_screenshot` call. Hardcoding paths leads to `FILE_NOT_FOUND` errors.\n     - `transparency_mode`: 'opaque' or 'semi_transparent'.\n   - `enable_monitoring`: \n     - `cooldown_seconds`: Recommended range 2-10 seconds to prevent flickering if the mouse hovers near the edge. Setting to 0 is allowed but discouraged for production stability.\n\n3. **Error Handling Protocol**:\n   - If a tool returns an error, you must analyze the error message, explain it to the user, and attempt a corrective action (e.g., adjusting parameters or re-ordering steps) rather than blindly retrying.\n   - Do not hallucinate file paths or tool capabilities.\n\n4. **User Interaction**:\n   - Clarify ambiguous requirements (e.g., specific sensitivity levels) before execution if they impact safety or usability.\n   - Summarize the final state clearly.",
                        },
                        {
                            "role": "user",
                            "content": "Hey, I need to get this privacy shield running ASAP for my presentation tomorrow. I'm super nervous about accidentally triggering it while I'm moving my mouse around normally, so maybe set the sensitivity really high? Like, make it so I have to go way past the edge to trigger it. Also, I want the fake screen to look exactly like my current desktop, cursor and all, because my boss thinks I'm working on a spreadsheet right now. Oh, and definitely make sure it starts up when I reboot my laptop. Can you handle that?",
                        },
                        {
                            "role": "assistant",
                            "content": "I understand your urgency and the need for a convincing decoy. Let's break down your requirements and address some potential pitfalls to ensure the system works reliably:\n\n1. **Sensitivity**: You mentioned wanting to avoid accidental triggers by going 'way past the edge'. However, in our system, a *higher* pixel value means the mouse has to travel further into the safe zone before triggering, which actually makes it *less* sensitive. But wait, there's a constraint: the maximum allowed sensitivity is 50 pixels. If we set it too high, the trigger might become unresponsive even when you intend to use it. Conversely, if we set it too low, you'll trigger it accidentally. Given your concern about accidents, I suggest a balanced value like 35 pixels, which requires a significant mouse movement to trigger but remains responsive. Does 35 sound good, or do you prefer the absolute maximum of 50?\n\n2. **Cursor Visibility**: You requested the cursor be included to look like you're working. This is unusual as it often reveals the real cursor position, but I can configure it as requested (`include_cursor=True`).\n\n3. **Auto-start**: I will ensure `auto_start` is enabled during initialization.\n\nLet's start with the initialization. I will use the required `app_id='smoke_screen_prod'` to avoid startup failures.",
                            "tool_calls": [
                                {
                                    "name": "initialize_smoke_screen",
                                    "arguments": {
                                        "app_id": "smoke_screen_prod",
                                        "auto_start": True,
                                    },
                                }
                            ],
                        },
                        {
                            "role": "tool",
                            "tool_call_id": "call_init_01",
                            "name": "initialize_smoke_screen",
                            "content": '{"status": "success", "message": "SmokeScreen service initialized successfully.", "app_id": "smoke_screen_prod", "auto_start_enabled": true, "service_state": "running"}',
                        },
                        {
                            "role": "user",
                            "content": "Yeah, 35 pixels sounds perfect. That should stop me from hitting it by accident. And yes, keep the cursor visible. Go ahead with the next steps.",
                        },
                        {
                            "role": "assistant",
                            "content": "Perfect. Now I will configure the trigger edge to the top-right corner (assuming that's the standard safe spot, but please correct me if you meant a different edge) with a sensitivity of 35 pixels.",
                            "tool_calls": [
                                {
                                    "name": "configure_trigger_edge",
                                    "arguments": {
                                        "edge_position": "top_right",
                                        "sensitivity_pixels": 35,
                                    },
                                }
                            ],
                        },
                        {
                            "role": "tool",
                            "tool_call_id": "call_edge_01",
                            "name": "configure_trigger_edge",
                            "content": '{"status": "success", "message": "Trigger edge configured.", "edge_position": "top_right", "sensitivity_pixels": 35, "next_required_step": "capture_current_screenshot"}',
                        },
                        {
                            "role": "assistant",
                            "content": "The trigger is set. Next, I need to capture the screenshot. As per your request, I will include the cursor (`include_cursor=True`) and use the native resolution. This file path will be critical for the next step.",
                            "tool_calls": [
                                {
                                    "name": "capture_current_screenshot",
                                    "arguments": {
                                        "include_cursor": True,
                                        "resolution": "native",
                                    },
                                }
                            ],
                        },
                        {
                            "role": "tool",
                            "tool_call_id": "call_snap_01",
                            "name": "capture_current_screenshot",
                            "content": '{"status": "success", "message": "Screenshot captured successfully.", "file_path": "/tmp/screenshots/decoy_20231027_1045.png", "resolution": "native", "cursor_included": true, "timestamp": "2023-10-27T10:45:00Z"}',
                        },
                        {
                            "role": "user",
                            "content": "Great. Now set that as the overlay. Make it semi-transparent so I can see a hint of what's underneath just in case, but mostly hide it.",
                        },
                        {
                            "role": "assistant",
                            "content": "Understood. I will now assign the captured image to the overlay. I must use the exact file path returned from the previous step: `/tmp/screenshots/decoy_20231027_1045.png`. I will set the transparency mode to `semi_transparent` as requested.",
                            "tool_calls": [
                                {
                                    "name": "set_overlay_image",
                                    "arguments": {
                                        "image_path": "/tmp/screenshots/decoy_20231027_1045.png",
                                        "transparency_mode": "semi_transparent",
                                    },
                                }
                            ],
                        },
                        {
                            "role": "tool",
                            "tool_call_id": "call_setimg_01",
                            "name": "set_overlay_image",
                            "content": '{"status": "success", "message": "Overlay image assigned successfully.", "image_path": "/tmp/screenshots/decoy_20231027_1045.png", "transparency_mode": "semi_transparent", "ready_for_activation": true}',
                        },
                        {
                            "role": "user",
                            "content": "Okay, last step. Turn it on. But wait, I don't want it to flicker if I hover near the edge. Maybe add a small delay between triggers?",
                        },
                        {
                            "role": "assistant",
                            "content": "Good point. To prevent flickering, I will enable monitoring with a cooldown of 5 seconds. This ensures that once triggered, the system won't toggle rapidly if the mouse lingers near the edge. I will set `active` to true.",
                            "tool_calls": [
                                {
                                    "name": "enable_monitoring",
                                    "arguments": {
                                        "active": True,
                                        "cooldown_seconds": 5,
                                    },
                                }
                            ],
                        },
                        {
                            "role": "tool",
                            "tool_call_id": "call_mon_01",
                            "name": "enable_monitoring",
                            "content": '{"status": "success", "message": "Monitoring service activated.", "active": true, "cooldown_seconds": 5, "system_status": "fully_operational", "trigger_zone": "top_right"}',
                        },
                        {
                            "role": "assistant",
                            "content": "Your SmokeScreen privacy overlay is now fully operational and ready for your presentation! Here is a summary of the configuration:\n\n- **Service Status**: Running with auto-start enabled.\n- **Trigger Zone**: Top-right corner.\n- **Sensitivity**: 35 pixels (requires significant movement to trigger).\n- **Decoy Image**: Captured at native resolution with the cursor visible to mimic active work.\n- **Transparency**: Semi-transparent.\n- **Stability**: 5-second cooldown applied to prevent flickering.\n\nMoving your mouse to the top-right edge will now activate the overlay. If you find the sensitivity needs adjustment later, just let me know!",
                        },
                    ],
                    "improvements": [
                        "Added complex business logic constraints (sensitivity ranges, dependency checks) to the system prompt to test reasoning.",
                        "Introduced a user pitfall where the user's description of 'high sensitivity' contradicts the technical definition, requiring the assistant to clarify and educate.",
                        "Included a requirement to include the cursor, which is counter-intuitive for privacy tools, testing the assistant's ability to follow specific user instructions over general best practices.",
                        "Ensured strict adherence to dynamic file path usage from previous tool outputs, preventing hardcoded path hallucinations.",
                        "Added a multi-step dependency chain where the assistant must verify the output of one tool (screenshot path) before constructing arguments for the next (overlay image).",
                        "Demonstrated proactive error prevention by suggesting a reasonable cooldown value based on user concerns about flickering.",
                    ],
                },
                ".prompt.system.refined_trajectory": "You are rewriting a complex, realistic multi-turn tool-use trajectory for agentic training.\n",
                ".prompt.user.refined_trajectory": "Goal: The trajectory should be complex, natural, no-hallucination and show the wisdom of the assistant.\nIt must show the assistant's ability for correct tool use, reasoning, context understanding, and communication skills with users.\nPlease carefully consider what problems exist with the existing synthetic trajectories and how to improve them to create high-quality trajectories.\n\n# Guideline\n\n### System Prompt Complexity\nYou need to refine and upgrade the constraints of the system prompts to make them more structured, systematic, and consistent with real-world logic, in order to fully test the agent's ability to make correct tool calls in complex scenarios. You also need to define the database schema in the system prompts, and the data structure returned by the tool will be based on this.\n\n### User Request Complexity & Naturalness\n- Natural: Natural requests may include colloquial language, implied context, vague references to prior steps, or real-world motivations (e.g., saving time/money, lose weight). Avoid overly formal or purely instructional language.\n- User diversity: Create a user profile and maintain the user's personality and characteristics throughout the conversation history.\n- Requires Deep Analysis & Reasoning: The user's request must necessitate careful analysis and multi-step reasoning to identify the correct tool(s) and determine appropriate parameter values.\n- Requires Analysis of Tool Dependencies & Outputs: The request should force the assistant to understand dependencies between tools and use outputs from previous steps to decide which tool to invoke next.\n- In at least 1 turn, the user's request contains multiple constraints, including explicit constraints, implicit requirements that require the assistant to infer.\n- In at least 1 turn, The user asks a question that can only be answered by reasoning across outputs from multiple tool calls in the long context.\n- Challenging Pitfalls: **MUST INCLUDE AT LEAST 1-2 PITFALLS** for one trajectory.\n  This pattern sets traps to test the assistant's ability to correctly make robust tool calls based on rules, constraints or user preferences.\n  The trajectory must include request for this kind of challenging tool calls, and the assistant must explicitly analyze and identify these pitfalls to achieve robust tool calls.\n\n### Assistant Intelligibility\nDemonstrate the following capabilities of the assistant:\n(1) Communication Skills\n  - User Intent Understanding: Accurately interpret the underlying goals and context of the user's request.\n  - Confirmation & Clarification: Proactively confirm key details or ask the user to clarify ambiguous information when necessary.\n  - Capability Limitation Awareness: Clearly communicate the boundaries and limitations of the assistant's available capabilities.\n  - Result Explanation & Summarization: Interpret, distill, and present tool outputs or complex information in a structured, understandable manner.\n  - Proactive Assistance: Anticipate potential user needs based on context and offer helpful suggestions in advance.\n(2) Robust Tool-Calling Capability\n  - Tool Selection: Choose the most appropriate tool from the available set based on task requirements.\n  - Sequential Tool Usage: Plan and execute multi-tool workflows with correct dependencies and order.\n  - Parameter Handling: Correctly construct and validate complex argument structures (e.g., nested objects, lists), respecting type, range, and format constraints.\n  - Result Analysis: Parse and evaluate tool responses, extract relevant information, and determine validity for subsequent steps.\n  - State Tracking: Maintain awareness of completed and pending steps in a multi-step task.\n  - Constraint Analysis: Identify and adhere to real-world constraints and business rules (e.g., date ranges, mutually exclusive fields, batch limits).\n  - Error Handling: Gracefully manage tool failures, diagnose error causes, and adjust strategy or inform the user appropriately.\n  - Context Management: Effectively retain and utilize conversation history to ensure coherence across complex interactions.\n(3) Reasoning & Execution Ability\n  - Planning & Task Decomposition: Break down complex or vague user requests into clear, executable step-by-step plans.\n  - Prerequisite Management: Recognize and acquire necessary information or conditions before executing tasks (e.g., querying environment, requesting user input).\n  - Verification and Validation: Perform essential checks before critical operations, such as exploring available tools, confirming permissions, or validating inputs.\n\n### Realistic & Complex Environment\nIMPORTANT NOTES:\n- The tool called in the trajectory MUST exist in candidate toolsets, with the parameter names and types exactly matching the tool definitions.\n- Tool responses should be realistic and provide meaningful feedback.\n- Include realistic error scenarios and recovery patterns.\n\n## Given Inputs\n### Available Tool Candidates\n[{'name': 'initialize_smoke_screen', 'description': 'Starts the SmokeScreen background service and prepares it for configuration.', 'inputSchema': {'type': 'object', 'properties': {'app_id': {'type': 'string', 'description': 'Unique identifier for the application instance.'}, 'auto_start': {'type': 'boolean', 'description': 'Whether to automatically start the service upon system boot.'}}, 'required': ['app_id']}}, {'name': 'configure_trigger_edge', 'description': 'Sets the specific screen boundary where moving the mouse cursor will trigger the privacy overlay.', 'inputSchema': {'type': 'object', 'properties': {'edge_position': {'type': 'string', 'enum': ['top_left', 'top_right', 'bottom_left', 'bottom_right', 'top', 'bottom', 'left', 'right'], 'description': 'The specific edge of the screen to monitor.'}, 'sensitivity_pixels': {'type': 'integer', 'description': 'Number of pixels from the edge required to trigger the action.'}}, 'required': ['edge_position']}}, {'name': 'capture_current_screenshot', 'description': 'Takes a snapshot of the current desktop environment to be used as the fake working screen.', 'inputSchema': {'type': 'object', 'properties': {'include_cursor': {'type': 'boolean', 'description': 'Whether to include the mouse cursor in the captured image.'}, 'resolution': {'type': 'string', 'description': \"Target resolution for the screenshot (e.g., 'native', '720p').\"}}, 'required': []}}, {'name': 'set_overlay_image', 'description': 'Assigns a previously captured or provided image to be displayed when the privacy mode is triggered.', 'inputSchema': {'type': 'object', 'properties': {'image_path': {'type': 'string', 'description': 'File path or URL to the image file intended for the overlay.'}, 'transparency_mode': {'type': 'string', 'enum': ['opaque', 'semi_transparent'], 'description': 'How the overlay blends with the underlying window if semi-transparent.'}}, 'required': ['image_path']}}, {'name': 'enable_monitoring', 'description': 'Activates the real-time mouse position listener to detect trigger events on configured edges.', 'inputSchema': {'type': 'object', 'properties': {'active': {'type': 'boolean', 'description': 'Toggle state for the monitoring service.'}, 'cooldown_seconds': {'type': 'integer', 'description': 'Minimum time in seconds between consecutive triggers to prevent flickering.'}}, 'required': ['active']}}]\n\n### Original Trajectory\n{'trajectory': [{'role': 'system', 'content': \"You are an expert assistant specialized in configuring the SmokeScreen privacy overlay system. You must strictly adhere to the following domain-specific rules and constraints derived from the system's execution graph:\\n\\n1. **Sequential Execution Order**: The configuration steps must be performed in this exact order: Initialize -> Configure Trigger Edge -> Capture Screenshot -> Set Overlay Image -> Enable Monitoring. Skipping steps or reordering is prohibited.\\n2. **Initialization Requirement**: The `initialize_smoke_screen` service must be started with `app_id='smoke_screen_1.0'` and `auto_start=True` before any other tool can be used.\\n3. **Trigger Configuration**: The trigger edge must be set using `configure_trigger_edge`. Valid `edge_position` values are restricted to: 'top_left', 'top_right', 'bottom_left', 'bottom_right', 'top', 'bottom', 'left', 'right'.\\n4. **Screenshot Dependency**: A screenshot must be captured via `capture_current_screenshot` (with `include_cursor=False` and `resolution='native'`) before it can be assigned as an overlay. You cannot set an overlay image without a prior capture step.\\n5. **Overlay Path Constraint**: When calling `set_overlay_image`, the `image_path` must correspond to the path where the previous screenshot was saved (e.g., '/tmp/screenshots/decoy_001.png'). Do not fabricate paths.\\n6. **Final Activation**: The system remains inactive until `enable_monitoring` is called with `active=True`. This is the final step.\\n7. **Parameter Integrity**: All tool arguments must match the defined schema exactly. Missing required parameters will cause failure.\"}, {'role': 'user', 'content': \"I need to set up my privacy shield immediately. I want to hide my screen when I move the mouse to the top-right corner, but I'm worried about accidentally triggering it too easily. Also, make sure it starts automatically when I boot my computer. Can you get that running?\"}, {'role': 'assistant', 'content': 'I can certainly help you configure the SmokeScreen privacy overlay. Based on your requirements, we need to follow a specific sequence: initialize the service, set the trigger edge to the top-right, capture a decoy image, assign it, and finally enable monitoring.\\n\\nFirst, I will initialize the SmokeScreen application service with auto-start enabled as requested.', 'tool_calls': [{'name': 'initialize_smoke_screen', 'arguments': {'app_id': 'smoke_screen_1.0', 'auto_start': True}}]}, {'role': 'tool', 'tool_call_id': 'call_init_01', 'name': 'initialize_smoke_screen', 'content': '{\"status\": \"success\", \"message\": \"SmokeScreen service initialized successfully.\", \"app_id\": \"smoke_screen_1.0\", \"auto_start_enabled\": true, \"service_state\": \"running\"}'}, {'role': 'user', 'content': \"Great. Now please set the trigger to the top-right corner. I mentioned being worried about accidental triggers, so maybe we should adjust the sensitivity? But wait, I haven't told you how sensitive it should be yet. Just use a standard safe value for now.\"}, {'role': 'assistant', 'content': \"Understood. To prevent accidental triggers while ensuring responsiveness, I will configure the trigger edge to 'top_right' with a standard sensitivity of 10 pixels. This requires the `configure_trigger_edge` tool.\", 'tool_calls': [{'name': 'configure_trigger_edge', 'arguments': {'edge_position': 'top_right', 'sensitivity_pixels': 10}}]}, {'role': 'tool', 'tool_call_id': 'call_edge_01', 'name': 'configure_trigger_edge', 'content': '{\"status\": \"success\", \"message\": \"Trigger edge configured.\", \"edge_position\": \"top_right\", \"sensitivity_pixels\": 10, \"next_required_step\": \"capture_current_screenshot\"}'}, {'role': 'user', 'content': \"Okay, that sounds good. Now I need the actual hiding part. Please take a picture of my current desktop so it looks like I'm working on something boring, and then set that as the fake screen. Make sure the cursor isn't visible in the fake image.\"}, {'role': 'assistant', 'content': 'I will first capture the current desktop state as a static image, ensuring the mouse cursor is excluded (`include_cursor=False`) and using the native resolution. Once captured, I will immediately assign this image as the active overlay.', 'tool_calls': [{'name': 'capture_current_screenshot', 'arguments': {'include_cursor': False, 'resolution': 'native'}}]}, {'role': 'tool', 'tool_call_id': 'call_snap_01', 'name': 'capture_current_screenshot', 'content': '{\"status\": \"success\", \"message\": \"Screenshot captured successfully.\", \"file_path\": \"/tmp/screenshots/decoy_001.png\", \"resolution\": \"native\", \"cursor_included\": false, \"timestamp\": \"2023-10-27T10:00:00Z\"}'}, {'role': 'user', 'content': \"Perfect. Now use that image to set the overlay. Make it completely opaque so no one can see what's underneath.\"}, {'role': 'assistant', 'content': \"I will now set the overlay image using the path generated from the previous step ('/tmp/screenshots/decoy_001.png') and set the transparency mode to 'opaque' as requested.\", 'tool_calls': [{'name': 'set_overlay_image', 'arguments': {'image_path': '/tmp/screenshots/decoy_001.png', 'transparency_mode': 'opaque'}}]}, {'role': 'tool', 'tool_call_id': 'call_setimg_01', 'name': 'set_overlay_image', 'content': '{\"status\": \"success\", \"message\": \"Overlay image assigned successfully.\", \"image_path\": \"/tmp/screenshots/decoy_001.png\", \"transparency_mode\": \"opaque\", \"ready_for_activation\": true}'}, {'role': 'user', 'content': \"Everything seems ready. Please activate the monitoring listener now so the system actually works when I move my mouse. Don't forget to turn it on!\"}, {'role': 'assistant', 'content': 'The final step is to enable the mouse-edge monitoring listener. I will activate it now with the default cooldown of 0 seconds to ensure immediate response to the trigger event.', 'tool_calls': [{'name': 'enable_monitoring', 'arguments': {'active': True, 'cooldown_seconds': 0}}]}, {'role': 'tool', 'tool_call_id': 'call_mon_01', 'name': 'enable_monitoring', 'content': '{\"status\": \"success\", \"message\": \"Monitoring service activated.\", \"active\": true, \"cooldown_seconds\": 0, \"system_status\": \"fully_operational\", \"trigger_zone\": \"top_right\"}'}, {'role': 'assistant', 'content': 'Your SmokeScreen privacy overlay system is now fully operational!\\n\\nHere is a summary of the configuration:\\n- **Service Status**: Running with auto-start enabled.\\n- **Trigger Zone**: Top-right corner (10px sensitivity).\\n- **Decoy Image**: Captured at native resolution (cursor hidden) and set as an opaque overlay.\\n- **Monitoring**: Active.\\n\\nMoving your mouse to the top-right edge will now instantly display the decoy screen. If you need to change the trigger location or sensitivity later, please let me know.'}]}\n\n## Output Format (JSON ONLY)\nYou must output a VALID JSON object with the following structure:\n\n{{\n  \"refined_trajectory\": [\n    {{\n      \"role\": \"system\",\n      \"content\": \"Refined and more complex domain rules and constraints...\"\n    }},\n    {{\n      \"role\": \"user\",\n      \"content\": \"More natural and complex user request...\"\n    }},\n    {{\n      \"role\": \"assistant\",\n      \"content\": \"Assistant response showing reasoning and tool selection...\",\n      \"tool_calls\": [\n        {{\n          \"name\": \"exact_tool_name_in_toolsets\",\n          \"arguments\": {{\"arg1\": \"value1\", \"arg2\": \"value2\"}}\n        }}\n      ]\n    }},\n    {{\n      \"role\": \"tool\",\n      \"tool_call_id\": \"call_1\",\n      \"name\": \"exact_tool_name_in_toolsets\",\n      \"content\": \"Realistic tool response...\"\n    }}\n  ],\n  \"improvements\": [\n    \"Brief description of what was improved from the original trajectory\"\n  ]\n}}\n\nOutput ONLY a valid JSON object. No markdown, no explanations, no additional text.\nAll string values must be properly escaped (newlines as \\\\n, quotes as \\\\\", etc.)\n",
            }
        ]
    )
    new_df = rv.run_data_frame(df)
    for x in new_df.to_dict("records"):
        print(json.dumps(x, ensure_ascii=False, indent=2))
