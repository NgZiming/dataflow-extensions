import os

from dataflow.pipeline.Pipeline import StreamBatchedPipelineABC
from dataflow.pipeline.plugin import S3CacheStorage
from dataflow.utils.s3_plugin import (
    S3JsonlStorage,
    get_s3_client,
    list_s3_objects_detailed,
)
from dataflow.serving.api_llm_serving_request import APILLMServing_request

from dataflow_extensions.operators.infographic.parts.style_selector import (
    InfographicStyleSelector,
)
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
from dataflow_extensions.operators.infographic.parts.part7_constraints import (
    InfographicPart7ConstraintsGenerator,
)
from dataflow_extensions.operators.infographic.parts.part8_rendering import (
    InfographicPart8RenderingGenerator,
)
from dataflow_extensions.operators.infographic.parts.merger import (
    InfographicPromptMerger,
)

# STD_KEYS = ["prompt", "response"]
STD_KEYS = ["remark", "content"]

# Output keys for each part (excluding part6_interaction)
PART_KEYS = [
    "selected_style",  # 0: style_selector output
    "part1_config",  # 1: Infographic_Global_Configuration
    "part2_visual",  # 2: Visual_Style
    "part3_headline",  # 3: Headline_Art_System
    "part4_label",  # 4: Content_Label_System
    "part5_nodes",  # 5: Core_Content_Elements_Nodes
    "part7_constraints",  # 6: Hard_Constraints (skip part6)
    "part8_rendering",  # 7: Rendering_Parameters_and_Negatives
    "generated_prompt",  # 8: Merged output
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
            api_url="http://app-88a9254ffb6c40a7a4b74b36abc25fea.ns-devsft-3460edd0.svc.cluster.local:8000/v1/chat/completions",
            model_name="/data/share/models/Qwen3.5-122B-A10B/",
            max_workers=max_workers,
            temperature=0.1,
        )

        # Create operators (part6_interaction excluded)
        self.style_selector = InfographicStyleSelector(self.llm_serving)
        self.op1 = InfographicPart1ConfigGenerator(self.llm_serving)
        self.op2 = InfographicPart2VisualGenerator(self.llm_serving)
        self.op3 = InfographicPart3HeadlineGenerator(self.llm_serving)
        self.op4 = InfographicPart4LabelGenerator(self.llm_serving)
        self.op5 = InfographicPart5NodesGenerator(self.llm_serving)
        self.op6 = InfographicPart7ConstraintsGenerator(
            self.llm_serving
        )  # part7 -> op6
        self.op7 = InfographicPart8RenderingGenerator(self.llm_serving)  # part8 -> op7
        self.merger = InfographicPromptMerger()

    def forward(self):
        # Step 0: Style Selector - selects and customizes style based on topic/content
        self.style_selector.run(
            self.storage.step(),
            STD_KEYS[0],  # input_topic_key
            STD_KEYS[1],  # input_content_key
            PART_KEYS[0],  # output_key (selected_style)
        )

        # Step 1: Part 1 - Global Configuration (uses style_selector output)
        self.op1.run(
            self.storage.step(),
            STD_KEYS[0],  # input_topic_key
            STD_KEYS[1],  # input_content_key
            [PART_KEYS[0]],  # input_previous_outputs_key (includes style_selector)
            PART_KEYS[1],  # output_key
        )

        # Step 2: Part 2 - Visual Style (uses style_selector + part1 output)
        self.op2.run(
            self.storage.step(),
            STD_KEYS[0],
            STD_KEYS[1],
            [PART_KEYS[0], PART_KEYS[1]],  # style_selector + part1
            PART_KEYS[2],
        )

        # Step 3: Part 3 - Headline Art System (uses style_selector + part1-2)
        self.op3.run(
            self.storage.step(),
            STD_KEYS[0],
            STD_KEYS[1],
            [PART_KEYS[0], PART_KEYS[1], PART_KEYS[2]],
            PART_KEYS[3],
        )

        # Step 4: Part 4 - Content Label System (uses style_selector + part1-3)
        self.op4.run(
            self.storage.step(),
            STD_KEYS[0],
            STD_KEYS[1],
            [PART_KEYS[0], PART_KEYS[1], PART_KEYS[2], PART_KEYS[3]],
            PART_KEYS[4],
        )

        # Step 5: Part 5 - Core Content Nodes (uses style_selector + part1-4)
        self.op5.run(
            self.storage.step(),
            STD_KEYS[0],
            STD_KEYS[1],
            [PART_KEYS[0], PART_KEYS[1], PART_KEYS[2], PART_KEYS[3], PART_KEYS[4]],
            PART_KEYS[5],
        )

        # Step 6: Part 7 - Hard Constraints (uses style_selector + part1-5, skip part6)
        self.op6.run(
            self.storage.step(),
            STD_KEYS[0],
            STD_KEYS[1],
            [
                PART_KEYS[0],
                PART_KEYS[1],
                PART_KEYS[2],
                PART_KEYS[3],
                PART_KEYS[4],
                PART_KEYS[5],
            ],
            PART_KEYS[6],
        )

        # Step 7: Part 8 - Rendering Parameters (uses style_selector + part1-5, part7)
        self.op7.run(
            self.storage.step(),
            STD_KEYS[0],
            STD_KEYS[1],
            [
                PART_KEYS[0],
                PART_KEYS[1],
                PART_KEYS[2],
                PART_KEYS[3],
                PART_KEYS[4],
                PART_KEYS[5],
                PART_KEYS[6],
            ],
            PART_KEYS[7],
        )

        # Step 8: Merger - merges all parts into final generated_prompt
        self.merger.run(
            self.storage.step(),
            STD_KEYS[0],
            STD_KEYS[1],
            [
                PART_KEYS[1],
                PART_KEYS[2],
                PART_KEYS[3],
                PART_KEYS[4],
                PART_KEYS[5],
                PART_KEYS[6],
                PART_KEYS[7],
            ],
            PART_KEYS[8],
        )


def main():
    s3_ep = "http://aoss-internal.cn-sh-01.sensecoreapi-oss.cn/"
    s3_ak = os.environ.get("AK", "")
    s3_sk = os.environ.get("SK", "")
    os.environ["DF_API_KEY"] = "EMPTY"

    client = get_s3_client(s3_ep, s3_ak, s3_sk)
    s3_input_files = list(
        [
            x
            for x, _ in list_s3_objects_detailed(
                client,
                "s3://pedia-doc-ai/wuziming/science-daily/",
            )
        ]
    )

    pipeline = InfoGraphPipeline(
        s3_output_dir="s3://pedia-doc-ai/wuziming/science-daily-flow/v10/",
        # s3_output_dir="s3://pedia-doc-ai/wuziming/iwwc-head-flow/v0/",
        # s3_input_files=["s3://pedia-doc-ai/wuziming/iwwc-head-20000.jsonl"],
        s3_input_files=s3_input_files,
        s3_ep=s3_ep,
        s3_ak=s3_ak,
        s3_sk=s3_sk,
        max_workers=60,
    )
    pipeline.compile()
    pipeline.forward(batch_size=1_000)


if __name__ == "__main__":
    main()
