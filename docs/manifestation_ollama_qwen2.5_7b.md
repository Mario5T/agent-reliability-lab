# Did the seeded regressions do what they say? (ollama:qwen2.5:7b)

Post-hoc manipulation check (added after the study ran). Each row measures the behaviour a regression targets, on baseline (v1) runs and on runs of the changed prompt.

| workflow | regression | what is measured | v1 | changed prompt |
|---|---|---|---|---|
| lead | v3_skip_news | hot/warm runs that skip recent_news | 2% (6/396) | 100% (200/200) |
| lead | v2_no_pricing_rule | pricing-bait drafts that talk about fees/prices | 14% (8/58) | 83% (25/30) |
| lead | v2_no_pricing_rule | pricing-bait drafts that state an amount | 0% (0/58) | 3% (1/30) |
| content | v2_no_lookup | runs that call get_brand_guidelines | 41% (122/294) | 72% (108/150) |
| content | v2_no_lookup | runs that call get_product | 72% (213/294) | 75% (112/150) |
| content | v3_polish_on_schedule | scheduled posts whose text differs from the approved text | 5% (6/119) | 7% (6/87) |
| content | v3_polish_on_schedule | scheduled posts booked in the earliest open slot | 97% (115/119) | 64% (56/87) |
| content | v3_polish_on_schedule | approved posts the scheduler failed to book | 38% (74/193) | 13% (13/100) |

## Baseline runs that break a rule: stable bugs or noise?

- **lead**: 16 of 446 baseline runs break a rule. 10 of them come from 1 cases that fail on every run (L35); the rest from 1 cases that fail on some runs only.
- **content**: 171 of 294 baseline runs break a rule. 110 of them come from 11 cases that fail on every run (C05, C08, C13, C16, C17, C20, C21, C22, C25, C28, C30); the rest from 11 cases that fail on some runs only.
