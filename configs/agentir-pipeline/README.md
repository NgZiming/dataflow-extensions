# AgentIR-Aligned Pipeline Capability Plan

**Last Updated:** 2026-04-28  
**Based on:** AgentIR paper (arXiv:2603.04384v3) + Current Pipeline Analysis

---

## Pipeline Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  PHASE 1: SYNTHESIS (seed-trajectory-synthesis-v3.yaml)                      │
│  Purpose: 合成任务定义 + Milestone 规划（不涉及实际执行）                       │
│  Output: 任务 JSON 包含 question, milestones, 预期推理模式                      │
└─────────────────────────────────────────────────────────────────────────────┘
                                    ↓
┌─────────────────────────────────────────────────────────────────────────────┐
│  PHASE 2: EXECUTION (seed-trajectory-execution.yaml)                         │
│  Purpose: 实际执行任务，生成完整对话轨迹                                       │
│  Output: 完整 trajectory + 检索点标注 + 推理轨迹捕获                          │
└─────────────────────────────────────────────────────────────────────────────┘
                                    ↓
┌─────────────────────────────────────────────────────────────────────────────┐
│  PHASE 3: CLEANING (trajectory-cleaning.yaml)                                │
│  Purpose: 精炼轨迹，提取逻辑骨架，转换为 AgentIR 训练格式                        │
│  Output: 精炼后的 trajectory + logic_skeleton + retrieval_points 标注         │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Phase 1: Synthesis Pipeline Capabilities

**文件:** `/workspace/dataflow-extensions/configs/seed-trajectory-synthesis-v3.yaml`

**核心职责:** 生成任务定义和里程碑规划，**不涉及实际执行**

### 1.1 现有能力 (Already Implemented)
| Operator | 功能 | AgentIR 相关性 |
|----------|------|--------------|
| `op_task_synthesis` | 从种子数据合成任务问题 | ⚠️ 部分对齐（需要增强推理模式要求） |
| `op_milestone_synthesis` | 生成 3-5 个递进里程碑 | ✅ 基础对齐（milestones 是推理轨迹的骨架） |
| `op_task_quality_filter` | 6 维度质量评估 | ⚠️ 部分对齐（需要添加推理模式多样性检查） |

### 1.2 新增能力规划 (New Capabilities)

#### **Capability A: Retrieval Point Pre-annotation (在合成阶段预标注预期检索点)**

**目标:** 在 milestone 中预先定义每个阶段**预期会触发检索的时刻**和**预期的推理模式**

**实现位置:** 修改 `op_milestone_synthesis` 的 prompt

**新增字段:**
```json
{
  "milestones": [
    {
      "stage": 1,
      "goal": "找到 X 的具体信息",
      "success_criteria": "...",
      "required_clues": ["线索 A", "线索 B"],
      
      // ===== 新增：AgentIR 对齐字段 =====
      "expected_retrieval_point": {
        "reasoning_pattern": "initial_exploration",  // 或：gap_identification, hypothesis_testing, course_correction
        "reasoning_template": "我需要查找关于{entity}的{attribute}信息，以验证{hypothesis}...",
        "expected_query_features": ["具体实体名", "时间范围", "属性类型"],
        "oracle_reranker_context": {
          "global_goal": "完整任务目标",
          "current_state": "初始状态，无先前发现",
          "expected_doc_features": ["权威来源", "时效性标记", "具体数值"]
        }
      }
    },
    {
      "stage": 2,
      "goal": "验证 Stage 1 的发现",
      "success_criteria": "...",
      
      // ===== 新增：AgentIR 对齐字段 =====
      "expected_retrieval_point": {
        "reasoning_pattern": "hypothesis_testing",
        "reasoning_template": "在 Stage 1 我发现了{finding}，现在我需要验证{hypothesis}是否成立...",
        "expected_query_features": ["验证性关键词", "对比性术语"],
        "oracle_reranker_context": {
          "global_goal": "完整任务目标",
          "current_state": "已有 Stage 1 的发现：{finding}",
          "expected_doc_features": ["验证性证据", "反例", "权威引用"]
        }
      }
    }
  ]
}
```

