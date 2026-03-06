import os

from dataflow.pipeline.Pipeline import StreamBatchedPipelineABC
from dataflow.pipeline.plugin import S3CacheStorage

from dataflow.utils.s3_plugin import (
    S3JsonlStorage,
    S3MediaStorage,
    get_s3_client,
    list_s3_objects_detailed,
)

from dataflow_extensions.operators.layout.piou_filter import PIOU


class HalfLayoutPipeline(StreamBatchedPipelineABC):
    def __init__(
        self,
        s3_output_dir: str,
        s3_input_files: list[str],
        s3_ep: str,
        s3_ak: str,
        s3_sk: str,
    ):
        self.cache_storage = S3CacheStorage(
            s3_ep,
            s3_ak,
            s3_sk,
            f"{s3_output_dir}_PROGRESS",
        )
        super().__init__(self.cache_storage)

        self.storage = S3JsonlStorage(
            s3_ep,
            s3_ak,
            s3_sk,
            s3_input_files,
            f"{s3_output_dir}",
        )
        self.media_storage = S3MediaStorage(s3_ep, s3_ak, s3_sk)

        self.op3 = PIOU(self.media_storage)

    def forward(self):
        self.op3.run(
            self.storage.step(),
            "image",
            "mineru_layout",
            "paddle_layout",
            "piou",
        )


def main():
    s3_ep = "http://aoss-internal.cn-sh-01b.sensecoreapi-oss.cn/"
    s3_ak = os.environ.get("AK", "")
    s3_sk = os.environ.get("SK", "")

    client = get_s3_client(s3_ep, s3_ak, s3_sk)
    s3_input_files = list(
        [
            x
            for x, _ in list_s3_objects_detailed(
                client, "s3://pedia-doc-ai/wuziming/layout-flow/v2/00000002/"
            )
        ]
    )
    pipeline = HalfLayoutPipeline(
        s3_output_dir="s3://pedia-doc-ai/wuziming/layout-flow/half/v0/",
        s3_input_files=s3_input_files,
        s3_ep=s3_ep,
        s3_ak=s3_ak,
        s3_sk=s3_sk,
    )
    pipeline.compile()
    pipeline.forward(batch_size=100_000)


if __name__ == "__main__":
    main()
