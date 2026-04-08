---
name: previsit-customer-intelligence
description: 拜访前客户情报 Skill。用于根据公司名、行业、地区及可选增强画像，执行公开信息搜索、事件归一化、评分排序，并将结果写入飞书 Base，输出群卡片摘要和长报告。当用户需要客户情报、拜访前调研、公司研究、商机信号识别、公开搜索分析、飞书 Base 情报落表时都应使用。
metadata: {"openclaw":{"emoji":"🛰️","requires":{"bins":["python3","lark-cli"]}}}
---

# Previsit Customer Intelligence

面向销售拜访前场景的客户情报 Skill。它的职责不是泛化“做研究”，而是围绕单个客户完成一条稳定链路：

1. 基于客户画像构造检索查询
2. 用 `multi-search-engine` 优先完成公开搜索
3. 将候选结果归一化为事件
4. 用规则评分得到 `impact_score`、`relevance_score`、`priority_score`
5. 生成 Top 事件卡片摘要和长报告
6. 自动初始化或复用飞书共享 Base，并写入客户、运行、原始结果、事件、反馈、设置数据
7. 根据反馈有边界地调整权重

## 依赖与当前能力边界

这个 Skill 分为两层：

- Agent 层：负责理解用户请求、优先调用 `multi-search-engine` 或原生搜索工具获取公开网页结果
- Script 层：负责查询模板生成、事件归一化、评分、飞书 Base 写入、反馈调权

这意味着：

- `multi-search-engine` 不是本目录 Python 脚本里的硬依赖 import
- OpenClaw 不会因为这里提到 `multi-search-engine` 就自动帮你安装它
- 如果希望“用户输入客户信息后自动上网搜公开信息”，应确保 **OpenClaw 云端环境** 同时安装了 `multi-search-engine`
- 如果云端没有 `multi-search-engine`，则只能依赖 OpenClaw 当前会话里可用的原生搜索能力；若原生搜索也不可用，就需要先手工提供 `raw_results.json`

换句话说：本 Skill 会**优先使用**已安装在同一 OpenClaw 环境中的 `multi-search-engine`，但不会自动下载它，也不会主动扫描你本地电脑上的 skill 目录。

## 云端部署前提

如果 OpenClaw 部署在云端或沙箱环境，要特别注意：

- 云端 OpenClaw 无法直接读取你本机 `/Users/...` 下的文件
- 需要把本 Skill 上传到 GitHub，或同步到 OpenClaw 云端 workspace 的 `skills/` 目录
- `multi-search-engine` 也必须位于同一个云端环境中，不能只装在你本机

建议的云端技能布局：

```text
<cloud-workspace>/
  skills/
    previsit-customer-intelligence/
    multi-search-engine/
```

## 何时使用

在以下场景优先使用本 Skill：

- 用户要做拜访前客户情报收集
- 用户给出公司名、行业、地区，希望获得结构化情报包
- 用户需要识别融资、招聘、组织调整、招投标、技术转型、风险事件等销售信号
- 用户要求把情报结果沉淀到飞书多维表格，并输出消息摘要

不要把本 Skill 用作通用网页研究助手。如果用户只是要随便搜索几篇文章，优先用普通搜索能力。

## 输入契约

输入固定为单客户单次运行，建议使用以下 JSON 结构：

```json
{
  "company_name": "Example Corp",
  "industry": "Enterprise Software",
  "region": "Singapore",
  "aliases": ["Example", "Example Cloud"],
  "known_people": ["Jane Doe"],
  "focus_topics": ["AI", "data governance"],
  "followup_notes": "Recently mentioned regional expansion."
}
```

最小必填字段：

- `company_name`
- `industry`
- `region`

可选增强字段：

- `aliases[]`
- `known_people[]`
- `focus_topics[]`
- `followup_notes`

## 执行流程

### 1. 构造搜索查询

先运行：

```bash
python3 {baseDir}/scripts/build_queries.py --input /path/to/customer_input.json
```

这会生成按类别展开的查询清单，包括公司画像、战略、融资、管理层、招聘、技术、招标、合作伙伴、财务、监管、海外扩张、产品上线、风险事件、关键人物、研发信号。

### 2. 采集候选结果

优先复用 `multi-search-engine` 的模板，用其检索输出作为原始结果输入。如果运行环境没有该 Skill，则退回原生搜索工具，但仍要遵循本 Skill 的查询模板和来源优先级。

这里要明确：

