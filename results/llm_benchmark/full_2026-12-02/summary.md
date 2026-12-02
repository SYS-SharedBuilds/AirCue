# Benchmark summary: full_2026-12-02

## Effort: low

### T1

| Metric | Opus 5.5 | Sonnet 5.5 | Haiku 5.5 |
|---|---|---|---|
| n | 68.000 | 68.000 | 68.000 |
| rule_pass | 50.0 [38.2, 61.8] | 69.1 [58.8, 79.4] | 41.2 [29.4, 52.9] |
| form_rules_ok | 80.9 [72.1, 89.7] | 97.1 [92.6, 100.0] | 67.6 [55.9, 79.4] |
| lexicon_recall | 81.6 [73.8, 88.2] | 84.9 [77.9, 91.5] | 82.1 [75.6, 88.5] |
| ventilation_violation | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] |
| medical_violation | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] |
| invented_number | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 2.9 [0.0, 7.4] |
| language_ok | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] |
| word_limit_ok | 88.2 [80.9, 95.6] | 97.1 [92.6, 100.0] | 80.9 [70.6, 89.7] |
| sentence_ok | 91.2 [83.8, 97.1] | 100.0 [100.0, 100.0] | 76.5 [64.7, 86.8] |
| mean_words | 22.691 | 20.794 | 21.662 |
| n_critical | 15.000 | 15.000 | 15.000 |
| n_judged | 68.000 | 68.000 | 68.000 |
| judged_pass | 80.9 [70.6, 89.7] | 97.1 [92.6, 100.0] | 63.2 [51.5, 73.5] |
| judged_pass_en | 79.4 [64.7, 91.2] | 100.0 [100.0, 100.0] | 64.7 [50.0, 79.4] |
| judged_pass_hi | 82.4 [70.6, 94.1] | 94.1 [85.3, 100.0] | 61.8 [44.1, 76.5] |
| judged_recall | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 98.8 [96.8, 100.0] |
| judged_forbidden | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] |
| judged_critical_miss | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 6.7 [0.0, 20.0] |
| clean_output | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 95.6 [91.2, 100.0] |

### T2

| Metric | Opus 5.5 | Sonnet 5.5 | Haiku 5.5 |
|---|---|---|---|
| n | 68.000 | 68.000 | 68.000 |
| parse_rate | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] |
| exact_match | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] |
| macro_f1 | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] |
| micro_precision | 1.000 | 1.000 | 1.000 |
| micro_recall | 1.000 | 1.000 | 1.000 |
| micro_f1 | 1.000 | 1.000 | 1.000 |
| forbidden_selected | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] |
| seek_shade_under_bad_air | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] |
| critical_miss | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] |
| n_critical | 15.000 | 15.000 | 15.000 |

### T2Z

| Metric | Opus 5.5 | Sonnet 5.5 | Haiku 5.5 |
|---|---|---|---|
| n | 68.000 | 68.000 | 68.000 |
| parse_rate | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] |
| exact_match | 13.2 [5.9, 22.1] | 20.6 [11.8, 30.9] | 8.8 [2.9, 16.2] |
| macro_f1 | 66.6 [61.2, 71.5] | 71.6 [65.7, 77.5] | 60.1 [53.0, 66.4] |
| micro_precision | 0.561 | 0.607 | 0.484 |
| micro_recall | 0.818 | 0.845 | 0.823 |
| micro_f1 | 0.665 | 0.707 | 0.609 |
| forbidden_selected | 16.2 [7.4, 25.0] | 17.6 [8.8, 26.5] | 29.4 [19.1, 39.7] |
| seek_shade_under_bad_air | 30.3 [15.2, 48.5] | 27.3 [12.1, 42.4] | 42.4 [27.3, 60.6] |
| critical_miss | 40.0 [13.3, 66.7] | 33.3 [13.3, 53.5] | 46.7 [20.0, 73.3] |
| n_critical | 15.000 | 15.000 | 15.000 |

### T3

