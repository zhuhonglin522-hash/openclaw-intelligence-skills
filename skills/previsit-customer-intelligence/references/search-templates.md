# Search Templates

以下模板用于 `build_queries.py` 生成初始检索语句。实际执行时可按环境切换到 `multi-search-engine` 或原生搜索工具。

## Core Templates

```text
"{company}" "{keyword}"
"{company}" "{keyword}" "{region}"
"{company}" "{industry}" "{keyword}"
"{company}" site:{domain_hint} "{keyword}"
"{company}" "{person}" "{keyword}"
"{alias}" "{keyword}"
```

## Category Keywords

- company_profile: about, company profile, investor relations, annual report
- strategy: strategy, roadmap, AI, transformation, expansion, platform
- investment: funding, acquisition, merger, ipo, buyback
- management: appointed, resigned, board, chief, president
- organization: new center, division, office, restructure, operating model
- hiring: hiring, jobs, director, manager, AI, data, security
- technology: architecture, migration, cloud, platform, model, ERP, CRM
- procurement: tender, RFP, RFQ, procurement, contract award
- ecosystem: partnership, alliance, integration, ecosystem
- finance: earnings, revenue, margin, cash flow, layoffs
- compliance: regulation, compliance, notice, penalty
- expansion: regional office, local team, overseas, cross-border
- launch: launch, release, go-live, beta, pilot
- risk: outage, breach, incident, recall, complaint
- people: interview, keynote, speech, podcast
- r_and_d: patent, repository, commit, open source

## Source Hints

优先覆盖：

- 公司官网和新闻中心
- 投资者关系页面
- 招聘页
- 招投标平台
- 监管披露平台
- 行业媒体
- 工程博客和开源平台

## Output Requirements

每条查询至少保留：

- `category`
- `query`
- `keywords`
- `rationale`
- `source_hint`

