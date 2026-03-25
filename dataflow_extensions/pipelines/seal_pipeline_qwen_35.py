from dataflow.operators.core_vision import PromptedVQAGenerator
from dataflow.pipeline.Pipeline import StreamBatchedPipelineABC, PipelineABC
from dataflow.pipeline.plugin import S3CacheStorage
from dataflow.serving.api_vlm_serving_openai import APIVLMServing_openai
from dataflow.utils.storage import S3Storage, S3MediaStorage

from dataflow_extensions.operators.core.dedup_count_filter import (
    ExactDeduplicateCountFilter,
)
from dataflow_extensions.operators.core.json_parse_filter import JsonParseFilter
from dataflow_extensions.operators.seal.match_paddle_qwen_filter import (
    SealRecMatchFilter,
)
from dataflow_extensions.operators.seal.seal_join_texts import SealJoinText
from dataflow_extensions.prompts.seal_rec import SealRecPrompt


class SealPipeline(StreamBatchedPipelineABC):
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

        self.storage = S3Storage(
            endpoint=s3_ep,
            ak=s3_ak,
            sk=s3_sk,
            s3_paths=s3_input_files,
            output_s3_path=f"{s3_output_dir}",
            id_key="id",
            cache_type="jsonl",
        )
        self.media_storage = S3MediaStorage(s3_ep, s3_ak, s3_sk)

        self.serving1 = APIVLMServing_openai(
            api_url="http://app-88a9254ffb6c40a7a4b74b36abc25fea.ns-devsft-3460edd0.svc.cluster.local:8000/v1",
            model_name="/data/share/models/Qwen3.5-122B-A10B/",
            media_storage=self.media_storage,
            max_completion_tokens=2048,
            max_workers=max_workers,
        )
        self.serving2 = APIVLMServing_openai(
            api_url="http://app-e19317c555294ebeb5d42a7fcf127764.ns-devsft-3460edd0.svc.cluster.local:8000/v1",
            model_name="/data/share/models/PaddleOCR-VL-1.5",
            media_storage=self.media_storage,
            max_completion_tokens=2048,
            max_workers=max_workers,
        )

        self.op1 = PromptedVQAGenerator(
            self.serving1,
            SealRecPrompt().build_prompt(),
        )
        self.op2 = JsonParseFilter()
        self.op3 = PromptedVQAGenerator(
            self.serving2,
            "Seal Recognition:",
        )
        self.op4 = SealRecMatchFilter()

    def forward(self):
        self.op1.run(self.storage.step(), "image", "seal_desc_json")
        self.op2.run(self.storage.step(), "seal_desc_json", "parsed_json")
        self.op3.run(self.storage.step(), "image", "paddle_output")
        self.op4.run(self.storage.step())


class SealDedupPipeline(PipelineABC):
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

        self.storage = S3Storage(
            endpoint=s3_ep,
            ak=s3_ak,
            sk=s3_sk,
            s3_paths=s3_input_files,
            output_s3_path=f"{s3_output_dir}",
            id_key="id",
            cache_type="jsonl",
        )

        self.op1 = SealJoinText()
        self.op2 = ExactDeduplicateCountFilter()

    def forward(self):
        self.op1.run(self.storage.step(), output_key="text")
        self.op2.run(self.storage.step(), input_key="text", output_key="counts")