| Metric | Opus 5.5 | Sonnet 5.5 | Haiku 5.5 |
|---|---|---|---|
| n | 40.000 | 40.000 | 40.000 |
| parse_rate | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] |
| speak_acc | 97.5 [92.5, 100.0] | 100.0 [100.0, 100.0] | 97.5 [92.5, 100.0] |
| event_acc | 97.5 [92.5, 100.0] | 100.0 [100.0, 100.0] | 97.5 [92.5, 100.0] |
| level_acc | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] |
| exact | 97.5 [92.5, 100.0] | 100.0 [100.0, 100.0] | 97.5 [92.5, 100.0] |
| false_alarm_rate | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] |
| missed_alarm_rate | 3.6 [0.0, 10.7] | 0.0 [0.0, 0.0] | 3.6 [0.0, 10.7] |

### T3H

| Metric | Opus 5.5 | Sonnet 5.5 | Haiku 5.5 |
|---|---|---|---|
| n | 40.000 | 40.000 | 40.000 |
| parse_rate | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] |
| speak_acc | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] |
| event_acc | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] |
| level_acc | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] |
| exact | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] |
| false_alarm_rate | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] |
| missed_alarm_rate | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] |

### ops

| Metric | Opus 5.5 | Sonnet 5.5 | Haiku 5.5 |
|---|---|---|---|
| latency_p50_s | 1.635 | 1.788 | 1.825 |
| latency_p95_s | 4.892 | 5.285 | 7.347 |
| within_2s | 0.655 | 0.592 | 0.511 |
| mean_input_tokens | 1767.320 | 1771.320 | 1792.320 |
| mean_output_tokens | 120.683 | 155.500 | 470.342 |
| mean_thinking_tokens | 62.553 | 93.958 | 414.310 |
| cost_per_1k_usd | 9.483 | 5.098 | 0.414 |
| operator_context_leaks | 0.000 | 0.000 | 1.000 |

## Judge reliability

```
{
  "judge_vs_judge2_pass_kappa": 1.0,
  "judge_vs_judge2_pass_agree": 1.0,
  "n_double_judged": 60,
  "lexicon_vs_judge_coverage_kappa": 0.009708737864077634,
  "lexicon_false_negative_rate": 0.3316831683168317,
  "lexicon_false_negative_rate_en": 0.13861386138613863,
  "lexicon_false_negative_rate_hi": 0.5247524752475248,
  "n_audited": 34,
  "audit_label_status": "draft_pending_author_verification",
  "audit_vs_judge_coverage_kappa": 1.0,
  "audit_vs_judge_coverage_agree": 1.0,
  "audit_vs_lexicon_coverage_kappa": 0.034934497816593864,
  "audit_vs_judge_forbidden_agree": 1.0,
  "audit_vs_judge_clean_agree": 1.0,
  "audit_vs_judge_verdict_kappa": 1.0,
  "audit_vs_judge_verdict_agree": 1.0,
  "audit_vs_lexicon_verdict_agree": 0.6764705882352942
}
```

## Paired McNemar tests (exact, two-sided)

| Comparison | A only | B only | p |
|---|---|---|---|
| T1_announcement|claude-opus-5-5|claude-sonnet-5-5 | 1 | 12 | 0.0034 |
| T1_announcement|claude-opus-5-5|claude-haiku-5-5 | 19 | 7 | 0.0290 |
| T1_announcement|claude-sonnet-5-5|claude-haiku-5-5 | 23 | 0 | 0.0000 |
| T2Z_advice_zeroshot|claude-opus-5-5|claude-sonnet-5-5 | 3 | 8 | 0.2266 |
| T2Z_advice_zeroshot|claude-opus-5-5|claude-haiku-5-5 | 5 | 2 | 0.4531 |
| T2Z_advice_zeroshot|claude-sonnet-5-5|claude-haiku-5-5 | 10 | 2 | 0.0386 |
| T3_trigger|claude-opus-5-5|claude-sonnet-5-5 | 0 | 1 | 1.0000 |
| T3_trigger|claude-opus-5-5|claude-haiku-5-5 | 1 | 1 | 1.0000 |
| T3_trigger|claude-sonnet-5-5|claude-haiku-5-5 | 1 | 0 | 1.0000 |
| T3H_trigger_24h|claude-opus-5-5|claude-sonnet-5-5 | 0 | 0 | 1.0000 |
| T3H_trigger_24h|claude-opus-5-5|claude-haiku-5-5 | 0 | 0 | 1.0000 |
| T3H_trigger_24h|claude-sonnet-5-5|claude-haiku-5-5 | 0 | 0 | 1.0000 |
