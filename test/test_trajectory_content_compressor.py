import pytest
import pandas as pd
from dataflow_extensions.operators.agentic.trajectory_content_compressor import (
    TrajectoryContentCompressor,
)


@pytest.fixture
def compressor():
    # 使用较小的阈值以便于测试
    config = {"max_content_len": 20, "keep_len": 5}
    return TrajectoryContentCompressor(config)


def test_compress_text_short(compressor):
    # 短于阈值，不应压缩
    text = "Hello world"
    result = compressor._compress_text(text)
    assert result == text


def test_compress_text_long(compressor):
    # 长于阈值，应执行头尾保留压缩
    text = "This is a very long string that definitely exceeds the twenty characters threshold"
    result = compressor._compress_text(text)

    assert "This " in result  # Head
    assert "shold" in result  # Tail
    assert "[Content truncated for refinement" in result
    assert len(result) < len(text)


def test_compress_message_fields(compressor):
    # 测试各种字段的压缩
    msg = {
        "content": "Short content",
        "reasoning_content": "This is a very long reasoning content that should be truncated",
        "tool_calls": [
            {
                "function": {
                    "name": "test_tool",
                    "arguments": "This is a very long argument string that should be truncated",
                }
            }
        ],
    }

    compressed = compressor._compress_message(msg)

    # content 应该保持原样
    assert compressed["content"] == "Short content"
    # reasoning_content 应该被压缩
    assert "[Content truncated" in compressed["reasoning_content"]
    # tool_calls arguments 应该被压缩
    assert "[Content truncated" in compressed["tool_calls"][0]["function"]["arguments"]


def test_run_data_frame(compressor):
    # 构建测试 DataFrame
    data = {
        "trajectory": [
            # 正常轨迹列表
            [
                {"content": "Short"},
                {"content": "This is a very long content that needs to be compressed"},
            ],
            # 包裹格式
            {
                "trajectory": [
                    {
                        "content": "This is a very long content that needs to be compressed"
                    }
                ]
            },
            # None 情况
            None,
            # 非列表/字典情况
            "invalid_data",
        ]
    }
    df = pd.DataFrame(data)

    result_df = compressor.run_data_frame(df, "trajectory", "compressed_trajectory")

    # 检查第1条
    assert result_df.iloc[0]["compressed_trajectory"][0]["content"] == "Short"
    assert (
        "[Content truncated" in result_df.iloc[0]["compressed_trajectory"][1]["content"]
    )

    # 检查第2条 (包裹格式)
    assert (
        "[Content truncated" in result_df.iloc[1]["compressed_trajectory"][0]["content"]
    )

    # 检查第3条 (None)
    assert result_df.iloc[2]["compressed_trajectory"] is None

    # 检查第4条 (Invalid)
    assert result_df.iloc[3]["compressed_trajectory"] == "invalid_data"
