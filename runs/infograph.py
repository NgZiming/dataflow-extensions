import os

from dataflow.pipeline.Pipeline import StreamBatchedPipelineABC
from dataflow.pipeline.plugin import S3CacheStorage, FileCacheStorage
from dataflow.utils.s3_plugin import (
    S3JsonlStorage,
    get_s3_client,
    list_s3_objects_detailed,
)
from dataflow.serving.api_llm_serving_request import APILLMServing_request

from dataflow_extensions.operators.infographic.parts.part1_config import (
    InfographicPart1ConfigGenerator,
)
from dataflow_extensions.operators.infographic.parts.part2_visual import (
    InfographicPart2VisualGenerator,
)
from dataflow_extensions.operators.infographic.parts.part3_headline import (
    InfographicPart3HeadlineGenerator,
)
from dataflow_extensions.operators.infographic.parts.part4_label import (
    InfographicPart4LabelGenerator,
)
from dataflow_extensions.operators.infographic.parts.part5_nodes import (
    InfographicPart5NodesGenerator,
)
from dataflow_extensions.operators.infographic.parts.part6_interaction import (
    InfographicPart6InteractionGenerator,
)
from dataflow_extensions.operators.infographic.parts.part7_constraints import (
    InfographicPart7ConstraintsGenerator,
)
from dataflow_extensions.operators.infographic.parts.part8_rendering import (
    InfographicPart8RenderingGenerator,
)
from dataflow_extensions.operators.infographic.parts.merger import (
    InfographicPromptMerger,
)

STD_KEYS = ["prompt", "response"]
PART_KEYS = [
    "Infographic_Global_Configuration",
    "Visual_Style",
    "Character_Design",
    "Headline_Art_System",
    "Content_Label_System",
    "Core_Content_Elements_(Nodes)",
    "Hard_Constraints",
    "Rendering_Parameters_and_Negatives",
    "generated_prompt",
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

        self.serving1 = APILLMServing_request(
            api_url="http://app-88a9254ffb6c40a7a4b74b36abc25fea.ns-devsft-3460edd0.svc.cluster.local:8000/v1/chat/completions",
            model_name="/data/share/models/Qwen3.5-122B-A10B/",
            max_workers=max_workers,
            temperature=0.1,
        )
        self.op1 = InfographicPart1ConfigGenerator(
            self.serving1,
            style_preference="教育/知识",
        )
        self.op2 = InfographicPart2VisualGenerator(
            self.serving1,
            style_preference="教育/知识",
        )
        self.op3 = InfographicPart3HeadlineGenerator(
            self.serving1,
            style_preference="教育/知识",
        )
        self.op4 = InfographicPart4LabelGenerator(
            self.serving1,
            style_preference="教育/知识",
        )
        self.op5 = InfographicPart5NodesGenerator(
            self.serving1,
            style_preference="教育/知识",
        )
        self.op6 = InfographicPart6InteractionGenerator(
            self.serving1,
            style_preference="教育/知识",
        )
        self.op7 = InfographicPart7ConstraintsGenerator(
            self.serving1,
            style_preference="教育/知识",
        )
        self.op8 = InfographicPart8RenderingGenerator(
            self.serving1,
            style_preference="教育/知识",
        )
        self.op9 = InfographicPromptMerger()

    def forward(self):
        self.op1.run(
            self.storage.step(),
            STD_KEYS[0],
            STD_KEYS[1],
            PART_KEYS[:0],
            PART_KEYS[0],
        )
        self.op2.run(
            self.storage.step(),
            STD_KEYS[0],
            STD_KEYS[1],
            PART_KEYS[:1],
            PART_KEYS[1],
        )
        self.op3.run(
            self.storage.step(),
            STD_KEYS[0],
            STD_KEYS[1],
            PART_KEYS[:2],
            PART_KEYS[2],
        )
        self.op4.run(
            self.storage.step(),
            STD_KEYS[0],
            STD_KEYS[1],
            PART_KEYS[:3],
            PART_KEYS[3],
        )
        self.op5.run(
            self.storage.step(),
            STD_KEYS[0],
            STD_KEYS[1],
            PART_KEYS[:4],
            PART_KEYS[4],
        )
        self.op6.run(
            self.storage.step(),
            STD_KEYS[0],
            STD_KEYS[1],
            PART_KEYS[:5],
            PART_KEYS[5],
        )
        self.op7.run(
            self.storage.step(),
            STD_KEYS[0],
            STD_KEYS[1],
            PART_KEYS[:6],
            PART_KEYS[6],
        )
        self.op8.run(
            self.storage.step(),
            STD_KEYS[0],
            STD_KEYS[1],
            PART_KEYS[:7],
            PART_KEYS[7],
        )
        self.op9.run(
            self.storage.step(),
            STD_KEYS[0],
            STD_KEYS[1],
            PART_KEYS[:8],
            PART_KEYS[8],
        )


def main():
    s3_ep = "http://aoss-internal.cn-sh-01.sensecoreapi-oss.cn/"
    s3_ak = os.environ.get("AK", "")
    s3_sk = os.environ.get("SK", "")
    os.environ["DF_API_KEY"] = "EMPTY"

    # client = get_s3_client(s3_ep, s3_ak, s3_sk)
    # s3_input_files = list(
    #     [
    #         x
    #         for x, _ in list_s3_objects_detailed(
    #             client,
    #             "s3://pedia-doc-ai/wuziming/science-daily/",
    #         )
    #     ]
    # )

    pipeline = InfoGraphPipeline(
        s3_output_dir="s3://pedia-doc-ai/wuziming/iwwc-head-flow/v0/",
        s3_input_files=["s3://pedia-doc-ai/wuziming/iwwc-head-20000.jsonl"],
        s3_ep=s3_ep,
        s3_ak=s3_ak,
        s3_sk=s3_sk,
        max_workers=60,
    )
    pipeline.compile()
    pipeline.forward(batch_size=10_000)


if __name__ == "__main__":
    main()