**Prompt 修改示例:**
```yaml
# 在 op_milestone_synthesis 的 prompt_template 中添加：

### 4. 检索点预标注 (Retrieval Point Pre-annotation)
对于每个 milestone，你需要预先定义：

1. **预期推理模式**（必须选择其一）：
   - `initial_exploration`: 初始探索阶段，Agent 首次搜索某主题
   - `gap_identification`: 发现信息缺口，需要补充特定信息
   - `hypothesis_testing`: 基于先前发现形成假设，需要验证
   - `course_correction`: 发现先前路径错误，需要调整方向

2. **推理轨迹模板**：
   为每个检索点提供预期的推理轨迹模板，格式：
   "在{previous_stage}我发现了{finding}，现在我需要{current_goal}，因此我将搜索{query}..."

3. **Oracle Reranker 上下文**：
   定义在该检索点，什么样的文档应该被优先考虑：
   - global_context: 完整任务目标
   - current_state: 当前已知的信息状态
   - expected_doc_features: 期望的文档特征列表
```

---

#### **Capability B: Reasoning Pattern Diversity Enforcement (推理模式多样性强制)**

**目标:** 确保合成的任务能够产生**多样化的推理模式**，避免所有检索点都是同一种类型

**实现位置:** 修改 `op_task_quality_filter`

**新增评估维度:**
```json
{
  "reasoning_pattern_diversity": {
    "reasoning": "分析 milestones 的 expected_retrieval_point 中推理模式的分布",
    "rating": "very poor | poor | average | good | excellent",
    "pattern_count": 3,  // 实际出现的推理模式数量
    "pattern_distribution": {
      "initial_exploration": 1,
      "gap_identification": 1,
      "hypothesis_testing": 1,
      "course_correction": 0
    }
  },
  "overall_score": 4.2,
  "recommendation": "accept"
}
```

**评估规则:**
- `very poor`: 所有 milestones 使用同一种推理模式
- `poor`: 只有 2 种推理模式，且分布不均
- `average`: 2-3 种推理模式，分布基本均匀
- `good`: 3-4 种推理模式，分布均匀
- `excellent`: 4 种推理模式全部出现，且每种至少 1 次

**Prompt 修改:**
```yaml
### 7. 推理模式多样性 (Reasoning Pattern Diversity) - 新增维度
**评估内容**: milestones 中 expected_retrieval_point 的推理模式是否多样化。

**评分指南**:
- **very poor**: 所有 milestones 使用同一种推理模式（如全部是 initial_exploration）
- **poor**: 只有 2 种推理模式，且某一种占比 >70%
- **average**: 2-3 种推理模式，分布基本均匀
- **good**: 3-4 种推理模式，分布均匀
- **excellent**: 4 种推理模式全部出现

**强制规则**:
- 如果 reasoning_pattern_diversity 为 very poor 或 poor → recommendation = "reject"
- 至少需要 3 种不同的推理模式才能被 accept
```

---

#### **Capability C: Oracle Reranker Simulation (Oracle 重排序器模拟)**

**目标:** 在合成阶段就为每个检索点生成**正负样本文档的特征描述**，用于后续训练数据标注

**实现位置:** 新增 Operator `op_oracle_reranker_simulation`，放在 `op_milestone_synthesis` 之后

**新增 Operator:**
```yaml
op_oracle_reranker_simulation:
  type: FormatStrPromptedGenerator
  serving: qwen3_5_122b
  params:
    system_prompt: "你是一个 Oracle Reranker 模拟器，负责为检索点生成监督信号。"
    prompt_template: |
      ## 任务
      基于提供的 milestones 和 expected_retrieval_point，模拟 Oracle Reranker 的行为：
      
      对于每个检索点：
      1. 生成 3-5 个"理想正样本"的文档特征描述（应该被排在前面的文档）
      2. 生成 3-5 个"陷阱负样本"的文档特征描述（对子查询相关但对全局目标无关）
      
      ## 输入
      - Global Question: {question}
      - Milestones: {milestones}
      
      ## 输出格式
      {
        "oracle_labels": [
          {
            "retrieval_point_id": "milestone_1_retrieval",
            "positive_samples": [
              {
                "doc_feature_description": "包含{具体实体}的{权威来源}，明确提到{关键属性}，时间范围为{时间}",
                "rationale": "该文档直接回答了 global question 的核心问题"
              }
            ],
            "negative_samples": [
              {
                "doc_feature_description": "包含{相关实体}但讨论的是{错误上下文}，虽然对子查询相关但对全局目标无关",
                "rationale": "该文档对子查询 q_t 相关，但与 global goal Q 不一致"
              }
            ]
          }
        ]
      }
  keys:
    input:
      input_question_key: "synthesized_task.question"
      input_milestones_key: "milestones"
    output:
      output_key: "oracle_reranker_labels"
```

