"""
TrajectoryRuleValidator 单元测试

测试覆盖：
1. 工具定义验证（必需字段、名称格式、唯一性、schema 格式）
2. 工具调用验证（工具名存在、必需参数、未知参数、参数类型）
3. 对话格式验证（第一条消息必须是 system、turn order）
4. 完整流程测试（使用真实数据）
"""

import json
import pytest
import pandas as pd
from unittest.mock import Mock

from dataflow_extensions.operators.agentic.trajectory_validator import (
    TrajectoryRuleValidator,
)


# ============================================================================
# 测试数据
# ============================================================================

# 参考数据中的 candidate_tools
VALID_TOOLS = [
    {
        "name": "initialize_smoke_screen",
        "description": "Starts the SmokeScreen background service and prepares it for configuration.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "app_id": {"type": "string", "description": "Unique identifier for the application instance."},
                "auto_start": {"type": "boolean", "description": "Whether to automatically start the service upon system boot."},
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
                    "enum": ["top_left", "top_right", "bottom_left", "bottom_right", "top", "bottom", "left", "right"],
                    "description": "The specific edge of the screen to monitor.",
                },
                "sensitivity_pixels": {"type": "integer", "description": "Number of pixels from the edge required to trigger the action."},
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
                "include_cursor": {"type": "boolean", "description": "Whether to include the mouse cursor in the captured image."},
                "resolution": {"type": "string", "description": "Target resolution for the screenshot (e.g., 'native', '720p')."},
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
                "image_path": {"type": "string", "description": "File path or URL to the image file intended for the overlay."},
                "transparency_mode": {"type": "string", "enum": ["opaque", "semi_transparent"], "description": "How the overlay blends with the underlying window if semi-transparent."},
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
                "active": {"type": "boolean", "description": "Toggle state for the monitoring service."},
                "cooldown_seconds": {"type": "integer", "description": "Minimum time in seconds between consecutive triggers to prevent flickering."},
            },
            "required": ["active"],
        },
    },
]

# 参考数据中的 refined_trajectory（简化版，只包含关键消息）
VALID_TRAJECTORY = [
    {
        "role": "system",
        "content": "You are an expert system administrator for 'SmokeScreen', a privacy overlay utility."
    },
    {
        "role": "user",
        "content": "Hey, I need to get this privacy shield running ASAP."
    },
    {
        "role": "assistant",
        "content": "I will initialize the SmokeScreen service.",
        "tool_calls": [
            {
                "name": "initialize_smoke_screen",
                "arguments": {"app_id": "smoke_screen_prod", "auto_start": True}
            }
        ]
    },
    {
        "role": "tool",
        "tool_call_id": "call_init_01",
        "name": "initialize_smoke_screen",
        "content": '{"status": "success", "app_id": "smoke_screen_prod"}'
    },
    {
        "role": "assistant",
        "content": "Configuration complete."
    },
]


# ============================================================================
# Mock Storage 类
# ============================================================================

class MockStorage:
    """Mock DataFlowStorage 用于测试。"""
    
    def __init__(self, data: pd.DataFrame = None):
        self._data = data if data is not None else pd.DataFrame()
        self._cache: dict = {}
    
    def read(self, key: str = "dataframe"):
        """读取数据。"""
        return self._cache.get(key, self._data)
    
    def write(self, data, key: str = "dataframe"):
        """写入数据。"""
        self._cache[key] = data
        self._data = data
    
    def step(self):
        """返回自身作为 step。"""
        return self


# ============================================================================
# 测试类
# ============================================================================

