import os

from dataflow.operators.core_vision import PromptedVQAGenerator
from dataflow.operators.general_text import HashDeduplicateFilter
from dataflow.pipeline.Pipeline import StreamBatchedPipelineABC, PipelineABC
from dataflow.pipeline.plugin import S3CacheStorage
from dataflow.serving.api_vlm_serving_openai import APIVLMServing_openai
from dataflow.utils.s3_plugin import (
    S3JsonlStorage,
    S3MediaStorage,
    get_s3_client,
    list_s3_objects_detailed,
)

from dataflow_extensions.operators.core.json_parse_filter import JsonParseFilter
from dataflow_extensions.operators.seal.match_paddle_qwen_filter import (
    SealRecMatchFilter,
)
from dataflow_extensions.operators.seal.seal_join_texts import SealJoinText
from dataflow_extensions.prompts.seal_rec import SealRecPrompt


class SealPipeline(StreamBatchedPipelineABC):
    def __init__(self):
        self.cache_storage = S3CacheStorage(
            "http://aoss-internal.cn-sh-01.sensecoreapi-oss.cn/",
            os.environ.get("AK", ""),
            os.environ.get("SK", ""),
            "s3://pedia-doc-ai/wuziming/seal-clean-flow/v3/_PROGRESS",
        )
        super().__init__(self.cache_storage)
        self.storage = S3JsonlStorage(
            "http://aoss-internal.cn-sh-01.sensecoreapi-oss.cn/",
            os.environ.get("AK", ""),
            os.environ.get("SK", ""),
            [
                "s3://pedia-doc-ai/wuziming/label-raw-0001-100w/imgs-s3.jsonl",
                "s3://pedia-doc-ai/wuziming/label-raw-0002-100w/imgs-s3.jsonl",
            ],
            "s3://pedia-doc-ai/wuziming/seal-clean-flow/v3/",
        )

        self.media_storage = S3MediaStorage(
            "http://aoss-internal.cn-sh-01.sensecoreapi-oss.cn/",
            os.environ.get("AK", ""),
            os.environ.get("SK", ""),
        )

        self.serving1 = APIVLMServing_openai(
            api_url="http://app-88a9254ffb6c40a7a4b74b36abc25fea.ns-devsft-3460edd0.svc.cluster.local:8000/v1",
            model_name="/data/share/models/Qwen3.5-122B-A10B/",
            media_storage=self.media_storage,
            max_completion_tokens=2048,
            max_workers=14 * 15,
        )
        self.serving2 = APIVLMServing_openai(
            api_url="http://app-e19317c555294ebeb5d42a7fcf127764.ns-devsft-3460edd0.svc.cluster.local:8000/v1",
            model_name="/data/share/models/PaddleOCR-VL-1.5",
            media_storage=self.media_storage,
            max_completion_tokens=2048,
            max_workers=15 * 20,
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
    def __init__(self):
        self.cache_storage = S3CacheStorage(
            "http://aoss-internal.cn-sh-01.sensecoreapi-oss.cn/",
            os.environ.get("AK", ""),
            os.environ.get("SK", ""),
            "s3://pedia-doc-ai/wuziming/seal-clean-flow/v3-dedup/_PROGRESS",
        )
        super().__init__(self.cache_storage)

        client = get_s3_client(
            "http://aoss-internal.cn-sh-01.sensecoreapi-oss.cn/",
            os.environ.get("AK", ""),
            os.environ.get("SK", ""),
        )
        data_paths: list[str] = []
        for x, _ in list_s3_objects_detailed(
            client, "s3://pedia-doc-ai/wuziming/seal-clean-flow/v3/00000004/"
        ):
            data_paths.append(x)
        self.storage = S3JsonlStorage(
            "http://aoss-internal.cn-sh-01.sensecoreapi-oss.cn/",
            os.environ.get("AK", ""),
            os.environ.get("SK", ""),
            data_paths,
            "s3://pedia-doc-ai/wuziming/seal-clean-flow/v3-dedup/",
        )

        self.op1 = SealJoinText()
        self.op2 = HashDeduplicateFilter()

    def forward(self):
        self.op1.run(self.storage.step(), output_key="text")
        self.op2.run(self.storage.step(), input_key="text", output_key="label")


def main():
    pipeline = SealPipeline()
    pipeline.compile()
    pipeline.forward(batch_size=100_000)
    pipeline = SealDedupPipeline()
    pipeline.compile()
    pipeline.forward(batch_size=100_000)


if __name__ == "__main__":
    main()
