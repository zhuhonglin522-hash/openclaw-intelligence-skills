# Scoring Model

## Impact Score

`impact_score` 权重：

- event_strength: 30
- customer_exposure: 25
- transmission_directness: 20
- timeliness: 15
- credibility: 10

## Relevance Score

`relevance_score` 权重：

- industry_match: 25
- scenario_match: 20
- strategic_match: 20
- role_match: 15
- timing_match: 20

## Priority Score

`priority_score` 权重：

- impact: 30
- relevance: 30
- urgency: 15
- trust: 10
- actionability: 15

## Priority Levels

- `P0`: >= 85
- `P1`: >= 70
- `P2`: >= 50
- `P3`: < 50

## Learning Bounds

反馈调权仅允许在以下边界内调整：

- 单次权重调整幅度不超过 `5`
- 任一维度权重始终保持在 `5..50`
- 所有权重归一化后总和必须等于 `100`
- 阈值调整每次不超过 `5`
- 所有变更必须写入版本号、原因、来源和时间