class TestTrajectoryRuleValidatorInit:
    """测试 TrajectoryRuleValidator 初始化。"""
    
    def test_default_initialization(self):
        """测试默认初始化。"""
        validator = TrajectoryRuleValidator()
        
        assert validator.tool_required_fields == ["name", "description", "inputSchema"]
        assert validator.schema_required_fields == ["type", "properties", "required"]
        assert validator.unique_names is True
        assert validator.validate_tool_names is True
        assert validator.validate_required_params is True
        assert validator.first_message_must_be_system is True
        assert validator.validate_turn_order is True
    
    def test_custom_tool_definition_rules(self):
        """测试自定义工具定义规则。"""
        rules = {
            "required_fields": ["name", "description"],
            "unique_names": False,
            "name_pattern": "^[a-zA-Z][a-zA-Z0-9]*$",
        }
        validator = TrajectoryRuleValidator(tool_definition_rules=rules)
        
        assert validator.tool_required_fields == ["name", "description"]
        assert validator.unique_names is False
    
    def test_custom_format_rules(self):
        """测试自定义格式规则。"""
        rules = {
            "first_message_must_be_system": False,
            "validate_turn_order": False,
        }
        validator = TrajectoryRuleValidator(format_rules=rules)
        
        assert validator.first_message_must_be_system is False
        assert validator.validate_turn_order is False


class TestToolDefinitionValidation:
    """测试工具定义验证。"""
    
    def test_valid_tool_definitions(self):
        """测试有效的工具定义。"""
        validator = TrajectoryRuleValidator()
        errors = []
        
        result = validator._validate_tool_definitions(VALID_TOOLS, errors)
        
        assert result is True
        assert len(errors) == 0
    
    def test_missing_required_field(self):
        """测试缺少必需字段。"""
        validator = TrajectoryRuleValidator()
        invalid_tools = [
            {"name": "test_tool", "description": "A test tool"}  # 缺少 inputSchema
        ]
        errors = []
        
        result = validator._validate_tool_definitions(invalid_tools, errors)
        
        assert result is False
        assert len(errors) == 1
        assert "missing required field: inputSchema" in errors[0]["message"]
    
    def test_invalid_tool_name_pattern(self):
        """测试无效的工具名格式。"""
        validator = TrajectoryRuleValidator()
        invalid_tools = [
            {
                "name": "Invalid_Name",  # 大写字母，不符合 ^[a-z][a-z0-9_]*$
                "description": "A test tool",
                "inputSchema": {"type": "object", "properties": {}, "required": []}
            }
        ]
        errors = []
        
        result = validator._validate_tool_definitions(invalid_tools, errors)
        
        assert result is False
        assert any("does not match valid pattern" in e["message"] for e in errors)
    
    def test_duplicate_tool_names(self):
        """测试重复的工具名。"""
        validator = TrajectoryRuleValidator()
        invalid_tools = [
            {
                "name": "test_tool",
                "description": "First tool",
                "inputSchema": {"type": "object", "properties": {}, "required": []}
            },
            {
                "name": "test_tool",  # 重复
                "description": "Second tool",
                "inputSchema": {"type": "object", "properties": {}, "required": []}
            }
        ]
        errors = []
        
        result = validator._validate_tool_definitions(invalid_tools, errors)
        
        assert result is False
        assert any("Duplicate tool name" in e["message"] for e in errors)
    
    def test_invalid_parameter_type(self):
        """测试无效的参数类型。"""
        validator = TrajectoryRuleValidator()
        invalid_tools = [
            {
                "name": "test_tool",
                "description": "A test tool",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "param1": {"type": "invalid_type", "description": "Invalid type"}
                    },
                    "required": []
                }
            }
        ]
        errors = []
        
        result = validator._validate_tool_definitions(invalid_tools, errors)
        
        assert result is False
        assert any("Invalid parameter type" in e["message"] for e in errors)


