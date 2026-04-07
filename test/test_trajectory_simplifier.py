"""
OpenClawTrajectorySimplifierOperator 测试

测试从 part_00000006.jsonl 抽取的数据，验证简化效果。
"""

import json
import importlib.util
import sys
from pathlib import Path

import pandas as pd

# 直接加载本地模块文件，绕过已安装的包
test_dir = Path(__file__).parent  # test/
workspace = test_dir.parent  # dataflow-extensions/
module_path = workspace / "dataflow_extensions" / "operators" / "agentic" / "openclaw_trajectory_simplifier.py"

spec = importlib.util.spec_from_file_location("openclaw_trajectory_simplifier", module_path)
module = importlib.util.module_from_spec(spec)
sys.modules["openclaw_trajectory_simplifier"] = module
spec.loader.exec_module(module)
OpenClawTrajectorySimplifierOperator = module.OpenClawTrajectorySimplifierOperator


def load_sample_data(jsonl_path: str, num_rows: int = 10) -> list[dict]:
    """从 JSONL 文件加载样本数据。"""
    data = []
    with open(jsonl_path, "r", encoding="utf-8") as f:
        for i, line in enumerate(f):
            if i >= num_rows:
                break
            if line.strip():
                data.append(json.loads(line))
    return data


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
        chinese_chars / 1.5 +  # 中文 1.5 字符 ≈ 1 token
        english_chars / 4 +    # 英文 4 字符 ≈ 1 token
        other_chars / 2        # 其他 2 字符 ≈ 1 token
    )

    return int(tokens)


def count_tokens_in_trajectory(trajectory: dict) -> int:
    """计算整个轨迹 JSON 的 token 数（包括所有字段）。"""
    if not isinstance(trajectory, dict):
        return 0
    
    # 将整个 JSON 序列化为字符串
    json_str = json.dumps(trajectory, ensure_ascii=False)
    return estimate_tokens(json_str)