**用途:** 这些标签可以用于：
1. 在执行阶段，当 Agent 实际检索时，对比实际检索结果与 Oracle 期望
2. 训练 AgentIR 嵌入模型时的监督信号

---

## Phase 2: Execution Pipeline Capabilities

**文件:** `/workspace/dataflow-extensions/configs/seed-trajectory-execution.yaml`

**核心职责:** 实际执行任务，生成完整的对话轨迹

### 2.1 现有能力 (Already Implemented)
| Operator | 功能 | AgentIR 相关性 |
|----------|------|--------------|
| `op_trajectory_generator` | 调用 OpenClaw 执行任务，生成完整轨迹 | ⚠️ 部分对齐（需要捕获推理轨迹） |
| `op_trajectory_format_converter` | 转换为训练格式 | ⚠️ 部分对齐（需要添加检索点标注） |

### 2.2 新增能力规划 (New Capabilities)

#### **Capability D: Reasoning Trace Capture (推理轨迹捕获)**

**目标:** 在轨迹生成过程中，**显式捕获每次检索前的推理轨迹**

**实现位置:** 修改 `op_trajectory_generator` 的 verification prompt 或新增 Operator

**方法 1: 修改 OpenClaw 的 verification prompt**
```yaml
# 在 op_trajectory_generator 的 verification_prompt_template 中添加：

## 重要：推理轨迹记录
在每次调用 search/retrieval 工具前，Agent 必须：
1. 明确陈述当前的推理状态（"我现在知道 X，但我还需要 Y..."）
2. 说明本次检索的目的（"我将搜索 Z 来验证/发现/确认..."）
3. 形成可追溯的推理链

Verifier 需要检查：
- Agent 是否在检索前有清晰的推理陈述？
- 推理陈述是否包含：先前发现 + 当前缺口 + 检索目的？
```

**方法 2: 新增后处理 Operator**
```yaml
op_retrieval_point_annotator:
  type: FormatStrPromptedGenerator
  serving: qwen3_5_122b
  params:
    system_prompt: "你是一个轨迹分析专家，负责从完整轨迹中提取检索点和推理轨迹。"
    prompt_template: |
      ## 任务
      分析提供的完整轨迹，提取所有检索点（retrieval points）及其对应的推理轨迹。
      
      ## 输入
      - 完整轨迹：{full_trajectory}
      - 预期 milestones: {milestones}（来自合成阶段）
      
      ## 提取规则
      对于轨迹中的每次 search/retrieval 工具调用：
      1. 定位该调用前的 N 轮对话（通常是 1-3 轮）
      2. 提取 Agent 的推理陈述作为 reasoning_trace
      3. 分类推理模式：[initial_exploration | gap_identification | hypothesis_testing | course_correction]
      4. 提取实际的查询 query
      5. 对比合成阶段的 expected_retrieval_point，检查是否一致
      
      ## 输出格式
      {
        "extracted_retrieval_points": [
          {
            "turn_id": 8,
            "milestone_stage": 2,
            "reasoning_trace": "在 Stage 1 我发现了 composer X 获得了 Grammy，现在我需要验证他是否在 2010 年代在小型工作室创作过 progressive house 音乐。",
            "reasoning_pattern": "hypothesis_testing",
            "actual_query": "composer X progressive house 2010s backroom studio",
            "matches_expected": true,
            "expected_pattern": "hypothesis_testing",
            "deviation_analysis": "实际推理模式与预期一致，但查询更具体"
          }
        ],
        "reasoning_pattern_distribution": {
          "initial_exploration": 1,
          "gap_identification": 2,
          "hypothesis_testing": 3,
          "course_correction": 1
        }
      }
  keys:
    input:
      input_trajectory_key: "generated_trajectory"
      input_milestones_key: "task.milestones"
    output:
      output_key: "retrieval_points_annotation"
```

