import pytest
import pandas as pd
import json
from dataflow_extensions.operators.agentic.soft_refinement_operator import (
    SoftRefinementOperator,
)


@pytest.fixture
def operator():
    # Mock llm_serving to avoid actual API calls during logic tests
    class MockLLM:
        def generate_from_input(self, user_inputs, system_prompt):
            return ["[]"] * len(user_inputs)

    op = SoftRefinementOperator(llm_serving=MockLLM())
    return op


@pytest.fixture
def sample_data():
    # Create a sample trajectory with IDs for merging
    messages = [
        {"id": "m1", "role": "user", "content": "Hello"},
        {"id": "m2", "role": "assistant", "content": "Hi there"},
        {"id": "m3", "role": "user", "content": "What is 1+1?"},
        {"id": "m4", "role": "assistant", "content": "2"},
    ]
    return {
        "full": {"messages": messages},
        "compressed": messages,  # testing list format
    }


def test_resolve_messages(operator):
    # Test list format
    assert operator._resolve_messages([1, 2, 3]) == [1, 2, 3]
    # Test dict with 'messages'
    assert operator._resolve_messages({"messages": [1, 2]}) == [1, 2]
    # Test dict with 'trajectory' -> 'messages'
    assert operator._resolve_messages({"trajectory": {"messages": [1, 2]}}) == [1, 2]
    # Test dict with 'trajectory' -> list
    assert operator._resolve_messages({"trajectory": [1, 2]}) == [1, 2]
    # Test invalid
    assert operator._resolve_messages({}) is None
    assert operator._resolve_messages(None) is None


def test_collect_chunks(operator, sample_data):
    records = [{"full": sample_data["full"], "compressed": sample_data["compressed"]}]
    prompts, mapping = operator._collect_chunks(records, "compressed")

    assert len(prompts) > 0
    assert len(mapping) == len(prompts)
    assert mapping[0] == (0, 0)  # record 0, chunk 0
    assert "Hello" in prompts[0]


def test_process_responses(operator):
    responses = [
        '[{"id": "m1", "content": "kept"}]',  # Valid
        "Invalid JSON",  # Invalid
        '```json\n[{"id": "m2", "content": "kept"}]\n```',  # Markdown
    ]
    mapping = [(0, 0), (0, 1), (1, 0)]
    num_records = 2

    results = operator._process_responses(responses, mapping, num_records)

    assert len(results) == 2
    # Record 0 should have only 1 valid chunk (index 0) because index 1 was invalid JSON
    assert len(results[0]) == 1
    assert results[0][0][0] == 0
    assert results[0][0][1][0]["id"] == "m1"
    # Record 1 should have chunk 0 (from resp[2])
    assert results[1][0][0] == 0
    assert results[1][0][1][0]["id"] == "m2"


def test_finalize_records(operator, sample_data):
    records = [{"full": sample_data["full"], "compressed": sample_data["compressed"]}]
    # Simulate LLM kept only m1 and m4
    traj_chunk_results = [
        [(0, [{"id": "m1", "content": "H"}, {"id": "m4", "content": "2"}])]
    ]

    final = operator._finalize_records(
        records, traj_chunk_results, "full", "compressed", "out_full", "out_comp"
    )

    res = final[0]
    assert len(res["out_full"]) == 2
    assert res["out_full"][0]["id"] == "m1"
    assert res["out_full"][1]["id"] == "m4"
    assert len(res["out_comp"]) == 2
    assert res["out_comp"][0]["id"] == "m1"
    assert res["out_comp"][1]["id"] == "m4"


def test_run_data_frame_integration(operator, sample_data):
    df = pd.DataFrame([sample_data])
    # The run_data_frame will use the MockLLM which returns "[]" (empty lists)
    # So the final records should be empty lists for the output keys
    result_df = operator.run_data_frame(
        df, "full", "compressed", "out_full", "out_comp"
    )

    assert "out_full" in result_df.columns
    assert "out_comp" in result_df.columns
    assert result_df["out_full"].iloc[0] == []
