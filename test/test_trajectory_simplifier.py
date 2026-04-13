"""
OpenClawTrajectorySimplifierOperator 测试

测试新的 TrajectoryDict 格式的简化效果。
"""

import json
import importlib.util
import sys
from pathlib import Path

import pandas as pd

# 直接加载本地模块文件，绕过已安装的包
test_dir = Path(__file__).parent  # test/
workspace = test_dir.parent  # dataflow-extensions/
module_path = (
    workspace
    / "dataflow_extensions"
    / "operators"
    / "agentic"
    / "openclaw_trajectory_simplifier.py"
)

spec = importlib.util.spec_from_file_location(
    "openclaw_trajectory_simplifier", module_path
)
module = importlib.util.module_from_spec(spec)
sys.modules["openclaw_trajectory_simplifier"] = module
spec.loader.exec_module(module)
OpenClawTrajectorySimplifierOperator = module.OpenClawTrajectorySimplifierOperator


def calculate_size(obj: object) -> int:
    """计算对象的 JSON 序列化大小（字节）。"""
    return len(json.dumps(obj, ensure_ascii=False).encode("utf-8"))


def estimate_tokens(text: str) -> int:
    """
    估算文本的 token 数量。

    估算规则：
    - 英文：1 token ≈ 4 字符
    - 中文：1 token ≈ 1.5 字符
    - 数字/符号：1 token ≈ 2 字符
    """
    if not text:
        return 0

    # 统计中英文字符数
    chinese_chars = sum(1 for c in text if "\u4e00" <= c <= "\u9fff")
    english_chars = sum(1 for c in text if c.isascii() and c.isalnum())
    other_chars = len(text) - chinese_chars - english_chars

    # 估算 tokens
    tokens = (
        chinese_chars / 1.5  # 中文 1.5 字符 ≈ 1 token
        + english_chars / 4  # 英文 4 字符 ≈ 1 token
        + other_chars / 2  # 其他 2 字符 ≈ 1 token
    )

    return int(tokens)


def count_tokens_in_trajectory(trajectory: dict) -> int:
    """计算整个轨迹 JSON 的 token 数（包括所有字段）。"""
    if not isinstance(trajectory, dict):
        return 0

    # 将整个 JSON 序列化为字符串
    json_str = json.dumps(trajectory, ensure_ascii=False)
    return estimate_tokens(json_str)


def test_basic_simplification():
    """测试基本的简化功能（新格式）"""
    # 创建测试数据（新 TrajectoryDict 格式）
    trajectory = {
        "task_id": "task-001",
        "task_description": "Read a file and summarize",
        "final_output": "Summary: This is a test file",
        "total_rounds": 3,
        "is_completed": True,
        "session_id": "abc123-def456",
        "messages": [
            {"round": 0, "role": "system", "content": "You are a helpful assistant."},
            {"round": 1, "role": "user", "content": "Read the file test.txt"},
            {
                "round": 1,
                "role": "assistant",
                "content": "让我读取文件",
                "thought": "用户要求读取文件，我需要使用 read 工具",
                "tool_calls": [
                    {
                        "id": "call-1",
                        "type": "function",
                        "function": {
                            "name": "read",
                            "arguments": {"path": "/workspace/test.txt"},
                        },
                    }
                ],
            },
            {
                "round": 2,
                "role": "assistant",
                "tool_results": [
                    {
                        "toolName": "read",
                        "toolCallId": "call-1",
                        "content": "这是文件内容",
                    }
                ],
            },
            {
                "round": 3,
                "role": "assistant",
                "content": "Summary: This is a test file",
            },
        ],
        "files_created": [],
        "errors": [],
    }

    operator = OpenClawTrajectorySimplifierOperator(
        remove_message_types=[
            "session",
            "model_change",
            "thinking_level_change",
            "custom",
        ],
        remove_fields=[
            "usage",
            "stopReason",
            "responseId",
            "api",
            "provider",
            "model",
            "timestamp",
            "cwd",
            "version",
        ],
        clean_thinking=False,  # 保留 thinking
        clean_approval_pending=True,
        keep_errors=True,
        remove_session_init_tools=True,
        compress_to_list=False,  # 返回 dict 格式
    )

    simplified = operator.filter_trajectory(trajectory)

    assert isinstance(simplified, dict)
    assert "messages" in simplified
    assert len(simplified["messages"]) > 0

    # 检查字段是否被移除
    for msg in simplified["messages"]:
        assert "usage" not in msg
        assert "stopReason" not in msg
        assert "responseId" not in msg

    print("✓ 基本简化测试通过")


