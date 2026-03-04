import os

from dataflow_extensions.pipelines.layout_pipeline import LayoutPipeline


def main():
    s3_ep = os.environ.get("EP", "")
    s3_ak = os.environ.get("AK", "")
    s3_sk = os.environ.get("SK", "")

    pipeline = LayoutPipeline(
        s3_output_dir="s3://pedia-doc-ai/wuziming/layout-flow/v2/",
        s3_input_files=[
            "s3://pedia-doc-ai/wuziming/datasets/CDLA_DATASET.jsonl",
            "s3://pedia-doc-ai/wuziming/datasets/D4LA.jsonl",
            "s3://pedia-doc-ai/wuziming/datasets/DocLayNet_core.jsonl",
            "s3://pedia-doc-ai/wuziming/datasets/DocumentParsingImage.jsonl",
            "s3://pedia-doc-ai/wuziming/datasets/Layoutshare.jsonl",
            "s3://pedia-doc-ai/wuziming/datasets/M6Doc.jsonl",
        ],
        s3_ep=s3_ep,
        s3_ak=s3_ak,
        s3_sk=s3_sk,
        max_workers=300,
    )
    pipeline.compile()
    pipeline.forward(batch_size=100_000)


if __name__ == "__main__":
    main()