class TestToolCallValidation:
    """测试工具调用验证。"""
    
    def test_valid_tool_calls(self):
        """测试有效的工具调用。"""
        validator = TrajectoryRuleValidator()
        tool_set = {t["name"] for t in VALID_TOOLS}
        tool_schemas = {t["name"]: t for t in VALID_TOOLS}
        errors = []
        
        result = validator._validate_tool_calls(VALID_TRAJECTORY, tool_set, tool_schemas, errors)
        
        assert result is True
        assert len(errors) == 0
    
    def test_unknown_tool_name(self):
        """测试未知的工具名。"""
        validator = TrajectoryRuleValidator()
        tool_set = {t["name"] for t in VALID_TOOLS}
        tool_schemas = {t["name"]: t for t in VALID_TOOLS}
        
        invalid_trajectory = [
            {
                "role": "assistant",
                "tool_calls": [
                    {"name": "non_existent_tool", "arguments": {}}
                ]
            }
        ]
        errors = []
        
        result = validator._validate_tool_calls(invalid_trajectory, tool_set, tool_schemas, errors)
        
        assert result is False
        assert any("not found in toolset" in e["message"] for e in errors)
    
    def test_missing_required_params(self):
        """测试缺少必需参数。"""
        validator = TrajectoryRuleValidator()
        tool_set = {t["name"] for t in VALID_TOOLS}
        tool_schemas = {t["name"]: t for t in VALID_TOOLS}
        
        invalid_trajectory = [
            {
                "role": "assistant",
                "tool_calls": [
                    {"name": "initialize_smoke_screen", "arguments": {}}  # 缺少 app_id
                ]
            }
        ]
        errors = []
        
        result = validator._validate_tool_calls(invalid_trajectory, tool_set, tool_schemas, errors)
        
        assert result is False
        assert any("Missing required parameters" in e["message"] for e in errors)
    
    def test_unknown_params(self):
        """测试未知参数。"""
        validator = TrajectoryRuleValidator()
        tool_set = {t["name"] for t in VALID_TOOLS}
        tool_schemas = {t["name"]: t for t in VALID_TOOLS}
        
        invalid_trajectory = [
            {
                "role": "assistant",
                "tool_calls": [
                    {
                        "name": "initialize_smoke_screen",
                        "arguments": {"app_id": "test", "unknown_param": "value"}
                    }
                ]
            }
        ]
        errors = []
        
        result = validator._validate_tool_calls(invalid_trajectory, tool_set, tool_schemas, errors)
        
        assert result is False
        assert any("Unknown parameters" in e["message"] for e in errors)
    
    def test_type_mismatch(self):
        """测试参数类型不匹配。"""
        validator = TrajectoryRuleValidator()
        tool_set = {t["name"] for t in VALID_TOOLS}
        tool_schemas = {t["name"]: t for t in VALID_TOOLS}
        
        invalid_trajectory = [
            {
                "role": "assistant",
                "tool_calls": [
                    {
                        "name": "initialize_smoke_screen",
                        "arguments": {"app_id": 123}  # 应该是 string，但传了 integer
                    }
                ]
            }
        ]
        errors = []
        
        result = validator._validate_tool_calls(invalid_trajectory, tool_set, tool_schemas, errors)
        
        assert result is False
        assert any("type mismatch" in e["message"] for e in errors)


class TestDialogueFormatValidation:
    """测试对话格式验证。"""
    
    def test_valid_format(self):
        """测试有效的对话格式。"""
        validator = TrajectoryRuleValidator()
        errors = []
        
        result = validator._validate_dialogue_format(VALID_TRAJECTORY, errors)
        
        assert result is True
        assert len(errors) == 0
    
    def test_first_message_not_system(self):
        """测试第一条消息不是 system。"""
        validator = TrajectoryRuleValidator()
        invalid_trajectory = [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi"}
        ]
        errors = []
        
        result = validator._validate_dialogue_format(invalid_trajectory, errors)
        
        assert result is False
        assert any("First message must be from 'system'" in e["message"] for e in errors)
    
    def test_invalid_transition_tool_to_user(self):
        """测试无效转场：tool -> user。"""
        validator = TrajectoryRuleValidator()
        invalid_trajectory = [
            {"role": "system", "content": "Rules"},
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "tool_calls": [{"name": "test", "arguments": {}}]},
            {"role": "tool", "content": "Result"},
            {"role": "user", "content": "Next"}  # tool -> user 是无效的
        ]
        errors = []
        
        result = validator._validate_dialogue_format(invalid_trajectory, errors)
        
        assert result is False
        assert any("Invalid transition: tool -> user" in e["message"] for e in errors)
    
    def test_empty_trajectory(self):
        """测试空轨迹。"""
        validator = TrajectoryRuleValidator()
        errors = []
        
        result = validator._validate_dialogue_format([], errors)
        
        assert result is False
        assert any("Empty trajectory" in e["message"] for e in errors)


