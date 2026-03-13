import os

from dataflow.pipeline.Pipeline import PartitionedPipelineRecoveryABC
from dataflow.pipeline.plugin import S3CacheStorage
from dataflow.utils.s3_plugin import S3JsonlStorage
from dataflow.serving.api_llm_serving_request import APILLMServing_request

from dataflow_extensions.operators.infographic.parts.style_selector import (
    InfographicStyleSelector,
)
from dataflow_extensions.operators.infographic.parts.part12_config_style import (
    InfographicPart12ConfigStyleGenerator,
)
from dataflow_extensions.operators.infographic.parts.part34_text_system import (
    InfographicPart34TextSystemGenerator,
)
from dataflow_extensions.operators.infographic.parts.part5_nodes import (
    InfographicPart5NodesGenerator,
)
from dataflow_extensions.operators.infographic.parts.part78_final_constraints import (
    InfographicPart78FinalConstraintsGenerator,
)
from dataflow_extensions.operators.infographic.parts.merger import (
    InfographicPromptMerger,
)

STD_KEYS = ["prompt", "response"]

# Output keys for each part (4 combined parts)
PART_KEYS = [
    "selected_style",  # 0: style_selector output
    "part12_config_style",  # 1: Infographic_Global_Configuration + Visual_Style (Part 1+2)
    "part34_text_system",  # 2: Headline_Art_System + Content_Label_System (Part 3+4)
    "part5_nodes",  # 3: Core_Content_Elements_Nodes (Part 5)
    "part78_final_constraints",  # 4: Hard_Constraints + Rendering_Parameters_and_Negatives (Part 7+8)
    "generated_prompt",  # 5: Merged output
]


class InfoGraphPipeline(PartitionedPipelineRecoveryABC):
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
        self.op1 = InfographicPart12ConfigStyleGenerator(self.llm_serving)  # Part 1+2
        self.op2 = InfographicPart34TextSystemGenerator(self.llm_serving)  # Part 3+4
        self.op3 = InfographicPart5NodesGenerator(self.llm_serving)  # Part 5
        self.op4 = InfographicPart78FinalConstraintsGenerator(
            self.llm_serving
        )  # Part 7+8
        self.merger = InfographicPromptMerger()

    def forward(self):
        # Step 0: Style Selector - selects and customizes style based on topic/content
        self.style_selector.run(
            self.storage.step(),
            STD_KEYS[0],  # input_topic_key
            STD_KEYS[1],  # input_content_key
            PART_KEYS[0],  # output_key (selected_style)
        )

        # Step 1: Part 1+2 - Global Configuration + Visual Style (uses style_selector output)
        self.op1.run(
            self.storage.step(),
            STD_KEYS[0],  # input_topic_key
            STD_KEYS[1],  # input_content_key
            PART_KEYS[1],  # output_key
            input_prev_1=PART_KEYS[0],  # style_selector output
        )

        # Step 2: Part 3+4 - Text System (Headline + Label) (uses style_selector + part12)
        self.op2.run(
            self.storage.step(),
            STD_KEYS[0],
            STD_KEYS[1],
            PART_KEYS[2],
            input_prev_1=PART_KEYS[0],  # style_selector
            input_prev_2=PART_KEYS[1],  # part12_config_style
        )

        # Step 3: Part 5 - Core Content Nodes (uses style_selector + part12 + part34)
        self.op3.run(
            self.storage.step(),
            STD_KEYS[0],
            STD_KEYS[1],
            PART_KEYS[3],
            input_prev_1=PART_KEYS[0],  # style_selector
            input_prev_2=PART_KEYS[1],  # part12_config_style
            input_prev_3=PART_KEYS[2],  # part34_text_system
        )

        # Step 4: Part 7+8 - Hard Constraints + Rendering (uses style_selector + part12 + part34 + part5)
        self.op4.run(
            self.storage.step(),
            STD_KEYS[0],
            STD_KEYS[1],
            PART_KEYS[4],
            input_prev_1=PART_KEYS[0],  # style_selector
            input_prev_2=PART_KEYS[1],  # part12_config_style
            input_prev_3=PART_KEYS[2],  # part34_text_system
            input_prev_4=PART_KEYS[3],  # part5_nodes
        )

        # Step 5: Merger - merges all 4 parts into final generated_prompt
        self.merger.run(
            self.storage.step(),
            STD_KEYS[0],
            STD_KEYS[1],
            PART_KEYS[0],
            PART_KEYS[5],
            input_prev_1=PART_KEYS[1],  # part12_config_style
            input_prev_2=PART_KEYS[2],  # part34_text_system
            input_prev_3=PART_KEYS[3],  # part5_nodes
            input_prev_4=PART_KEYS[4],  # part78_final_constraints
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
    print(pipeline.op_nodes_list)
    # pipeline.forward(partitions=100)


if __name__ == "__main__":
    main()
