from dataflow.operators.core_vision import PromptedVQAGenerator
from dataflow.pipeline.Pipeline import StreamBatchedPipelineABC
from dataflow.pipeline.plugin import S3CacheStorage
from dataflow.serving.api_vlm_serving_openai import APIVLMServing_openai
from dataflow.utils.s3_plugin import S3JsonlStorage, S3MediaStorage

from dataflow_extensions.operators.core.json_parse_filter import JsonParseFilter
from dataflow_extensions.operators.seal.match_paddle_qwen_filter import (
    SealRecMatchFilter,
)
from dataflow_extensions.prompts.seal_rec import SealRecPrompt


class SealPipeline(StreamBatchedPipelineABC):
    def __init__(self):
        self.cache_storage = S3CacheStorage(
            "http://aoss-internal.cn-sh-01.sensecoreapi-oss.cn/",
            "81E020BE381B41CEBE7C1034F6AE451A",
            "68440A553C9D4DB2AC751852B76E1E51",
            "s3://pedia-doc-ai/wuziming/seal-clean-flow/v1/_PROGRESS",
        )
        super().__init__(self.cache_storage)
        self.storage = S3JsonlStorage(
            "http://aoss-internal.cn-sh-01.sensecoreapi-oss.cn/",
            "81E020BE381B41CEBE7C1034F6AE451A",
            "68440A553C9D4DB2AC751852B76E1E51",
            [
                "s3://pedia-doc-ai/wuziming/label-raw-0001-100w/imgs-s3.jsonl",
                "s3://pedia-doc-ai/wuziming/label-raw-0002-100w/imgs-s3.jsonl",
            ],
            "s3://pedia-doc-ai/wuziming/seal-clean-flow/v1/",
        )

        self.media_storage = S3MediaStorage(
            "http://aoss-internal.cn-sh-01.sensecoreapi-oss.cn/",
            "81E020BE381B41CEBE7C1034F6AE451A",
            "68440A553C9D4DB2AC751852B76E1E51",
        )

        self.serving1 = APIVLMServing_openai(
            api_url="http://app-cae22541ad874411aa1026c89bff7180.ns-devsft-3460edd0.svc.cluster.local:8000/v1",
            model_name="/data/share/models/Qwen3-VL-235B-A22B-Instruct/",
            media_storage=self.media_storage,
            max_completion_tokens=2048,
            max_workers=14 * 8,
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


def main():
    pipeline = SealPipeline()
    pipeline.compile()
    pipeline.forward(batch_size=100_000)


if __name__ == "__main__":
    main()
