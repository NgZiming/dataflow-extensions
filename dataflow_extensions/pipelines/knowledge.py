import os

from dataflow.pipeline.Pipeline import StreamBatchedPipelineABC
from dataflow.serving.api_llm_serving_request import APILLMServing_request
from dataflow.pipeline.plugin import S3CacheStorage
from dataflow.utils.storage import S3Storage, S3MediaStorage

from dataflow_extensions.operators.knowledge.filter import KnowledgeFilter


class KnowledgePipeline(StreamBatchedPipelineABC):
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

        self.serving1 = APILLMServing_request(
            api_url="http://app-88a9254ffb6c40a7a4b74b36abc25fea.ns-devsft-3460edd0.svc.cluster.local:8000/v1/chat/completions",
            model_name="/data/share/models/Qwen3.5-122B-A10B/",
            max_workers=max_workers,
            max_completion_tokens=16384,
            read_timeout=300,
        )
        self.op1 = KnowledgeFilter(0, self.serving1)
        self.op2 = KnowledgeFilter(1, self.serving1)
        self.op3 = KnowledgeFilter(2, self.serving1)
        self.op4 = KnowledgeFilter(3, self.serving1)

    def forward(self):
        self.op1.run(self.storage.step())
        self.op2.run(self.storage.step())
        self.op3.run(self.storage.step())
        self.op4.run(self.storage.step())


if __name__ == "__main__":
    os.environ["DF_API_KEY"] = "EMPTY"
    pipeline = KnowledgePipeline(
        s3_output_dir="s3://pedia-doc-ai/wuziming/test-kf/v3/",
        s3_input_files=["s3://pedia-doc-ai/wuziming/sample-pedia.jsonl"],
        s3_ak="81E020BE381B41CEBE7C1034F6AE451A",
        s3_sk="68440A553C9D4DB2AC751852B76E1E51",
        s3_ep="http://aoss-internal.cn-sh-01.sensecoreapi-oss.cn/",
        max_workers=60,
    )
    pipeline.compile()
    pipeline.forward()
