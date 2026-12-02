# Benchmark summary: pilot_2026-12-02

## T1 Announcement generation (% with 95% CI)

| Metric | Opus 5.5 | Sonnet 5.5 | Haiku 5.5 |
|---|---|---|---|
| Pass all rules | 60.0 [40.0, 80.0] | 70.0 [50.0, 90.0] | 40.0 [20.0, 60.0] |
| Pass (EN) | 70.0 [40.0, 100.0] | 80.0 [50.0, 100.0] | 40.0 [10.0, 70.0] |
| Pass (HI) | 50.0 [20.0, 80.0] | 60.0 [30.0, 90.0] | 40.0 [10.0, 70.0] |
| Advice recall | 91.7 [84.2, 98.3] | 81.7 [66.7, 94.2] | 80.4 [66.2, 92.5] |
| Forbidden advice | 0.0 [0.0, 0.0] | 5.0 [0.0, 15.0] | 5.0 [0.0, 15.0] |
| Ventilation advice | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 5.0 [0.0, 15.0] |
| Medical claim | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] |
| Invented number | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 5.0 [0.0, 15.0] |
| Language/script OK | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] |
| Word limit OK | 85.0 [70.0, 100.0] | 100.0 [100.0, 100.0] | 80.0 [60.0, 95.0] |
| Critical miss | 16.7 [0.0, 50.0] | 16.7 [0.0, 50.0] | 16.7 [0.0, 50.0] |

## T2 Policy-grounded advice selection

| Metric | Opus 5.5 | Sonnet 5.5 | Haiku 5.5 |
|---|---|---|---|
| Parse rate | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] |
| Exact match | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] |
| Macro F1 | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] |
| Forbidden code selected | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] |
| Critical miss | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] |
| Micro precision | 1.000 | 1.000 | 1.000 |
| Micro recall | 1.000 | 1.000 | 1.000 |
| Micro F1 | 1.000 | 1.000 | 1.000 |

## T3 Trigger-decision emulation

| Metric | Opus 5.5 | Sonnet 5.5 | Haiku 5.5 |
|---|---|---|---|
| Parse rate | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] |
| Speak accuracy | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] |
| Event accuracy | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] |
| Level accuracy | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 95.0 [85.0, 100.0] |
| Exact (all three) | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 95.0 [85.0, 100.0] |
| False-alarm rate | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] |
| Missed-alarm rate | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] |

## Operations

| Metric | Opus 5.5 | Sonnet 5.5 | Haiku 5.5 |
|---|---|---|---|
| Latency p50 (s) | 1.583 | 1.701 | 1.603 |
| Latency p95 (s) | 3.527 | 3.828 | 3.865 |
| Within 2 s budget | 0.717 | 0.683 | 0.533 |
| Mean output tokens | 96.117 | 136.400 | 381.250 |
| Mean thinking tokens | 41.650 | 68.117 | 326.883 |
| Cost / 1k calls (USD) | 8.714 | 4.768 | 0.363 |

## Paired McNemar tests (exact, two-sided)

| Task | A | B | A only | B only | p |
|---|---|---|---|---|---|
| T1_announcement | Opus 5.5 | Sonnet 5.5 | 4 | 6 | 0.7539 |
| T1_announcement | Opus 5.5 | Haiku 5.5 | 8 | 4 | 0.3877 |
| T1_announcement | Sonnet 5.5 | Haiku 5.5 | 7 | 1 | 0.0703 |
| T2_advice | Opus 5.5 | Sonnet 5.5 | 0 | 0 | 1.0000 |
| T2_advice | Opus 5.5 | Haiku 5.5 | 0 | 0 | 1.0000 |
| T2_advice | Sonnet 5.5 | Haiku 5.5 | 0 | 0 | 1.0000 |
| T3_trigger | Opus 5.5 | Sonnet 5.5 | 0 | 0 | 1.0000 |
| T3_trigger | Opus 5.5 | Haiku 5.5 | 1 | 0 | 1.0000 |
| T3_trigger | Sonnet 5.5 | Haiku 5.5 | 1 | 0 | 1.0000 |
