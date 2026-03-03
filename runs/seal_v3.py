import os

from dataflow_extensions.pipelines.seal_pipeline_qwen_35 import (
    SealPipeline,
    SealDedupPipeline,
)

from dataflow.utils.s3_plugin import get_s3_client, list_s3_objects_detailed


def main():
    s3_ep = os.environ.get("EP", "")
    s3_ak = os.environ.get("AK", "")
    s3_sk = os.environ.get("SK", "")

    pipeline = SealPipeline(
        s3_output_dir="s3://pedia-doc-ai/wuziming/seal-clean-flow/v3/",
        s3_input_files=[
            "s3://pedia-doc-ai/wuziming/label-raw-0001-100w/imgs-s3.jsonl",
            "s3://pedia-doc-ai/wuziming/label-raw-0002-100w/imgs-s3.jsonl",
        ],
        s3_ep=s3_ep,
        s3_ak=s3_ak,
        s3_sk=s3_sk,
        max_workers=300,
    )
    pipeline.compile()
    pipeline.forward(batch_size=100_000)

    client = get_s3_client(s3_ep, s3_ak, s3_sk)
    data_paths: list[str] = []
    for x, _ in list_s3_objects_detailed(
        client, f"s3://pedia-doc-ai/wuziming/seal-clean-flow/v3/00000004/"
    ):
        data_paths.append(x)

    pipeline = SealDedupPipeline(
        s3_output_dir="s3://pedia-doc-ai/wuziming/seal-clean-flow/v3-dedup/",
        s3_input_files=data_paths,
        s3_ep=s3_ep,
        s3_ak=s3_ak,
        s3_sk=s3_sk,
    )
    pipeline.compile()
    pipeline.forward()


if __name__ == "__main__":
    main()