class TestFullValidationFlow:
    """测试完整验证流程。"""
    
    def test_valid_trajectory_full_flow(self):
        """测试有效轨迹的完整流程。"""
        validator = TrajectoryRuleValidator()
        
        # 创建测试数据
        data = pd.DataFrame([{
            "warc_record_id": "test_001",
            "candidate_tools": VALID_TOOLS,
            "refined_trajectory": VALID_TRAJECTORY,
        }])
        
        storage = MockStorage(data)
        
        # 运行验证
        result = validator.run(
            storage=storage,
            input_candidate_tools_key="candidate_tools",
            input_trajectory_key="refined_trajectory",
            output_key="validation_result"
        )
        
        # 检查输出
        output_df = storage.read("dataframe")
        assert len(output_df) == 1  # 有效轨迹应该被保留
        
        output = output_df.iloc[0]["validation_result"]
        assert output["is_valid"] is True
        assert output["tools_validated"] is True
        assert output["tool_calls_validated"] is True
        assert output["format_validated"] is True
    
    def test_invalid_trajectory_filtered(self):
        """测试无效轨迹被过滤。"""
        validator = TrajectoryRuleValidator()
        
        # 创建包含无效轨迹的数据
        invalid_trajectory = [
            {"role": "user", "content": "Hello"},  # 第一条不是 system
            {"role": "assistant", "tool_calls": [{"name": "non_existent", "arguments": {}}]}
        ]
        
        data = pd.DataFrame([
            {
                "warc_record_id": "valid_001",
                "candidate_tools": VALID_TOOLS,
                "refined_trajectory": VALID_TRAJECTORY,
            },
            {
                "warc_record_id": "invalid_001",
                "candidate_tools": VALID_TOOLS,
                "refined_trajectory": invalid_trajectory,
            }
        ])
        
        storage = MockStorage(data)
        
        # 运行验证
        validator.run(
            storage=storage,
            input_candidate_tools_key="candidate_tools",
            input_trajectory_key="refined_trajectory",
            output_key="validation_result"
        )
        
        # 检查输出 - 只有有效轨迹被保留
        output_df = storage.read("dataframe")
        assert len(output_df) == 1
        assert output_df.iloc[0]["warc_record_id"] == "valid_001"
    
    def test_trajectory_with_error_details(self):
        """测试包含错误细节的输出。"""
        validator = TrajectoryRuleValidator(output_config={"include_error_details": True})
        
        invalid_trajectory = [
            {
                "role": "assistant",
                "tool_calls": [
                    {"name": "non_existent_tool", "arguments": {"unknown_param": "value"}}
                ]
            }
        ]
        
        data = pd.DataFrame([{
            "warc_record_id": "test_001",
            "candidate_tools": VALID_TOOLS,
            "refined_trajectory": invalid_trajectory,
        }])
        
        storage = MockStorage(data)
        
        validator.run(
            storage=storage,
            input_candidate_tools_key="candidate_tools",
            input_trajectory_key="refined_trajectory",
            output_key="validation_result"
        )
        
        output_df = storage.read("dataframe")
        # 无效轨迹被过滤，所以 DataFrame 为空
        assert len(output_df) == 0