---

#### **Capability E: Mid-Trajectory Intervention (中期干预)**

**目标:** 在轨迹生成的中期（如 turn 20-30），引入**Unexpected Turn**来诱导 `course_correction` 推理模式

**实现位置:** 修改 `op_trajectory_generator` 的 verification prompt

**新增逻辑:**
```yaml
# 在 op_trajectory_generator 的 verification_prompt_template 中添加：

## 中期干预机制 (Mid-Trajectory Intervention)

当交互轮数达到 20-30 轮时，Verifier 应该考虑引入以下类型的干预：

1. **Constraint Shift（约束变化）**:
   - "我刚刚发现我们之前使用的 API 已经 deprecated 了，请找替代方案"
   - "我改变主意了，现在更关注 X 而不是 Y"

2. **Error Discovery（错误发现）**:
   - "我怀疑我们在第 N 轮的理解有误，能否重新验证一下？"
   - "我发现了一个矛盾：A 说 X，但 B 说 not-X"

3. **New Information（新信息注入）**:
   - "我刚找到一份新文档，里面提到 Z，这对我们的任务有什么影响？"

**干预目标:**
- 强制 Agent 进行 course_correction 推理
- 增加轨迹的多样性和真实感
- 生成更有价值的训练数据（处理错误的轨迹）

**输出要求:**
- 如果引入了干预，必须在 feedback 中明确说明干预类型
- 在轨迹中标记干预点，便于后续分析
```

---

#### **Capability F: Intermediate State Logging (中间状态日志)**

**目标:** 定期记录 Agent 的**中间推理状态**，便于后续分析推理轨迹的演进

**实现位置:** 新增 Operator `op_intermediate_state_logger`

```yaml
op_intermediate_state_logger:
  type: FormatStrPromptedGenerator
  serving: qwen3_5_122b
  params:
    prompt_template: |
      ## 任务
      在轨迹的关键节点（每 5-10 轮），总结 Agent 当前的推理状态。
      
      ## 输入
      - 当前轨迹片段：{trajectory_fragment}
      - 当前轮数：{current_turn}
      - 预期 milestones: {milestones}
      
      ## 输出格式
      {
        "state_checkpoint": {
          "turn_id": 10,
          "completed_milestones": [1],
          "current_milestone": 2,
          "key_discoveries": [
            "发现 X 获得了 2012 年 Grammy",
            "发现 X 在 2010-2015 年间活跃",
            "发现 progressive house 是可能的风格"
          ],
          "open_questions": [
            "X 是否在小型工作室创作过音乐？",
            "是否有具体的 backroom 录音证据？"
          ],
          "current_hypothesis": "X 可能在 backroom studio 创作过 progressive house",
          "next_retrieval_plan": "搜索 'X backroom studio recording 2010s'"
        }
      }
  keys:
    input:
      input_trajectory_key: "generated_trajectory"
      input_milestones_key: "task.milestones"
    output:
      output_key: "state_checkpoints"
```

**用途:**
- 为 AgentIR 训练提供结构化的推理状态序列
- 便于分析推理轨迹的演进模式

---

## Phase 3: Cleaning Pipeline Capabilities

**文件:** `/workspace/dataflow-extensions/configs/trajectory-cleaning.yaml`

**核心职责:** 精炼轨迹，提取逻辑骨架，转换为 AgentIR 训练格式

### 3.1 现有能力 (Already Implemented)
| Operator | 功能 | AgentIR 相关性 |
|----------|------|--------------|
| `op_hard_cleaning` | 确定性清洗（删除系统消息等） | ⚠️ 基础功能 |
| `op_content_compression` | Token 级压缩 | ⚠️ 基础功能 |
| `op_soft_refinement` | 语义精炼，删除冗余 | ⚠️ 部分对齐（可能误删推理轨迹） |
| `op_quality_audit` | 质量审计 | ⚠️ 部分对齐（需要添加 AgentIR 指标） |

