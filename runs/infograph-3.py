import os

from dataflow.pipeline.Pipeline import StreamBatchedPipelineABC
from dataflow.pipeline.plugin import S3CacheStorage
from dataflow.utils.s3_plugin import S3JsonlStorage
from dataflow.serving.api_llm_serving_request import APILLMServing_request

from dataflow_extensions.operators.infographic.parts.style_selector import (
    InfographicStyleSelector,
)

STD_KEYS = ["prompt", "response"]

# Output keys for each part (4 combined parts)
PART_KEYS = [
    "selected_style",  # 0: style_selector output
]


class InfoGraphPipeline(StreamBatchedPipelineABC):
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

        # Create LLM serving instance
        self.llm_serving = APILLMServing_request(
            api_url="http://app-ea48cac8b22348a483d104afbf5f2c65.ns-devsft-3460edd0.svc.cluster.local:8000/v1/chat/completions",
            model_name="/data/share/models/Qwen3.5-122B-A10B/",
            max_workers=max_workers,
            temperature=0.1,
            max_completion_tokens=4096,
            chat_template_kwargs={
                "enable_thinking": False,
            },
        )

        # Create operators (4 combined parts)
        self.style_selector = InfographicStyleSelector(self.llm_serving)

    def forward(self):
        # Step 0: Style Selector - selects and customizes style based on topic/content
        self.style_selector.run(
            self.storage.step(),
            STD_KEYS[0],  # input_topic_key
            STD_KEYS[1],  # input_content_key
            PART_KEYS[0],  # output_key (selected_style)
        )


def main():
    s3_ep = "http://aoss-internal.cn-sh-01.sensecoreapi-oss.cn/"
    s3_ak = ""
    s3_sk = ""
    os.environ["DF_API_KEY"] = "EMPTY"

    pipeline = InfoGraphPipeline(
        s3_output_dir="s3://pedia-doc-ai/wuziming/iwwc-flow/v0/",
        s3_input_files=["s3://pedia-doc-ai/wuziming/iwwc.jsonl"],
        s3_ep=s3_ep,
        s3_ak=s3_ak,
        s3_sk=s3_sk,
        max_workers=132,
    )
    pipeline.compile()
    pipeline.forward(batch_size=10_000)


if __name__ == "__main__":
    main()
