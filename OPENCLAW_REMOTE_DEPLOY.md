# OpenClaw 云端部署与联调说明

适用于：

- OpenClaw 部署在云端
- 你本机没有 OpenClaw
- 云端沙箱不能直接访问你电脑上的本地文件

## 结论先说

如果 OpenClaw 在云端运行，那么要测试这个 skill，必须把它放到**云端 workspace 的 `skills/` 目录**里。  
仅仅保留在你本地电脑上，不会被云端 OpenClaw 看到。

同时，如果你希望它自动执行全网搜索，`multi-search-engine` 也必须位于**同一个云端环境**。

## 推荐部署方式

### 方式 A：通过 GitHub

最推荐。流程如下：

1. 把当前仓库推到 GitHub
2. 在 OpenClaw 云端 workspace 中 clone 这个仓库
3. 在云端 workspace 中确保存在：

```text
skills/
  previsit-customer-intelligence/
  multi-search-engine/
```

4. 重启或刷新 OpenClaw skill 索引
5. 新开会话测试

### 方式 B：直接上传目录

如果你的云端环境支持上传文件，也可以直接把以下目录传上去：

- `skills/previsit-customer-intelligence/`
- `multi-search-engine/`

但通常 GitHub 流程更适合迭代调试。

## 云端目录建议

```text
<openclaw-workspace>/
  skills/
    previsit-customer-intelligence/
    multi-search-engine/
```

## 测试前检查清单

在云端环境里确认：

- 能看到 `previsit-customer-intelligence/SKILL.md`
- 能看到 `multi-search-engine/SKILL.md`
- `python3` 可用
- `lark-cli` 可用且已登录
- OpenClaw 当前会话可以访问这些技能目录

## 首轮联调方式

建议按两轮来测。

### 第一轮：触发与搜索能力

直接在 OpenClaw 里说：

```text
请帮我做拜访前客户情报。客户公司：NovaCloud Holdings；行业：Enterprise Software；地区：Singapore；关注主题：AI、data governance、regional expansion。
```

观察点：

- 是否触发了 `previsit-customer-intelligence`
- 是否主动使用了 `multi-search-engine`
- 是否真的进行了网页搜索

### 第二轮：飞书落表

如果第一轮已经出现了搜索与事件整理，再看：

- 是否写入飞书 Base
- `search_runs` 是否新增记录
- `raw_results` 是否新增记录
- `events` 是否新增记录

## 你回传给我什么信息最有用

联调时请尽量回传这些内容：

- OpenClaw 的完整回答
- 是否显示调用了某个 skill
- 是否显示调用了搜索能力
- 报错原文
- 飞书 Base 是否新增了数据
- 如果没有新增，停在哪一步

## 当前版本最常见的失败点

1. `multi-search-engine` 没装在云端
2. 云端环境没有 `lark-cli` 或没登录
3. OpenClaw 虽然看到了 skill，但没有把它调度起来
4. 搜索做了，但没有把结果整理成原始结果输入

## 联调策略

如果你把 GitHub 链接给云端 OpenClaw 后开始测试，最有效的方式是：

1. 你执行一轮真实对话测试
2. 把结果完整贴回来
3. 我根据实际输出修正 `SKILL.md` 或脚本
4. 你再次在云端复测

这种方式比本地猜测 OpenClaw 的实际行为要可靠得多。