### 3.2 新增能力规划 (New Capabilities)

#### **Capability G: Logical Skeleton Extraction (逻辑骨架提取)**

**目标:** 将精炼后的轨迹转换为**结构化的逻辑骨架**（Observation→Hypothesis→Action→Result）

**实现位置:** 新增 Operator `op_logic_skeleton_extractor`，放在 `op_soft_refinement` 之后

```yaml
op_logic_skeleton_extractor:
  type: FormatStrPromptedGenerator
  serving: qwen3_5_122b
  params:
    system_prompt: "你是一个逻辑骨架提取专家，负责将对话轨迹转换为结构化的推理图。"
    prompt_template: |
      ## 任务
      分析精炼后的轨迹，提取每个 milestone 阶段的逻辑骨架。
      
      ## 输入
      - 精炼轨迹：{refined_trajectory}
      - 检索点标注：{retrieval_points_annotation}（来自执行阶段）
      - 预期 milestones: {milestones}
      
      ## 提取规则
      对于每个 milestone 阶段，提取一个或多个推理循环（reasoning cycles）：
      
      每个推理循环包含：
      1. **Observation**: 从先前检索/执行中获得的具体发现
      2. **Hypothesis**: 基于观察形成的假设或推断
      3. **Action**: 为验证假设采取的检索/执行行动
      4. **Result**: 行动的结果（验证成功/失败/部分成功）
      5. **Refinement**: 结果如何更新推理状态，导向下一个循环
      
      ## 输出格式
      {
        "logic_skeleton": [
          {
            "milestone_stage": 2,
            "cycles": [
              {
                "cycle_id": "stage2_cycle1",
                "observation": "在 Stage 1 发现 composer X 获得了 2012 年 Grammy",
                "hypothesis": "Composer X 可能在 2010 年代在小型工作室创作过 progressive house 音乐",
                "action": "搜索 'composer X progressive house 2010s backroom studio'",
                "result": "找到专辑 Y，由 X 创作，类型为 progressive house，录制于 2013 年",
                "result_validation": "hypothesis_partially_confirmed",
                "refinement": "假设部分确认，现在需要验证录音地点是否为 backroom studio"
              },
              {
                "cycle_id": "stage2_cycle2",
                "observation": "专辑 Y 的录制地点信息不明确",
                "hypothesis": "可能需要查找 X 的访谈或传记来获取录音地点信息",
                "action": "搜索 'composer X interview 2013 recording location'",
                "result": "找到访谈，X 提到'那段时间我大部分时间都在家里的地下室工作室录音'",
                "result_validation": "hypothesis_confirmed",
                "refinement": "假设确认，'backroom studio'对应'home basement studio'，可以进入 Stage 3"
              }
            ]
          }
        ],
        "skeleton_statistics": {
          "total_cycles": 5,
          "avg_cycles_per_milestone": 1.7,
          "confirmation_rate": 0.8,  # 假设被确认的比例
          "course_correction_count": 1  # 发生方向调整的次数
        }
      }
  keys:
    input:
      input_trajectory_key: "soft_refined_full"
      input_retrieval_points_key: "retrieval_points_annotation"
      input_milestones_key: "task.milestones"
    output:
      output_key: "logic_skeleton"
```

**用途:**
- 直接用于 AgentIR 训练的结构化推理数据
- 比原始对话更密集、更高效的训练样本

---

#### **Capability H: Reasoning Density Measurement (推理密度测量)**

**目标:** 量化轨迹的**推理密度**，用于筛选高质量数据

**实现位置:** 修改 `op_quality_audit`