class TestSmokeScreenReferenceData:
    """使用用户提供的参考数据进行测试。"""
    
    def test_full_reference_data(self):
        """测试完整的参考数据。"""
        validator = TrajectoryRuleValidator(
            tool_definition_rules={
                "required_fields": ["name", "description", "inputSchema"],
                "schema_required_fields": ["type", "properties", "required"],
                "name_pattern": "^[a-z][a-z0-9_]*$",
                "unique_names": True,
            },
            tool_call_rules={
                "validate_tool_names": True,
                "validate_required_params": True,
                "validate_param_types": True,
                "reject_unknown_params": True,
            },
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
            output_config={
                "include_error_details": True,
                "include_suggestions": False,
            }
        )
        
        # 参考数据中的 refined_trajectory
        reference_trajectory = [
            {"role": "system", "content": "You are an expert system administrator for 'SmokeScreen'..."},
            {"role": "user", "content": "Hey, I need to get this privacy shield running ASAP..."},
            {
                "role": "assistant",
                "content": "I understand your urgency...",
                "tool_calls": [{"name": "initialize_smoke_screen", "arguments": {"app_id": "smoke_screen_prod", "auto_start": True}}]
            },
            {"role": "tool", "tool_call_id": "call_init_01", "name": "initialize_smoke_screen", "content": '{"status": "success"}'},
            {"role": "user", "content": "Yeah, 35 pixels sounds perfect..."},
            {
                "role": "assistant",
                "content": "Perfect. Now I will configure...",
                "tool_calls": [{"name": "configure_trigger_edge", "arguments": {"edge_position": "top_right", "sensitivity_pixels": 35}}]
            },
            {"role": "tool", "tool_call_id": "call_edge_01", "name": "configure_trigger_edge", "content": '{"status": "success"}'},
            {
                "role": "assistant",
                "content": "The trigger is set...",
                "tool_calls": [{"name": "capture_current_screenshot", "arguments": {"include_cursor": True, "resolution": "native"}}]
            },
            {"role": "tool", "tool_call_id": "call_snap_01", "name": "capture_current_screenshot", "content": '{"status": "success", "file_path": "/tmp/screenshots/decoy_20231027_1045.png"}'},
            {"role": "user", "content": "Great. Now set that as the overlay..."},
            {
                "role": "assistant",
                "content": "Understood...",
                "tool_calls": [{"name": "set_overlay_image", "arguments": {"image_path": "/tmp/screenshots/decoy_20231027_1045.png", "transparency_mode": "semi_transparent"}}]
            },
            {"role": "tool", "tool_call_id": "call_setimg_01", "name": "set_overlay_image", "content": '{"status": "success"}'},
            {"role": "user", "content": "Okay, last step. Turn it on..."},
            {
                "role": "assistant",
                "content": "Good point...",
                "tool_calls": [{"name": "enable_monitoring", "arguments": {"active": True, "cooldown_seconds": 5}}]
            },
            {"role": "tool", "tool_call_id": "call_mon_01", "name": "enable_monitoring", "content": '{"status": "success"}'},
            {"role": "assistant", "content": "Your SmokeScreen privacy overlay is now fully operational..."}
        ]
        
        data = pd.DataFrame([{
            "warc_record_id": "a9239787-973f-4e38-9700-9860fd866f1c_0",
            "candidate_tools": VALID_TOOLS,
            "refined_trajectory": reference_trajectory,
        }])
        
        storage = MockStorage(data)
        
        result = validator.run(
            storage=storage,
            input_candidate_tools_key="candidate_tools",
            input_trajectory_key="refined_trajectory",
            output_key="validation_result"
        )
        
        output_df = storage.read("dataframe")
        
        # 验证轨迹应该是有效的
        assert len(output_df) == 1
        output = output_df.iloc[0]["validation_result"]
        assert output["is_valid"] is True
        assert output["tools_validated"] is True
        assert output["tool_calls_validated"] is True
        assert output["format_validated"] is True


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
