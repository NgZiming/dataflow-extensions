import os

from dataflow_extensions.pipelines.layout_pipeline import LayoutPipeline


def main():
    s3_ep = "http://aoss-internal.cn-sh-01b.sensecoreapi-oss.cn/"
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
        max_workers=640,
    )
    pipeline.compile()
    pipeline.forward(batch_size=10_000)


if __name__ == "__main__":
    main()