def test_compress_to_list():
    """测试压缩为列表格式"""
    trajectory = {
        "task_id": "task-002",
        "task_description": "Test",
        "final_output": "done",
        "total_rounds": 2,
        "is_completed": True,
        "session_id": "session-xyz",
        "messages": [
            {
                "round": 1,
                "role": "user",
                "content": "hello",
                "id": "msg-1",
                "parentId": None,
            },
            {
                "round": 1,
                "role": "assistant",
                "content": "你好！",
                "thought": "思考过程",
                "id": "msg-2",
                "parentId": "msg-1",
            },
        ],
        "files_created": [],
        "errors": [],
    }

    operator = OpenClawTrajectorySimplifierOperator(
        compress_to_list=True,  # 压缩为列表
        clean_thinking=False,
        add_subagent_marker=False,
    )

    simplified = operator.filter_trajectory(trajectory)

    assert isinstance(simplified, list)
    assert len(simplified) > 0

    # 检查是否包含 ID 信息
    for item in simplified:
        assert isinstance(item, str)
        # 检查是否包含 [id:xxx, p:yyy] 格式
        assert "[id:" in item and ", p:" in item

    print("✓ 压缩为列表测试通过")


def test_remove_session_init_tools():
    """测试删除 Session 初始化工具调用"""
    trajectory = {
        "task_id": "task-003",
        "task_description": "Test",
        "final_output": "",
        "total_rounds": 2,
        "is_completed": False,
        "session_id": "session-abc",
        "messages": [
            {
                "round": 0,
                "role": "assistant",
                "tool_calls": [
                    {
                        "id": "init-1",
                        "type": "function",
                        "function": {
                            "name": "read",
                            "arguments": {"path": "/workspace/SOUL.md"},
                        },
                    },
                    {
                        "id": "init-2",
                        "type": "function",
                        "function": {
                            "name": "read",
                            "arguments": {"path": "/workspace/USER.md"},
                        },
                    },
                ],
            },
            {"round": 1, "role": "user", "content": "开始任务"},
            {
                "round": 1,
                "role": "assistant",
                "tool_calls": [
                    {
                        "id": "task-1",
                        "type": "function",
                        "function": {
                            "name": "read",
                            "arguments": {"path": "/workspace/data.txt"},
                        },
                    }
                ],
            },
        ],
        "files_created": [],
        "errors": [],
    }

    operator = OpenClawTrajectorySimplifierOperator(
        remove_session_init_tools=True,
        compress_to_list=False,
    )

    simplified = operator.filter_trajectory(trajectory)

    # 统计 tool_calls 数量
    total_tool_calls = 0
    for msg in simplified["messages"]:
        if "tool_calls" in msg:
            total_tool_calls += len(msg["tool_calls"])

    # 应该只保留 1 个非 session 初始化的 tool_call
    assert total_tool_calls == 1

    print("✓ 删除 Session 初始化工具测试通过")