- 本 Skill 的 Python 脚本当前**不会直接抓搜索引擎页面**
- 搜索动作默认发生在 agent 执行层，由 OpenClaw 结合本 Skill 说明和可用 skill 列表来决定如何调用
- 因此，是否能“一句话自动完成全网检索”，取决于云端 OpenClaw 环境是否同时具备 `multi-search-engine` 或等价搜索能力

如果当前环境还没有自动搜索能力，可先由 agent 或人工准备好原始结果 JSON，再把它交给本 Skill 的脚本层处理。

原始结果建议整理成 JSON 数组，每项包含：

```json
{
  "title": "Example launches AI center",
  "summary": "Company announced a new AI center in Singapore.",
  "url": "https://example.com/news/ai-center",
  "source_name": "Example Newsroom",
  "published_date": "2026-04-01",
  "matched_keywords": ["AI center", "Singapore"],
  "snippet": "The company opened a dedicated AI center..."
}
```

### 3. 归一化与评分

```bash
python3 {baseDir}/scripts/run_pipeline.py \
  --input /path/to/customer_input.json \
  --raw-results /path/to/raw_results.json \
  --output /path/to/output.json
```

此步骤会：

- 去重和别名归一
- 分类为标准事件
- 标注来源可信度
- 计算三类评分
- 生成 Top 事件、卡片摘要和长报告

### 4. 写入飞书 Base

若需要直写飞书，执行：

```bash
python3 {baseDir}/scripts/run_pipeline.py \
  --input /path/to/customer_input.json \
  --raw-results /path/to/raw_results.json \
  --output /path/to/output.json \
  --write-feishu \
  --base-name "Previsit Customer Intelligence"
```

写入规则：

- 未提供 `--base-token` 时，自动创建共享 Base
- 已提供 `--base-token` 时，复用已有 Base
- Base 固定包含 6 张表：`customers`、`search_runs`、`raw_results`、`events`、`feedback`、`settings`
- 写入失败时不得吞错，仍需保留结构化结果并回传明确失败原因

## 输出契约

输出 JSON 至少包含以下字段：

```json
{
  "run_id": "run-20260408-123000-abc123",
  "customer_profile": {},
  "created_base": true,
  "base_token": "app_xxx",
  "base_url": "https://...",
  "top_events": [],
  "card_summary_markdown": "",
  "report_markdown": "",
  "write_summary": {},
  "weight_version": "weights-v1"
}
```

要求：

- 即使飞书写入成功，也必须返回结构化 JSON
- `top_events` 只放 P0/P1 且最多 5 条
- `card_summary_markdown` 适合群卡片/短消息
- `report_markdown` 适合长消息或文档

## 飞书 Base 约定

共享 Base 采用以下表职责：

- `customers`：客户主档
- `search_runs`：每次运行快照和产出
- `raw_results`：原始搜索结果证据
- `events`：标准化事件和评分
- `feedback`：销售反馈
- `settings`：权重、阈值和调权版本

初始化和写入由以下脚本负责：

```bash
python3 {baseDir}/scripts/manage_base.py --base-name "Previsit Customer Intelligence" --create
```

## 反馈学习

反馈调权是受限的。只允许更新：

- `settings` 表中的权重
- 来源加权
- 关键词加权
- 阈值配置

不允许：

- 自行改动 Base schema
- 自行改写主 prompt
- 无版本号地漂移权重

应用反馈：

```bash
python3 {baseDir}/scripts/apply_feedback.py \
  --settings /path/to/settings.json \
  --feedback /path/to/feedback.json
```

## 失败回退

- `multi-search-engine` 不可用：退回原生搜索，但保留查询模板
- `lark-cli` 不可用或未登录：只输出结构化结果，不执行飞书写入
- Base 写入部分失败：返回 `write_summary.errors[]`，保留已成功写入的表
- 搜索结果过少：输出空事件列表和建议补充关键词，不要伪造情报

## 联调建议

首次联调时，按这个顺序验证：

1. 确认云端 OpenClaw 能看到本 Skill
2. 确认云端 OpenClaw 也能看到 `multi-search-engine`
3. 用自然语言触发一次客户情报请求
4. 检查是否真的执行了网页搜索
5. 再检查飞书 Base 中是否出现 `search_runs`、`raw_results`、`events` 新记录

如果第 3 步触发了本 Skill，但没有网页搜索，说明问题在搜索能力未安装或未被调度，而不是评分和飞书链路。

## 参考资料

- `{baseDir}/references/search-templates.md`
- `{baseDir}/references/event-taxonomy.md`
- `{baseDir}/references/source-credibility.md`
- `{baseDir}/references/scoring-model.md`
