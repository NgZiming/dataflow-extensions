import json
import pandas as pd
import os

from dataflow_extensions.operators.agentic.hard_cleaning_operator import (
    HardCleaningOperator,
)


def test_synthetic_cases():
    print("\n--- Running Synthetic Test Cases ---")
    operator = HardCleaningOperator()

    # Mock a trajectory with a mix of redundancies and probes
    test_messages = [
        {"role": "system", "content": "System prompt"},
        {
            "role": "assistant",
            "content": "Read file.",
            "tool_calls": [
                {
                    "name": "read",
                    "arguments": json.dumps(
                        {"path": "/root/.openclaw/agents/task-1/assets/test.md"}
                    ),
                }
            ],
        },
        {"role": "tool", "name": "read", "content": "Content 1"},
        {
            "role": "assistant",
            "content": "Read again.",
            "tool_calls": [
                {
                    "name": "read",
                    "arguments": json.dumps(
                        {"path": "/root/.openclaw/agents/task-1/assets/test.md"}
                    ),
                }
            ],
        },
        {"role": "tool", "name": "read", "content": "Content 1"},
        {
            "role": "assistant",
            "content": "Who am I?",
            "tool_calls": [
                {
                    "name": "read",
                    "arguments": json.dumps(
                        {"path": "/root/.openclaw/agents/task-1/assets/IDENTITY.md"}
                    ),
                }
            ],
        },
        {"role": "tool", "name": "read", "content": "ENOENT: File not found"},
        {
            "role": "assistant",
            "content": "Read home file.",
            "tool_calls": [
                {
                    "name": "read",
                    "arguments": json.dumps(
                        {"path": "~/.openclaw/agents/task-1/assets/home_test.md"}
                    ),
                }
            ],
        },
        {"role": "tool", "name": "read", "content": "Home Content"},
        {
            "role": "assistant",
            "content": "Check tool.",
            "tool_calls": [
                {
                    "name": "which",
                    "arguments": json.dumps({"tool": "git"}),
                },
            ],
        },
        {"role": "tool", "name": "which", "content": "/usr/bin/git"},
        {
            "role": "assistant",
            "content": "Check tool again.",
            "tool_calls": [
                {
                    "name": "which",
                    "arguments": json.dumps({"tool": "git"}),
                },
            ],
        },
        {"role": "tool", "name": "which", "content": "/usr/bin/git"},
        {
            "role": "assistant",
            "content": "List dir.",
            "tool_calls": [
                {
                    "name": "ls",
                    "arguments": json.dumps({"path": "."}),
                },
            ],
        },
        {"role": "tool", "name": "ls", "content": "file1.txt file2.txt"},
        {
            "role": "assistant",
            "content": "List dir again.",
            "tool_calls": [
                {
                    "name": "ls",
                    "arguments": json.dumps({"path": "."}),
                },
            ],
        },
        {"role": "tool", "name": "ls", "content": "file1.txt file2.txt"},
        {"role": "assistant", "content": "Finished.", "tool_calls": []},
    ]

    df = pd.DataFrame(
        [
            {
                "trajectory": {
                    "messages": test_messages,
                    "final_output": "",
                }
            }
        ]
    )
    result_df = operator.run_data_frame(df, "trajectory", "cleaned")
    cleaned = result_df.iloc[0]["cleaned"]["messages"]
    print(cleaned)

    # Expected:
    # 1. System
    # 2. Read1
    # 3. ToolRes1
    # 4. Read2 (Redundant - Dropped)
    # 5. ToolRes2 (Dropped)
    # 6. IdentityProbe (Dropped)
    # 7. ToolResProbe (Dropped)
    # 8. ReadHome
    # 9. ToolResHome
    # 10. Which1
    # 11. ToolResWhich1
    # 12. Which2 (Redundant - Dropped)
    # 13. ToolResWhich2 (Dropped)
    # 14. Ls1
    # 15. ToolResLs1
    # 16. Ls2 (Redundant - Dropped)
    # 17. ToolResLs2 (Dropped)
    # 18. Finished
    # Total: 1 + 1 + 1 + 1 + 1 + 1 + 1 + 1 + 1 = 9 messages
    assert len(cleaned) == 9, f"Expected 9 messages, got {len(cleaned)}"

    # Verify desensitization
    for msg in cleaned:
        if "tool_calls" in msg:
            for call in msg["tool_calls"]:
                args = json.loads(call["arguments"])
                path = args.get("path", "")
                assert "/root/.openclaw/" not in path, f"Path not desensitized: {path}"
                assert "~/.openclaw/" not in path, f"Path not desensitized: {path}"

    print("✅ Synthetic cases passed!")


def test_real_data():
    print("\n--- Running Real Data Verification ---")
    operator = HardCleaningOperator()
    data_path = "/home/SENSETIME/wuziming/.openclaw/workspace/remote-data/wuziming/seed-trajectory-execution/test/v0002/step_00000007/part_00000002.jsonl"

    if not os.path.exists(data_path):
        print(f"❌ Data file not found: {data_path}")
        return

    data = []
    with open(data_path, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                data.append(json.loads(line))

    if not data:
        print("❌ No data found in JSONL file.")
        return

    df = pd.DataFrame(data)
    # Determine input key based on first sample
    first_item = data[0]
    input_key = "trajectory"
    output_key = "cleaned_trajectory"

    result_df = operator.run_data_frame(df, input_key, output_key)

    success_count = 0
    total = len(result_df)

    f = open("test/resulst_test_hard_cleaning_data_mixed.jsonl", "w")
    for row in result_df.to_dict(orient="records"):
        row.pop(input_key, None)
        f.write(json.dumps(row[output_key], ensure_ascii=False) + "\n")
        cleaned = row[output_key]
        if cleaned is None:
            continue

        is_clean = True

        def check_recursive(obj):
            nonlocal is_clean
            if isinstance(obj, str):
                if "/root/.openclaw/agents/task-" in obj:
                    is_clean = False
                    print(obj)
            elif isinstance(obj, list):
                for item in obj:
                    check_recursive(item)
            elif isinstance(obj, dict):
                for v in obj.values():
                    check_recursive(v)

        check_recursive(cleaned)
        if is_clean:
            success_count += 1
    f.close()

    print(
        f"Verification Result: {success_count}/{total} trajectories fully desensitized."
    )
    assert (
        success_count == total
    ), f"❌ Failure: {total - success_count} samples still contain raw paths."


if __name__ == "__main__":
    test_synthetic_cases()
    test_real_data()