def test_clean_approval_pending():
    """测试清理 approval-pending 状态"""
    trajectory = {
        "task_id": "task-004",
        "task_description": "Test",
        "final_output": "",
        "total_rounds": 2,
        "is_completed": False,
        "session_id": "session-def",
        "messages": [
            {"round": 1, "role": "user", "content": "执行危险命令"},
            {
                "round": 1,
                "role": "assistant",
                "content": "需要确认：/approve 来继续",
                "approval_pending": True,
            },
            {"round": 2, "role": "user", "content": "已批准"},
        ],
        "files_created": [],
        "errors": [],
    }

    operator = OpenClawTrajectorySimplifierOperator(
        clean_approval_pending=True,
        compress_to_list=False,
    )

    simplified = operator.filter_trajectory(trajectory)

    # 检查是否移除了 approval-pending 消息
    for msg in simplified["messages"]:
        content = msg.get("content", "")
        assert "/approve" not in str(content)

    print("✓ 清理 approval-pending 测试通过")


def test_tool_result_format():
    """测试 toolResult 格式的处理"""
    trajectory = {
        "task_id": "task-005",
        "task_description": "Test",
        "final_output": "",
        "total_rounds": 1,
        "is_completed": False,
        "session_id": "session-ghi",
        "messages": [
            {
                "round": 1,
                "role": "toolResult",
                "toolName": "read",
                "toolCallId": "call-123",
                "content": "文件内容",
                "id": "result-1",
                "parentId": "call-1",
            },
        ],
        "files_created": [],
        "errors": [],
    }

    operator = OpenClawTrajectorySimplifierOperator(
        compress_to_list=True,
    )

    simplified = operator.filter_trajectory(trajectory)

    assert isinstance(simplified, list)
    assert len(simplified) > 0

    # 检查 toolResult 是否被正确格式化
    result_str = simplified[0]
    assert "toolResult" in result_str.lower() or "Result from" in result_str
    assert "read" in result_str

    print("✓ ToolResult 格式测试通过")


def test_empty_trajectory():
    """测试空轨迹"""
    trajectory = {
        "task_id": "task-006",
        "task_description": "Empty",
        "final_output": "",
        "total_rounds": 0,
        "is_completed": False,
        "session_id": "session-jkl",
        "messages": [],
        "files_created": [],
        "errors": [],
    }

    operator = OpenClawTrajectorySimplifierOperator(
        compress_to_list=True,
    )

    simplified = operator.filter_trajectory(trajectory)

    assert isinstance(simplified, list)
    # 空轨迹应该返回空列表或只包含元数据

    print("✓ 空轨迹测试通过")


def test_with_errors():
    """测试包含错误的轨迹"""
    trajectory = {
        "task_id": "task-007",
        "task_description": "Test with errors",
        "final_output": "partial",
        "total_rounds": 2,
        "is_completed": False,
        "session_id": "session-mno",
        "messages": [
            {"round": 1, "role": "user", "content": "test"},
        ],
        "files_created": [],
        "errors": ["Error 1: File not found", "Error 2: Permission denied"],
    }

    operator = OpenClawTrajectorySimplifierOperator(
        keep_errors=True,
        compress_to_list=True,
    )

    simplified = operator.filter_trajectory(trajectory)

    assert isinstance(simplified, list)
    # 错误信息应该被包含

    print("✓ 包含错误的轨迹测试通过")


def run_all_tests():
    """运行所有测试"""
    print("=" * 60)
    print("OpenClawTrajectorySimplifierOperator 测试")
    print("=" * 60)
    print()

    tests = [
        test_basic_simplification,
        test_compress_to_list,
        test_remove_session_init_tools,
        test_clean_approval_pending,
        test_tool_result_format,
        test_empty_trajectory,
        test_with_errors,
    ]

    passed = 0
    failed = 0

    for test in tests:
        try:
            test()
            passed += 1
        except Exception as e:
            print(f"✗ {test.__name__} 失败：{e}")
            failed += 1

    print()
    print("=" * 60)
    print(f"测试完成：{passed} 通过，{failed} 失败")
    print("=" * 60)


if __name__ == "__main__":
    run_all_tests()