**新增评估指标:**
```json
{
  "audit": {
    "status": "PASS",
    "reasoning": "..."
  },
  "evaluation": {
    "completeness": {...},
    "conciseness": {...},
    "skill_usage_accuracy": {...},
    "skill_usage_norm_compliance": {...},
    
    // ===== 新增：AgentIR 对齐指标 =====
    "reasoning_quality": {
      "reasoning_density": 0.75,  // 推理轮次 / 总轮次
      "pattern_diversity": 3,  // 出现的推理模式数量
      "hypothesis_confirmation_rate": 0.8,  // 假设被确认的比例
      "course_correction_count": 1,  // 方向调整次数
      "rating": "excellent"
    },
    "agentir_alignment": {
      "retrieval_points_extracted": 8,
      "reasoning_traces_valid": 7,  // 符合 AgentIR 格式要求的推理轨迹数量
      "oracle_consistency": 0.85,  // 实际检索与 Oracle 期望的一致性
      "rating": "good"
    }
  }
}
```

**评估规则:**
```yaml
### 7. 推理质量 (Reasoning Quality) - 新增维度
**评估内容**: 轨迹中推理轨迹的质量和密度。

**推理密度计算**:
- reasoning_density = (包含清晰推理的轮次) / (总轮次)
- 推理轮次定义：Agent 明确陈述"我发现 X，因此我推断 Y，接下来我将 Z"

**评分指南**:
- **very poor**: reasoning_density < 0.3，大部分轮次是简单的工具调用无推理
- **poor**: 0.3 ≤ reasoning_density < 0.5
- **average**: 0.5 ≤ reasoning_density < 0.7
- **good**: 0.7 ≤ reasoning_density < 0.85
- **excellent**: reasoning_density ≥ 0.85

**模式多样性要求**:
- 至少需要 3 种不同的推理模式才能为 good 或更高

### 8. AgentIR 对齐度 (AgentIR Alignment) - 新增维度
**评估内容**: 轨迹是否符合 AgentIR 训练数据的要求。

**评分指南**:
- **very poor**: 无法提取有效的 reasoning traces
- **poor**: 只有 1-2 个有效的 retrieval points
- **average**: 3-5 个有效的 retrieval points，但缺少 oracle consistency
- **good**: 5-8 个有效的 retrieval points，oracle_consistency > 0.7
- **excellent**: 8+ 个有效的 retrieval points，oracle_consistency > 0.85
```

---

#### **Capability I: AgentIR Training Format Converter (AgentIR 训练格式转换器)**

**目标:** 将清洗后的轨迹转换为**AgentIR 标准的训练格式**

**实现位置:** 新增 Operator `op_agentir_format_converter`，作为清洗 pipeline 的最后一步

```yaml
op_agentir_format_converter:
  type: FormatStrPromptedGenerator
  serving: qwen3_5_122b
  params:
    prompt_template: |
      ## 任务
      将清洗后的轨迹转换为 AgentIR 标准的训练数据格式。
      
      ## 输入
      - 精炼轨迹：{soft_refined_full}
      - 逻辑骨架：{logic_skeleton}
      - 检索点标注：{retrieval_points_annotation}
      - 质量审计：{audit_result}
      
      ## 输出格式 (AgentIR Training Format)
      {
        "training_samples": [
          {
            "sample_id": "trajectory_001_retrieval_001",
            "global_problem": "完整任务问题",
            "retrieval_point": {
              "turn_id": 8,
              "milestone_stage": 2,
              "reasoning_trace": "在 Stage 1 我发现了 composer X 获得了 2012 年 Grammy，现在我需要验证他是否在 2010 年代在小型工作室创作过 progressive house 音乐。",
              "query": "composer X progressive house 2010s backroom studio",
              "reasoning_pattern": "hypothesis_testing"
            },
            "oracle_context": {
              "global_goal": "完整任务目标",
              "current_reasoning_state": "已有 Stage 1 的发现：X 获得 2012 Grammy",
              "expected_doc_features": ["composer_name", "grammy_winner", "progressive_house", "2010s", "studio_location"]
            },
            "positive_document_features": [
              "包含 X 的 discography，明确列出 2010-2015 年的专辑",
              "提到录音地点为 home basement studio",
              "确认专辑类型为 progressive house"
            ],
            "negative_document_features": [
              "只提到 X 获得 Grammy，但没有 2010 年代的音乐作品",
              "讨论 X 的音乐风格，但没有提到 progressive house",
              "提到 backroom studio，但是关于其他作曲家的"
            ],
            "logic_skeleton_cycle": {
              "observation": "X 获得 2012 Grammy",
              "hypothesis": "X 可能在 2010 年代在 backroom studio 创作 progressive house",
              "action": "搜索验证",
              "result": "找到专辑 Y，确认风格和时间",
              "refinement": "需要进一步验证录音地点"
            },
            "quality_scores": {
              "reasoning_density": 0.75,
              "reasoning_quality_rating": "excellent",
              "agentir_alignment_rating": "good"
            }
          }
        ],
        "dataset_statistics": {
          "total_retrieval_points": 8,
          "pattern_distribution": {
            "initial_exploration": 1,
            "gap_identification": 2,
            "hypothesis_testing": 4,
            "course_correction": 1
          },
          "avg_reasoning_density": 0.72,
          "overall_agentir_alignment": "good"
        }
      }
  keys:
    input:
      input_trajectory_key: "soft_refined_full"
      input_logic_skeleton_key: "logic_skeleton"
      input_retrieval_points_key: "retrieval_points_annotation"
      input_audit_key: "audit_result"
      input_task_key: "task"
    output:
      output_key: "agentir_training_data"
```

