from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow import get_logger
from dataflow.utils.storage import DataFlowStorage
from dataflow.core import OperatorABC, LLMServingABC

import pandas as pd
import json
import re


@OPERATOR_REGISTRY.register()
class InfographicStyleSelector(OperatorABC):
    """
    Infographic Style Selector

    Uses LLM to analyze topic and content_description, then:
    1. Select the most appropriate base style category
    2. Creatively expand/modify the style keywords based on the content
    3. Or invent entirely new style descriptions if no existing category fits

    This operator runs BEFORE Part 1 (Config Generator) and outputs
    style recommendations that will be used by Parts 1-8.

    Batch processing: All prompts are prepared first, then sent to LLM in one batch.
    """

    # Style Reference Data (from style_ref.md)
    STYLE_REFERENCES = {
        "设计/艺术": {
            "Visual_Aesthetics": "极简主义 / 格式塔心理学 / 正负形反转 / 孟菲斯风格 / 波普艺术 / 包豪斯几何 / 欧普视幻 / 粗野主义 / 极繁主义 / 达达主义",
            "Medium_and_Material": "高磅数哑光纸 / 丝网印刷 / 纯色矢量色块 / 硫酸纸半透 / 蜂窝结构 / 激光切割纹理 / 烫金击凸 / 压纹肌理 / UV 浮雕 / 镂空雕刻",
            "Atmosphere_Setting": "机智幽默 / 视觉谜题 / 现代冷峻 / 高级感 / 建筑感 / 留白意境 / 解构重组 / 未来主义 / 复古现代 / 观念艺术",
            "Image_Quality": "Vector Illustration, Minimalist Design, High Contrast, Flat Design 2.0, Geometric Pattern, Bold Typography, Swiss Style, Bauhaus-inspired, Op Art, Memphis Style",
        },
        "个人成长": {
            "Visual_Aesthetics": "弥散光感 / 梦幻噪点 / 极简几何 / 成长曲线 / 破茧成蝶 / 心灵地图 / 星光粒子 / 渐变呼吸 / 日出东方 / 水彩晕染",
            "Medium_and_Material": "磨砂玻璃质感 / 艺术纸纹理 / 柔和喷枪 / 羽毛轻盈 / 丝绸光泽 / 亚克力透光 / 水晶镶嵌 / 云朵棉花 / 晨光滤镜 / 和纸胶带",
            "Atmosphere_Setting": "灵性 / 梦幻 / 充满希望 / 能量流动 / 宁静致远 / 内省时刻 / 突破成长 / 新生喜悦 / 自我探索 / 温暖拥抱 / 生命韧性与力量",
            "Image_Quality": "Dreamy gradient, aura aesthetics, soft lighting, Ethereal Glow, Pastel Gradient, Mindful Moment, Inner Peace, Growth Visualization, Light Leak, Watercolor Flow",
        },
        "少女风": {
            "Visual_Aesthetics": "少女风 / 娇媚美学 / 复古甜美主义 / 公主梦幻 / 糖果配色 / 洛可可华丽 / 樱花妹纸 / 奶油质感 / 蝴蝶结控 / 蕾丝边框",
            "Medium_and_Material": "精细蕾丝 / 丝滑缎带 / 圆润珍珠 / 柔软针织 / 雪纺飘逸 / 薄纱层叠 / 花卉刺绣 / 水钻镶嵌 / 蕾丝花边 / 绸缎光泽",
            "Atmosphere_Setting": "甜美 / 俏皮 / 复古浪漫 / 极致女性化 / 梦幻公主 / 糖果甜蜜 / 花园仙气 / 维多利亚 / 洛可可 / 樱花季 / 桃桃汽水",
            "Image_Quality": "Soft focus dreamlike, fabric texture, 珠光效果，Ribbon Detail, Lace Overlay, Pastel Dream, Sweet Candy, Princess Vibe, Floral Romance, Vintage Lace, Kawaii Aesthetic",
        },
        "科技/数据": {
            "Visual_Aesthetics": "3D 等距 / 数据可视化 / 科技感 / 赛博朋克 / 故障艺术 / 全息投影 / 神经网络 / 区块链节点 / AI 智能 / 量子计算",
            "Medium_and_Material": "3D Blender Render / 磨砂玻璃 / 金属质感 / 电路板纹理 / 霓虹光带 / 悬浮粒子 / 全息界面 / 金属拉丝 / 镜面抛光 / 发光边框",
            "Atmosphere_Setting": "专业 / 未来感 / 分析 / 精英美学 / 数据驱动 / 智能革命 / 极客精神 / 技术突破 / 创新前沿 / 数字化转型",
            "Image_Quality": "Isometric, Tech-Blue, Data Visualization, 8K, Cyberpunk, Holographic UI, Tech Grid, Neural Network, Futuristic Interface, Quantum Style, Glitch Art",
        },
        "经济/商业": {
            "Visual_Aesthetics": "黑板手绘 / 教育风格 / 怀旧教室 / 商务扁平 / 金融图表 / 投资可视化 / 精英汇报 / 创业故事 / 职场进阶 / 财富自由",
            "Medium_and_Material": "深绿色黑板纹理 / 粉笔线条 / 粉笔灰 / 商务蓝 / 金属钢笔 / 合同纸张 / 数字金箔 / 成功红 / 领带条纹 / 会议纪要",
            "Atmosphere_Setting": "分析 / 教育 / 专业且手工制作 / 财富增长 / 商业智慧 / 决策果断 / 团队协作 / 诚信可靠 / 市场洞察 / 价值投资",
            "Image_Quality": "Chalkboard Art, Hand-drawn, Educational, 8K, Business Chart, Investment Graph, Corporate Flat, Wealth Visualization, Professional Sketch, Boardroom Elegance",
        },
        "生活/美食": {
            "Visual_Aesthetics": "织物拼贴 / 烘焙美学 / 混合媒体纹理 / 手账风格 / 杂货铺温暖 / 乡村民宿 / 咖啡馆时光 / 美食摄影 / 器物之美 / 餐桌美学",
            "Medium_and_Material": "亚麻纹理 / 烤焦毛毡 / 粗麻布 / 珠饰 / 木质砧板 / 复古陶瓷 / 手工陶器 / 编织篮筐 / 蜂蜡封口 / 香料干花",
            "Atmosphere_Setting": "乡村厨房温暖 / 手工面包店氛围 / 惬意午后 / 烟火气息 / 季节食材 / 家庭温暖 / 手工匠心 / 慢生活 / 美食日记 / 温暖食光",
            "Image_Quality": "Mixed Media Textile Art, Macro Fabric Texture, Food Photography, Handmade Vibe, Cozy Kitchen, Artisan Style, Rustic Table, Warm Tones, Farm-to-Table, Comfort Food Aesthetic",
        },
        "音乐/活动": {
            "Visual_Aesthetics": "赛博朋克 / 霓虹发光 / 未来感 / 演唱会氛围 / 音乐节狂欢乐 / 黑胶唱片质感 / 录音棚风格 / 乐器特写 / 声波可视化 / 舞台灯光",
            "Medium_and_Material": "霓虹灯 / 数字渲染 / 发光效果 / 音箱网格 / 吉他弦 / 黑胶纹理 / 麦克风金属 / 舞台地板 / 灯光光柱 / 声波频谱",
            "Atmosphere_Setting": "充满活力 / 前卫 / 数字乌托邦 / 节奏狂热 / 音乐现场 / live 氛围 / 粉丝狂欢 / 艺术表达 / 自由灵魂 / 音浪冲击",
            "Image_Quality": "Cyberpunk Neon, Digital Glow, Futuristic, Concert Vibe, Music Festival, Vinyl Texture, Stage Light, Sound Wave, Live Energy, Beat Visualization, Stage Smoke",
        },
        "教育/知识": {
            "Visual_Aesthetics": "教科书风格 / 清晰图解 / 教育插图 / 知识导图 / 思维模型 / 学术严谨 / 科学可视化 / 公式推导 / 案例解析 / 划重点风格",
            "Medium_and_Material": "印刷纸张 / 清晰线条 / 标准图表 / 书页质感 / 荧光高亮 / 笔记本网格 / 学习卡片 / 知识点标注 / 索引标签 / 批注痕迹",
            "Atmosphere_Setting": "学术 / 清晰 / 易懂 / 专业 / 知识点明确 / 逻辑严谨 / 循序渐进 / 答疑解惑 / 划重点 / 考点清晰",
            "Image_Quality": "Engineering sketch, Graph paper, Clean handwriting, Textbook Illustration, Educational Diagram, Knowledge Map, Study Notes, Mind Map, Flashcard Style",
        },
        "心理/情感": {
            "Visual_Aesthetics": "情感主义 / 氛围感文字设计 / 心理图谱 / 情绪可视化 / 内心独白 / 治愈系 / 冥想氛围 / 情感释放 / 自我疗愈 / 情感共鸣",
            "Medium_and_Material": "胶片颗粒感 / 柔焦纹理 / 雨夜玻璃折射 / 泪痕质感 / 星光散落 / 月光流泻 / 回忆滤镜 / 情感色块 / 心理曲线 / 呼吸节奏",
            "Atmosphere_Setting": "孤独 / 治愈 / 深邃 / 静谧 / 电影感 / 情感流动 / 内省时刻 / 温柔拥抱 / 心灵触动 / 情绪释放 / 内心独白",
            "Image_Quality": "Soft focus dreamlike, Film grain, Mood lighting, Emotional Art, Therapeutic Vibe, Intimate Moment, Cinematic Feel, Sentimental, Mood Board",
        },
        "建筑/空间": {
            "Visual_Aesthetics": "线框图 / 结构逻辑 / 建筑解剖 / 建筑摄影 / 城市天际线 / 室内设计 / 透视法则 / 模型渲染 / 空间叙事 / 光影建筑",
            "Medium_and_Material": "线条画 / 技术绘图 / 建筑渲染 / 建筑图纸 / CAD 线条 / 模型材质 / 玻璃幕墙 / 钢结构 / 混凝土 / 清水砖墙",
            "Atmosphere_Setting": "精确 / 结构性 / 分析性 / 专业 / 空间感 / 建筑美学 / 城市脉络 / 设计思考 / 构造逻辑 / 场所精神",
            "Image_Quality": "Wireframe, Architectural Anatomy, Structural Logic, Architectural Sketch, Interior Design, Perspective Rendering, Blueprint, Cityscape, BIM Visualization",
        },
        "自然/户外": {
            "Visual_Aesthetics": "水彩晕染 / 植物插画 / 大自然纹理 / 森林系 / 生态美学 / 大地色系 / 树叶剪影 / 地形 mapping / 星空观测 / 海洋深潜",
            "Medium_and_Material": "和纸胶带 / 水彩纸纹理 / 植物标本压印 / 树皮纹理 / 石头肌理 / 贝壳光泽 / 羽毛轻柔 / 雪花晶体 / 沙粒质感 / 河流层叠",
            "Atmosphere_Setting": "清新 / 放松 / 户外探索 / 野趣 / 自然呼吸 / 天地壮阔 / 生态平衡 / 星辰大海 / 山川湖海 / 四季更迭",
            "Image_Quality": "Watercolor, Botanical Illustration, Nature Texture, Nature Sketch, Forest Vibe, Eco Style, Earth Tones, Organic Feel, Landscape Photography, Macro Nature",
        },
        "历史文化": {
            "Visual_Aesthetics": "复古印刷 / 博物馆修复风格 / 古典 mapping / 古籍线装 / 甲骨文 / 青铜器纹 / 丝绸之路 / 敦煌壁画 / 明清家具 / 传统纹样",
            "Medium_and_Material": "古籍纸张 / 铜版画质感 / 复古印章 / 竹简纹理 / 甲骨龟裂 / 青铜锈蚀 / 丝绸光泽 / 漆器质感 / 珐琅彩绘 / 石碑拓片",
            "Atmosphere_Setting": "沉淀 / 典雅 / 历史厚重 / 时光感 / 文化底蕴 / 匠人精神 / 传承之美 / 古今对话 / 文明印记 / 岁月痕迹",
            "Image_Quality": "Vintage Print, Sepia Tone, Classical Illustration, Antique Style, Retro Poster, Traditional Art, Heritage Feel, Museum Quality, Calligraphy",
        },
        "时尚/美妆": {
            "Visual_Aesthetics": "高级时装画 / 复古海报 / 奢侈品目录 / runway 时尚 / 设计师品牌 / 潮流穿搭 / 妆容特写 / 发型设计 / 配饰细节 / 时尚街拍",
            "Medium_and_Material": "glossy 杂志纸 / 烫金工艺 / 丝绸纹理 / 皮革压纹 / 金属扣件 / 水钻镶嵌 / 蕾丝薄纱 / 珍珠耳环 / 眼镜框 / 香水瓶",
            "Atmosphere_Setting": "优雅 / 精致 / 高级 / 都市感 / 时尚 icon / 潮流尖端 / 奢华感 / 名媛气质 / 街头潮流 / 设计师款 / 红毯造型",
            "Image_Quality": "Fashion Illustration, High-end Editorial, Luxury Vibe, Runway Shot, Designer Look, Makeup Art, Styling, Campaign Style, Portrait Photography",
        },
        "运动/健身": {
            "Visual_Aesthetics": "动态线稿 / 力量感几何 / 速度线元素 / 健身打卡 / 运动摄影 / 肌肉解剖 / 瑜伽舒展 / 跑步动感 / 极限运动 / 团队协作",
            "Medium_and_Material": "运动服面料纹理 / 橡胶质感 / 金属器械 / 杠铃铁块 / 瑜伽垫 / 跑鞋特写 / 汗水水滴 / 肌肉线条 / 心率监测 / 运动手表",
            "Atmosphere_Setting": "活力 / 力量 / 拼搏 / 热血 / 挑战自我 / 挥汗如雨 / 突破极限 / 团队精神 / 健康生活 / 运动美学 / 健身打卡",
            "Image_Quality": "Dynamic Line Art, Sports Photography, Energy Burst, Fitness Vibe, Action Shot, Athletic Style, Workout, Motion Blur, High Impact",
        },
        "亲子/儿童": {
            "Visual_Aesthetics": "童话绘本 / 卡通涂鸦 / 儿童简笔画 / 动物朋友 / 恐龙世界 / 公主王子 / 童趣涂色 / 拼贴童画 / 卡通 IP / 儿童插画",
            "Medium_and_Material": "彩色卡纸 / 蜡笔质感 / 手绘笔触 / 彩泥塑形 / 贴纸元素 / 拼贴碎片 / 毛毡材质 / 软绒玩具 / 积木块 / 糖果色块",
            "Atmosphere_Setting": "童真 / 欢乐 / 温馨 / 想象力 / 童话世界 / 亲子时光 / 成长记录 / 快乐童年 / 奇妙冒险 / 梦幻乐园",
            "Image_Quality": "Children's Book Illustration, Cartoon Style, Hand-drawn, Kids Art, Fairy Tale, Cute Character, Playful, Storybook Style, Whimsical",
        },
        "医疗/健康": {
            "Visual_Aesthetics": "医学插画 / 扁平化图标 / 健康科普 / 人体解剖 / 器官特写 / 手术室风格 / 养生保健 / 中医经络 / 药品特写 / 护士天使",
            "Medium_and_Material": "医用蓝绿 / 干净网格 / 科技医疗 / 听诊器 / 药丸胶囊 / 注射器 / 心电图 / 医院白 / 手术灯 / 康复器材",
            "Atmosphere_Setting": "专业 / 信任 / 洁净 / 关怀 / 健康守护 / 医者仁心 / 预防保健 / 康复希望 / 生命科学 / 医疗关怀",
            "Image_Quality": "Medical Illustration, Flat Icon, Clean Healthcare, Anatomical Art, Health Icon, Clinical Style, Hospital Vibe, Wellness Aesthetic, Scientific Precision",
        },
        "影视/娱乐": {
            "Visual_Aesthetics": "电影海报风格 / 剧照拼接 / 明星效应 / 预告片感 / 票房号召 / 导演风格 / 角色海报 / 经典镜头 / 票房大字 / 弹幕互动",
            "Medium_and_Material": "聚光灯效果 / 胶片颗粒 / 字幕条 / 电影胶片 / 导演椅 / 场记板 / 摄像机 / 放映机 / 红毯质感 / 明星肖像",
            "Atmosphere_Setting": "戏剧张力 / 明星感 / 娱乐氛围 / 票房冠军 / 口碑佳作 / 热门 IP / 追剧日常 / 综艺欢乐 / 影视资讯 / 娱乐八卦",
            "Image_Quality": "Movie Poster, Cinematic, Entertainment Editorial, Film Still, Premiere Vibe, Red Carpet, Celebrity Style, Pop Culture, Blockbuster",
        },
        "宠物/萌宠": {
            "Visual_Aesthetics": "温馨治愈系 / 卡通 Q 版 / 暖色调插画 / 萌宠大头 / 动物朋友 / 毛孩子日常 / 喵星人 / 汪星人 / 宠物写真 / 动物拟人",
            "Medium_and_Material": "毛绒质感 / 柔和阴影 / 萌系笔触 / 毛球效果 / 肉垫特写 / 尾巴摇摆 / 耳朵竖立 / 萌眼大眼 / 蝴蝶结项圈 / 宠物玩具",
            "Atmosphere_Setting": "温暖 / 陪伴 / 治愈 / 欢乐 / 毛孩子 / 宠物情缘 / 铲屎官 / 萌宠日常 / 动物伙伴 / 幸福时光",
            "Image_Quality": "Cute Cartoon, Kawaii Style, Warm Illustration, Pet Portrait, Cute Animal, Adorable Vibe, Pet Love, Fluffy Texture, Pet Photography",
        },
        "传统文化/国风": {
            "Visual_Aesthetics": "水墨画 / 工笔画 / 新中式美学 / 山水意境 / 诗词意境 / 古典纹样 / 传统节日 / 汉服文化 / 书法意境 / 瓷器美学",
            "Medium_and_Material": "宣纸纹理 / 墨迹晕染 / 朱砂红点缀 / 竹简 / 团扇 / 屏风 / 古典家具 / 传统灯具 / 刺绣丝绸 / 青铜器",
            "Atmosphere_Setting": "古典 / 雅致 / 国风意境 / 文化底蕴 / 诗意东方 / 传统韵味 / 古今融合 / 东方美学 / 匠心传承 / 文化自信",
            "Image_Quality": "Chinese Ink Painting, Gongbi, Traditional Elegance, Shan Shui, Classical Chinese, Oriental Art, Traditional Vibe, East Meets West",
        },
        "金融/投资": {
            "Visual_Aesthetics": "数据图表风 / 财富可视化 / 精英感 / 股票走势 / 投资理财 / 财富自由 / 金钱符号 / 银行金库 / 财富增值 / 财务规划",
            "Medium_and_Material": "金属质感 / 渐变蓝 / 玻璃拟态 / 金币光泽 / 合同文件 / 电脑数据 / 财务报表 / 保险柜 / 计算器 / 财富符号",
            "Atmosphere_Setting": "专业 / 可靠 / 高端 / 数据驱动 / 财富增长 / 价值投资 / 风险控制 / 资产配置 / 财务自由 / 精英思维",
            "Image_Quality": "Data Visualization, Fintech Style, Premium Finance, Investment Chart, Wealth Management, Professional Finance, Crypto Style, Bloomberg Terminal",
        },
        "环保/可持续": {
            "Visual_Aesthetics": "自然系扁平 / 绿叶纹理 / 地球关怀 / 环保插画 / 可持续设计 / 生态文明 / 绿色生活 / 循环经济 / 碳中和 / 环保行动",
            "Medium_and_Material": "再生纸质感 / 植物染色 / 环保油墨 / 树叶脉络 / 地球纹理 / 回收标志 / 太阳能板 / 风力发电机 / 竹制品 / 天然纤维",
            "Atmosphere_Setting": "清新 / 希望 / 责任感 / 自然 / 绿色地球 / 环保意识 / 生态平衡 / 低碳生活 / 可持续未来 / 环境守护",
            "Image_Quality": "Eco-friendly Flat, Green Design, Sustainable Vibe, Environmental Art, Nature Protection, Green Living, Earth Tone, Organic Pattern",
        },
        "节日/庆典": {
            "Visual_Aesthetics": "节日氛围 / 欢乐配色 / 装饰元素 / 生日派对 / 新年快乐 / 圣诞特辑 / 春节喜庆 / 婚礼浪漫 / 周年纪念 / 节日祝福",
            "Medium_and_Material": "彩带 / 烟花纹理 / 闪烁效果 / 气球漂浮 / 蜡烛光晕 / 红包金袋 / 灯笼高挂 / 彩旗飘扬 / 蛋糕装饰 / 礼物盒",
            "Atmosphere_Setting": "喜庆 / 热闹 / 温馨 / 团聚 / 节日欢乐 / 阖家团圆 / 祝福满满 / 美好时刻 / 庆祝时刻 / 难忘回忆",
            "Image_Quality": "Festival Decoration, Celebration Graphics, Festive Mood, Holiday Vibe, Party Style, Celebration Art, Party Confetti, Event Photography",
        },
        "职场/效率": {
            "Visual_Aesthetics": "Notion 极简 / 商务扁平 / 效率工具风 / 时间管理 / 番茄工作法 / OKR 目标 / 项目管理 / 会议纪要 / 任务清单 / 职场技能",
            "Medium_and_Material": "简洁网格 / 高亮标签 / 清晰层级 / 待办清单 / 日历视图 / 看板风格 / 进度条 / 复选框 / 快捷键 / 效率工具",
            "Atmosphere_Setting": "专业 / 简洁 / 高效 / 结构化 / 目标导向 / 任务管理 / 职场进阶 / 时间管理 / 效率提升 / 成果导向",
            "Image_Quality": "Minimalist UI, Business Flat, Productivity Style, 效率工具，看板风格，日程管理，任务管理，效率美学，Dashboard Style, Clean Workspace",
        },
        "科幻/太空": {
            "Visual_Aesthetics": "行星轨道 / 星空背景 / 未来科技 / 宇宙深空 / 外星文明 / 太空站 / 宇航员 / 火箭发射 / 星际旅行 / 平行宇宙",
            "Medium_and_Material": "星空纹理 / 金属面板 / 全息投影 / 星球表面 / 太空舱 / 机械臂 / 陨石坑 / 星云气体 / 量子场 / 能量晶体",
            "Atmosphere_Setting": "神秘 / 宏大 / 探索 / 未来感 / 宇宙奥秘 / 星际探索 / 科技前沿 / 人类未来 / 太空梦想 / 星际文明",
            "Image_Quality": "Space Illustration, Sci-Fi, Cosmic Atmosphere, Planetary Art, Galactic Vibe, Futuristic Space, Deep Space, Nebula, Astronaut",
        },
        "咖啡/饮品": {
            "Visual_Aesthetics": "手冲美学 / 温暖蒸汽 / 咖啡馆氛围 / 拉花艺术 / 咖啡豆特写 / 下午茶时光 / 饮品特调 / 咖啡文化 / 慢生活 / 品味时光",
            "Medium_and_Material": "咖啡渍纹理 / 木质桌面 / 复古菜单 / 咖啡杯 / 咖啡豆 / 奶泡拉花 / 糖罐 / 托盘 / 杯垫 / 咖啡机",
            "Atmosphere_Setting": "惬意 / 慢生活 / 温暖 / 品味 / 咖啡时光 / 下午茶 / 休闲舒适 / 都市小憩 / 香气四溢 / 品味生活",
            "Image_Quality": "Coffee Shop Aesthetic, Warm Tones, Cozy Vibe, Café Style, Latte Art, Warm Interior, Coffee Culture, Steam Effect",
        },
    }

    STYLE_CATEGORIES = list(STYLE_REFERENCES.keys())

    PROMPT_TEMPLATE = """
You are an expert visual design consultant with creative freedom. Analyze the infographic topic and content description, then create a CUSTOMIZED style recommendation.

**Available Base Style Categories (for reference):**
{style_categories}

**Input:**
- Topic: {topic}
- Content Description: {content_description}

**Your Task:**
1. Analyze the topic and content to understand the subject matter, target audience, and desired emotional impact
2. Choose the MOST APPROPRIATE base style category from the list above (or create a new hybrid style if none fits)
3. **Creatively expand and customize** the style keywords:
   - If a base style fits well: Select it, then ADD 3-5 new creative keywords that blend the base style with the specific content
   - If no base style fits perfectly: Create a completely NEW style description by combining elements from multiple categories or inventing fresh concepts
4. Provide reasoning for your creative choices

**Creative Guidelines:**
- **联想扩展 (Associate & Expand)**: Combine keywords from different base styles to create unique aesthetics
- **风格融合 (Style Fusion)**: Blend the base style with content-specific elements
- **创意发挥 (Creative Expression)**: Don't hesitate to invent new descriptive terms
- **保持连贯 (Stay Coherent)**: Ensure all fields work together harmoniously

**Output JSON (pure JSON only, no markdown):**
```json
{{
  "base_style": "<selected base category or 'custom' if invented>",
  "style_name": "<final style name - can be the base name or a new creative name>",
  "confidence": <0.0-1.0 float>,
  "reasoning": "<brief explanation of your creative choices>",
  "Visual_Aesthetics": "<3-8 style keywords - can include base keywords + new creative ones>",
  "Medium_and_Material": "<3-8 material/texture keywords - expand with content-specific textures>",
  "Atmosphere_Setting": "<3-8 atmosphere keywords - blend base atmosphere with content mood>",
  "Image_Quality": "<4-10 English style keywords for AI image generators>"
}}
```
"""

    def __init__(self, llm_serving: LLMServingABC):
        self.logger = get_logger()
        self.llm_serving = llm_serving

    @staticmethod
    def get_desc(lang: str = "zh"):
        if lang == "zh":
            return (
                "使用 LLM 根据 topic 和 content_description 智能选择并创建设计风格。\n"
                "LLM 可以选择现有风格并扩充关键词，或创造全新风格。\n"
                "采用批量处理模式，所有 prompts 一次性发送以提高效率。\n"
                "输入参数：\n"
                "- llm_serving: LLM 服务对象\n"
                "- input_topic_key: 输入主题字段名\n"
                "- input_content_key: 输入内容描述字段名\n"
                "- output_key: 输出字段名（默认 'selected_style'）\n"
            )
        else:
            return "Uses LLM to select and customize style reference with creative keyword expansion (batch processing)."

    def _clean_json_output(self, text: str) -> str:
        """Clean LLM output, remove Markdown code block markers"""
        if not text or not isinstance(text, str):
            return ""
        cleaned = re.sub(r"^```\s*json\s*\n?", "", text, flags=re.IGNORECASE)
        cleaned = re.sub(r"\n?```$", "", cleaned, flags=re.IGNORECASE)
        cleaned = cleaned.strip()
        return cleaned

    def _get_default_result(self) -> dict:
        """Return default style result when LLM fails"""
        return {
            "base_style": "设计/艺术",
            "style_name": "设计/艺术",
            "confidence": 0.3,
            "reasoning": "LLM 调用失败，使用默认风格",
            "Visual_Aesthetics": self.STYLE_REFERENCES["设计/艺术"][
                "Visual_Aesthetics"
            ],
            "Medium_and_Material": self.STYLE_REFERENCES["设计/艺术"][
                "Medium_and_Material"
            ],
            "Atmosphere_Setting": self.STYLE_REFERENCES["设计/艺术"][
                "Atmosphere_Setting"
            ],
            "Image_Quality": self.STYLE_REFERENCES["设计/艺术"]["Image_Quality"],
        }

    def _parse_llm_result(self, cleaned: str, row_idx: int) -> dict:
        """Parse LLM output and validate result"""
        try:
            result = json.loads(cleaned)

            # Validate required fields
            required_fields = [
                "style_name",
                "Visual_Aesthetics",
                "Medium_and_Material",
                "Atmosphere_Setting",
                "Image_Quality",
            ]
            for field in required_fields:
                if field not in result:
                    self.logger.warning(f"Row {row_idx}: Missing field: {field}")
                    return self._get_default_result()

            # Ensure base_style exists
            if "base_style" not in result:
                result["base_style"] = "custom"

            # Ensure confidence exists
            if "confidence" not in result:
                result["confidence"] = 0.7

            # Ensure reasoning exists
            if "reasoning" not in result:
                result["reasoning"] = "LLM 生成的自定义风格"

            return result

        except json.JSONDecodeError as e:
            self.logger.warning(
                f"Row {row_idx}: JSON decode error: {e}, raw output: {cleaned[:300]}"
            )
            return self._get_default_result()

    def run(
        self,
        storage: DataFlowStorage,
        input_topic_key: str = "topic",
        input_content_key: str = "content_description",
        output_key: str = "selected_style",
    ):
        """
        Select and customize style reference for each row using LLM (BATCH PROCESSING)

        All prompts are prepared first, then sent to LLM in one batch for efficiency.

        Args:
            storage: DataFlowStorage instance
            input_topic_key: Input topic field name
            input_content_key: Input content description field name
            output_key: Output field name (defaults to "selected_style")

        Returns:
            output_key: The output field name
        """
        self.output_key = output_key
        self.logger.info(f"Running {self.__class__.__name__}...")

        # Read data
        dataframe: pd.DataFrame = storage.read("dataframe")
        self.logger.info(f"Loaded dataframe with {len(dataframe)} rows")

        # Step 1: Prepare all prompts first
        llm_inputs = []
        input_indices = []

        for index, row in dataframe.iterrows():
            # Get topic
            topic = row.get(input_topic_key, {})
            if isinstance(topic, dict):
                topic = topic.get("title", "")
            elif not isinstance(topic, str):
                topic = str(topic)

            # Get content description
            content_description = row.get(input_content_key, "")
            if not isinstance(content_description, str):
                content_description = str(content_description)

            # Format prompt
            style_categories = "\n".join(self.STYLE_CATEGORIES)
            prompt = self.PROMPT_TEMPLATE.format(
                style_categories=style_categories,
                topic=topic,
                content_description=content_description,
            )

            llm_inputs.append(prompt)
            input_indices.append(index)

        self.logger.info(f"Prepared {len(llm_inputs)} prompts for batch processing")

        # Step 2: Send ALL prompts to LLM in one batch
        try:
            self.logger.info("Sending batch request to LLM...")
            generated_outputs = self.llm_serving.generate_from_input(
                user_inputs=llm_inputs,
                system_prompt="Output pure JSON only. Do not include any text outside the JSON. Be creative and expand keywords.",
                json_schema=None,
            )
            self.logger.info(
                f"Batch LLM response received: {len(generated_outputs)} outputs"
            )
        except Exception as e:
            self.logger.error(f"Batch LLM call failed: {e}")
            # Fallback: all rows get default result
            generated_outputs = [""] * len(llm_inputs)

        # Step 3: Parse all results
        results = []
        for i, output in enumerate(generated_outputs):
            original_idx = input_indices[i]

            if not output or not isinstance(output, str):
                output = ""

            cleaned = self._clean_json_output(output)

            if not cleaned:
                # Empty output, use default
                results.append(self._get_default_result())
                self.logger.debug(
                    f"Row {original_idx}: Empty LLM output, using default style"
                )
            else:
                result = self._parse_llm_result(cleaned, original_idx)
                results.append(result)

                self.logger.debug(
                    f"Row {original_idx}: Style='{result['style_name']}' "
                    f"(base='{result.get('base_style', 'custom')}', confidence: {result.get('confidence', 0):.2f})"
                )

        # Step 4: Update dataframe
        if len(results) == 0:
            self.logger.error("No valid style selections generated")
            dataframe = dataframe.head(0)
        else:
            dataframe[self.output_key] = results

        # Save
        output_file = storage.write(dataframe)
        self.logger.info(
            f"Saved {len(dataframe)} rows with customized style selections to {output_file}"
        )

        return self.output_key
