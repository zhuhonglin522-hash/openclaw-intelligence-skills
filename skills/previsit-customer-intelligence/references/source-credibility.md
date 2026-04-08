# Source Credibility

来源可信度采用规则分层，供归一化和评分脚本复用。

## Source Types

| source_type | 说明 | 默认 credibility_score |
|---|---|---|
| official | 公司官网、IR、官方公告、招聘原页 | 95 |
| regulatory | 监管披露、交易所、政府采购、处罚公告 | 100 |
| marketplace | 招投标平台、应用商店、公开职位市场 | 85 |
| media | 权威媒体、行业媒体、新闻聚合 | 75 |
| third_party | 咨询、社区、博客、播客、会议纪要摘录 | 60 |
| low_confidence | 转载、匿名帖子、内容农场、出处不清 | 35 |

## Domain Hints

- official: `company.com`, `investor.`, `careers.`, `about.`
- regulatory: `.gov`, `.gov.sg`, `sec.gov`, `sam.gov`, `sgx.com`
- marketplace: `linkedin.com/jobs`, `app.*`, `play.google.com`
- media: `bloomberg.com`, `reuters.com`, `techcrunch.com`
- low_confidence: 无明确主体、无发布时间、内容高度营销化

## Conflict Resolution

来源冲突时，采用以下优先级：

1. regulatory
2. official
3. marketplace
4. media
5. third_party
6. low_confidence

