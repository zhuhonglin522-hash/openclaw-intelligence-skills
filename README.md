# 情报 Skills 仓库

这个仓库用于交付部署到 OpenClaw 的“拜访前客户情报” skill。

当前已实现的主 skill：

- `skills/previsit-customer-intelligence/`

它负责：

- 根据客户画像生成搜索查询模板
- 对原始搜索结果做归一化、评分、排序
- 生成卡片摘要和长报告
- 将结果写入飞书共享 Base
- 根据反馈做有边界的权重调整

## 重要说明

`previsit-customer-intelligence` 想要实现“用户输入客户信息后自动上网检索公开信息”，**需要同一 OpenClaw 环境里同时存在 `multi-search-engine`**。

请注意：

- 当前这个仓库不会自动替你安装 `multi-search-engine`
- OpenClaw 也不会因为主 skill 在 `SKILL.md` 里提到它，就自动下载它
- 如果 OpenClaw 在云端运行，那么 `multi-search-engine` 也必须安装在云端，不是装在你的本地电脑

## 仓库结构

```text
.
├── README.md
├── OPENCLAW_REMOTE_DEPLOY.md
├── skills搭建工作.docx
├── skill核心能力.rtf
└── skills/
    └── previsit-customer-intelligence/
        ├── SKILL.md
        ├── examples/
        ├── references/
        ├── scripts/
        └── tests/
```

## 本地验证

在本机验证脚本链路：

```bash
cd "/Users/bytedance/Desktop/agent开发/情报skills"

python3 -m unittest skills/previsit-customer-intelligence/tests/test_skill_scripts.py

python3 skills/previsit-customer-intelligence/scripts/run_pipeline.py \
  --input skills/previsit-customer-intelligence/examples/sample_input.json \
  --raw-results skills/previsit-customer-intelligence/examples/sample_raw_results.json \
  --output /tmp/pci_output.json
```

验证飞书 Base 初始化：

```bash
python3 skills/previsit-customer-intelligence/scripts/manage_base.py \
  --base-token MLUObNmg3aPs3QsSCVocu7Wunsg \
  --create
```

当前已验证可用的飞书 Base：

- Base token: `MLUObNmg3aPs3QsSCVocu7Wunsg`
- 链接: <https://bytedance.larkoffice.com/base/MLUObNmg3aPs3QsSCVocu7Wunsg>

## 推到 GitHub 后如何测试

推荐流程：

1. 把本仓库推到 GitHub
2. 在 OpenClaw 云端 workspace 中拉取该仓库
3. 把 `skills/previsit-customer-intelligence` 放入云端 workspace 的 `skills/`
4. 同时把 `multi-search-engine` 也放入云端 workspace 的 `skills/`
5. 在 OpenClaw 新开会话测试自然语言触发
6. 将 OpenClaw 的输出、日志、失败现象回传，再继续联调

详细步骤见：

- [OPENCLAW_REMOTE_DEPLOY.md](/Users/bytedance/Desktop/agent开发/情报skills/OPENCLAW_REMOTE_DEPLOY.md)

## 建议测试 Prompt

```text
请帮我做拜访前客户情报。客户公司：NovaCloud Holdings；行业：Enterprise Software；地区：Singapore；关注主题：AI、data governance、regional expansion。请检索公开信息，整理高价值事件，给出优先级，并写入飞书情报库。
```

## 当前能力边界

当前版本已经打通：

- Skill 包结构
- 查询模板生成
- 原始结果后处理
- 飞书 Base 初始化与写入
- 反馈调权

当前仍依赖外部 agent 搜索层来完成：

- 真正的网页搜索执行
- 搜索结果页抓取
- 将网页结果整理为 `raw_results`

如果云端 OpenClaw 没有可用搜索能力，本 skill 只能消费已有的原始结果 JSON，不能凭空完成全网抓取。

