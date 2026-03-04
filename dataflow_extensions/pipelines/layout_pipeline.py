from dataflow.pipeline.Pipeline import StreamBatchedPipelineABC
from dataflow.pipeline.plugin import S3CacheStorage

from dataflow.utils.s3_plugin import S3JsonlStorage, S3MediaStorage
from dataflow_extensions.operators.layout.mineru import MinerULayout
from dataflow_extensions.operators.layout.paddle import PaddleLayout
from dataflow_extensions.operators.layout.piou_filter import PIOU


class LayoutPipeline(StreamBatchedPipelineABC):
    def __init__(
        self,
        s3_output_dir: str,
        s3_input_files: list[str],
        s3_ep: str,
        s3_ak: str,
        s3_sk: str,
        max_workers: int,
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

        self.op1 = MinerULayout(self.media_storage, max_workers)
        self.op2 = PaddleLayout(self.media_storage, max_workers)
        self.op3 = PIOU(self.media_storage)

    def forward(self):
        self.op1.run(self.storage.step(), "image", "mineru_layout")
        self.op2.run(self.storage.step(), "image", "paddle_layout")
        self.op3.run(
            self.storage.step(),
            "image",
            "mineru_layout",
            "paddle_layout",
            "piou",
        )
