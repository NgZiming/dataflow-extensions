STD_KEYS = ["prompt", "response"]

prmopt = """**输入内容：**
{prompt}
{response}

**可选分类体系：**

- 科学科普：天文地理 | 物理化学 | 生物医学 | 环境生态 | 科学技术
- 技术科技：人工智能 | 编程开发 | 软件应用 | 硬件数码 | 网络安全
- 医疗健康：疾病预防 | 营养健康 | 心理健康 | 中医养生 | 健身运动
- 教育学习：学习方法 | 学科知识 | 考试培训 | 儿童教育 | 职业教育
- 生活日常：家居生活 | 美食烹饪 | 旅行出游 | 购物消费 | 宠物植物
- 文化艺术：文学作品 | 艺术审美 | 历史文化 | 音乐影视 | 创意设计
- 社会时事：新闻资讯 | 政策法规 | 法律法规 | 社会现象 | 国际关系
- 商业财经：宏观经济 | 投资理财 | 创业职场 | 企业管理 | 市场营销
- 娱乐休闲：电子游戏 | 动漫二次元 | 明星娱乐 | 体育运动 | 兴趣爱好
- 设计美学：平面设计 | 室内设计 | 服装设计 | 摄影艺术 | 建筑空间
- 亲子育儿：儿童教育 | 亲子活动 | 育儿经验 | 儿童健康 | 家庭教育
- 时尚美妆：时尚穿搭 | 美妆护肤 | 发型造型 | 奢侈品 | 潮流趋势
- 宗教哲学：宗教信仰 | 哲学思想 | 心灵成长 | 冥想禅修 | 人生智慧
- 农业食品：农业生产 | 食品加工 | 食品安全 | 农业科技 | 饮食文化
- 能源环保：可再生能源 | 环境保护 | 可持续发展 | 气候变化 | 绿色生活
- 交通物流：公共交通 | 物流运输 | 汽车摩托 | 航空铁路 | 出行服务
- 军事国防：军事装备 | 国防安全 | 战争历史 | 军事战略 | 武器装备
- 体育竞技：足球篮球 | 网球高尔夫 | 游泳田径 | 极限运动 | 电子竞技
- 其他：无法归类

**任务要求：**
1. **topic** - 用一句话概括核心主题（15-30 字），具体、有信息量
2. **category** - 从上面分类中选择最合适的**一级分类**
3. **subcategory** - 如果可能，选择更具体的**二级子类**

**输出格式（仅输出 JSON，不要其他文字）：**
{{"topic": "提取的主题", "category": "一级分类", "subcategory": "二级子类"}}
"""

import os

from dataflow.pipeline.Pipeline import PartitionedPipelineRecoveryABC
from dataflow.pipeline.plugin import S3CacheStorage
from dataflow.utils.s3_plugin import (
    S3JsonlStorage,
    get_s3_client,
    list_s3_objects_detailed,
)
from dataflow.serving.api_llm_serving_request import APILLMServing_request
from dataflow.operators.core_text import FormatStrPromptedGenerator
from dataflow.prompts.core_text import FormatStrPrompt

from dataflow_extensions.operators.core.json_parse_filter import JsonParseFilter
from dataflow_extensions.operators.infographic.flowus_prompt_generator import (
    FlowUsPromptGenerator,
)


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
            api_url="https://api.ppchat.vip/v1/chat/completions",
            model_name="gemini-3-flash-preview",
            max_workers=max_workers,
        )

        self.op1 = FormatStrPromptedGenerator(
            self.llm_serving,
            "你是一个专业内容分类助手。分析下面的内容，提取主题并分类。",
            FormatStrPrompt(prmopt),
        )
        self.op2 = JsonParseFilter()
        self.op3 = FlowUsPromptGenerator(
            self.llm_serving,
            "/data/wuziming/models/dataflow-extensions/flowus_json/",
            "/data/wuziming/models/dataflow-extensions/aspect_ratios.json",
        )

    def forward(self):
        self.op1.run(
            self.storage.step(),
            "content_category_json_string",
            **{k: k for k in STD_KEYS},
        )
        self.op2.run(
            self.storage.step(),
            "content_category_json_string",
            "content_category_json",
        )
        self.op3.run(self.storage.step(), "content_category_json")


def main():
    s3_ep = "http://aoss-internal.cn-sh-01.sensecoreapi-oss.cn/"
    s3_ak = ""
    s3_sk = ""
    os.environ["DF_API_KEY"] = ""

    client = get_s3_client(s3_ep, s3_ak, s3_sk)
    s3_input_files = sorted(
        list(
            [
                x
                for x, _ in list_s3_objects_detailed(
                    client,
                    "s3://pedia-doc-ai/wuziming/iwwc-flow/v0/00000001/",
                )
            ]
        )
    )
    s3_input_files = s3_input_files[100:]

    pipeline = InfoGraphPipeline(
        s3_output_dir="s3://pedia-doc-ai/wuziming/iwwc-flow-origin/v1/",
        s3_input_files=s3_input_files,
        s3_ep=s3_ep,
        s3_ak=s3_ak,
        s3_sk=s3_sk,
        max_workers=20,
    )
    pipeline.compile()
    pipeline.forward(partitions=220)  # 使用 partitions 而不是 batch_size


if __name__ == "__main__":
    main()