def test_trajectory_simplifier():
    """测试 OpenClawTrajectorySimplifierOperator 的简化效果。"""
    # 路径配置
    workspace = Path(__file__).parent.parent.parent
    # 优先检查 workspace 下的文件，如果没有则使用原始路径
    jsonl_path = workspace / "part_00000006.jsonl"
    if not jsonl_path.exists():
        jsonl_path = workspace.parent / "models" / "part_00000006.jsonl"

    if not jsonl_path.exists():
        print(f"错误：测试数据文件不存在：{jsonl_path}")
        return

    print("=" * 60)
    print("OpenClawTrajectorySimplifierOperator 测试")
    print("=" * 60)
    print(f"\n测试数据：{jsonl_path}")
    print()

    # 加载样本数据
    sample_data = load_sample_data(str(jsonl_path), num_rows=10000)
    print(f"加载样本数：{len(sample_data)}")
    print()

    # 计算原始数据统计
    original_stats = {
        "total_messages": 0,
        "total_size_bytes": 0,
        "total_tokens": 0,
        "tool_calls": 0,
        "thinking_items": 0,
    }

    for item in sample_data:
        trajectory = item.get("trajectory", {})
        messages = trajectory.get("messages", [])
        original_stats["total_messages"] += len(messages)
        original_stats["total_size_bytes"] += calculate_size(trajectory)
        original_stats["total_tokens"] += count_tokens_in_trajectory(trajectory)

        # 统计 toolCall 和 thinking
        for msg in messages:
            if msg.get("type") == "message":
                inner = msg.get("message", {})
                content = inner.get("content", [])
                for c in content:
                    if isinstance(c, dict):
                        if c.get("type") == "toolCall":
                            original_stats["tool_calls"] += 1
                        if c.get("type") == "thinking":
                            original_stats["thinking_items"] += 1

    print("=== 原始数据统计 ===")
    print(f"总消息数：{original_stats['total_messages']:,}")
    print(f"总大小：{original_stats['total_size_bytes']:,} 字节 ({original_stats['total_size_bytes'] / 1024:.2f} KB)")
    print(f"预估 Tokens: {original_stats['total_tokens']:,}")
    print(f"ToolCall 数量：{original_stats['tool_calls']:,}")
    print(f"Thinking 项数：{original_stats['thinking_items']:,}")
    print()

    # 创建 Operator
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
            "parentId",
            "id",
            "cwd",
            "version",
        ],
        clean_thinking=True,
        clean_approval_pending=True,
        keep_errors=True,
        remove_session_init_tools=True,
    )

    # 直接使用 filter_trajectory 处理每条数据
    simplified_data = []
    for item in sample_data:
        trajectory = item.get("trajectory", {})
        simplified_trajectory = operator.filter_trajectory(trajectory)
        simplified_data.append({
            "original": item,
            "simplified_trajectory": simplified_trajectory
        })

    # 计算简化后统计
    simplified_stats = {
        "total_messages": 0,
        "total_size_bytes": 0,
        "total_tokens": 0,
        "tool_calls": 0,
        "thinking_items": 0,
    }

    for item_data in simplified_data:
        simp_traj = item_data["simplified_trajectory"]
        if isinstance(simp_traj, dict):
            messages = simp_traj.get("messages", [])
            simplified_stats["total_messages"] += len(messages)
            simplified_stats["total_size_bytes"] += calculate_size(simp_traj)
            simplified_stats["total_tokens"] += count_tokens_in_trajectory(simp_traj)

            for msg in messages:
                if msg.get("type") == "message":
                    inner = msg.get("message", {})
                    content = inner.get("content", [])
                    for c in content:
                        if isinstance(c, dict):
                            if c.get("type") == "toolCall":
                                simplified_stats["tool_calls"] += 1
                            if c.get("type") == "thinking":
                                simplified_stats["thinking_items"] += 1

    print("=== 简化后数据统计 ===")
    print(f"总消息数：{simplified_stats['total_messages']:,}")
    print(f"总大小：{simplified_stats['total_size_bytes']:,} 字节 ({simplified_stats['total_size_bytes'] / 1024:.2f} KB)")
    print(f"预估 Tokens: {simplified_stats['total_tokens']:,}")
    print(f"ToolCall 数量：{simplified_stats['tool_calls']:,}")
    print(f"Thinking 项数：{simplified_stats['thinking_items']:,}")
    print()

    # 计算减少量
    print("=== 简化效果 ===")

    msg_reduction = original_stats["total_messages"] - simplified_stats["total_messages"]
    msg_reduction_pct = (msg_reduction / original_stats["total_messages"]) * 100 if original_stats["total_messages"] > 0 else 0

    size_reduction = original_stats["total_size_bytes"] - simplified_stats["total_size_bytes"]
    size_reduction_pct = (size_reduction / original_stats["total_size_bytes"]) * 100 if original_stats["total_size_bytes"] > 0 else 0

    token_reduction = original_stats["total_tokens"] - simplified_stats["total_tokens"]
    token_reduction_pct = (token_reduction / original_stats["total_tokens"]) * 100 if original_stats["total_tokens"] > 0 else 0

    print(f"消息数减少：{msg_reduction:,} ({msg_reduction_pct:.2f}%)")
    print(f"数据大小减少：{size_reduction:,} 字节 ({size_reduction_pct:.2f}%)")
    print(f"  - 原始：{original_stats['total_size_bytes'] / 1024:.2f} KB")
    print(f"  - 简化：{simplified_stats['total_size_bytes'] / 1024:.2f} KB")
    print(f"Tokens 减少：{token_reduction:,} ({token_reduction_pct:.2f}%)")
    print(f"  - 原始：{original_stats['total_tokens']:,} tokens")
    print(f"  - 简化：{simplified_stats['total_tokens']:,} tokens")
    print()

    # 逐条展示
    print("=== 逐条简化效果 ===")
    print(f"{'序号':<6} {'原始消息':<12} {'简化后':<12} {'减少':<10} {'原始 Tokens':<15} {'简化后':<15}")
    print("-" * 75)

    for i, item_data in enumerate(simplified_data):
        orig = item_data["original"]
        simp_traj = item_data["simplified_trajectory"]
        orig_traj = orig.get("trajectory", {})
        orig_msgs = len(orig_traj.get("messages", []))
        simp_msgs = len(simp_traj.get("messages", [])) if isinstance(simp_traj, dict) else 0

        orig_tokens = count_tokens_in_trajectory(orig_traj)
        simp_tokens = count_tokens_in_trajectory(simp_traj) if isinstance(simp_traj, dict) else 0

        msg_diff = orig_msgs - simp_msgs
        token_diff = orig_tokens - simp_tokens

        print(f"{i+1:<6} {orig_msgs:<12} {simp_msgs:<12} {msg_diff:<10} {orig_tokens:<15} {simp_tokens:<15}")

    print()
    print("=" * 60)
    print("测试完成")
    print("=" * 60)


if __name__ == "__main__":
    test_trajectory_simplifier()