---

## Summary: Complete Capability Matrix

| Pipeline | Capability | Operator | Priority | AgentIR Component |
|----------|-----------|----------|----------|------------------|
| **Synthesis** | A: Retrieval Point Pre-annotation | 修改 `op_milestone_synthesis` | **P0** | Reasoning-Aware Retrieval input prep |
| **Synthesis** | B: Reasoning Pattern Diversity | 修改 `op_task_quality_filter` | **P0** | Ensure diverse reasoning patterns |
| **Synthesis** | C: Oracle Reranker Simulation | 新增 `op_oracle_reranker_simulation` | **P1** | DR-Synth supervision |
| **Execution** | D: Reasoning Trace Capture | 新增 `op_retrieval_point_annotator` | **P0** | Extract reasoning traces |
| **Execution** | E: Mid-Trajectory Intervention | 修改 `op_trajectory_generator` | **P1** | Induce course_correction |
| **Execution** | F: Intermediate State Logging | 新增 `op_intermediate_state_logger` | **P2** | State sequence for analysis |
| **Cleaning** | G: Logical Skeleton Extraction | 新增 `op_logic_skeleton_extractor` | **P1** | Dense reasoning graphs |
| **Cleaning** | H: Reasoning Density Measurement | 修改 `op_quality_audit` | **P1** | Quality filtering |
| **Cleaning** | I: AgentIR Format Converter | 新增 `op_agentir_format_converter` | **P1** | Final training format |

---

## Implementation Order Recommendation

### Phase 1: Core AgentIR Alignment (P0)
1. **Synthesis**: 修改 `op_milestone_synthesis` 添加 Capability A
2. **Synthesis**: 修改 `op_task_quality_filter` 添加 Capability B
3. **Execution**: 新增 `op_retrieval_point_annotator` (Capability D)

### Phase 2: Enhanced Supervision (P1)
4. **Synthesis**: 新增 `op_oracle_reranker_simulation` (Capability C)
5. **Cleaning**: 新增 `op_logic_skeleton_extractor` (Capability G)
6. **Cleaning**: 修改 `op_quality_audit` 添加 Capability H
7. **Cleaning**: 新增 `op_agentir_format_converter` (Capability I)

### Phase 3: Advanced Features (P2)
8. **Execution**: 修改 `op_trajectory_generator` 添加 Capability E
9. **Execution**: 新增 `op_intermediate_state_logger` (Capability F)

---

## Expected Output Format

最终，每个 trajectory 将产生以下 AgentIR 训练数据：

```json
{
  "trajectory_id": "traj_001",
  "global_problem": "完整任务问题",
  "retrieval_points": [
    {
      "turn_id": 8,
      "reasoning_trace": "在 Stage 1 我发现了...",
      "query": "具体查询",
      "reasoning_pattern": "hypothesis_testing",
      "oracle_context": {...},
      "positive_doc_features": [...],
      "negative_doc_features": [...],
      "logic_skeleton_cycle": {...}
    }
  ],
  "statistics": {...}
}
```

这些样本可以直接用于训练 AgentIR 风格的 embedding 模型。
