# Results

Brackets: 95% bootstrap CI over cases. Lift = detection minus false alarm.

## content | ollama:qwen2.5:7b | v1

runs 300, cases 30, crash 2.0%, latency 6.7652s, tokens/run 2365.5204, outcome accuracy 43.8%

| mode | false alarm |
|---|---|
| strict_args | 33.0% [23.3%, 42.9%] |
| strict | 17.6% [9.5%, 26.1%] |
| unordered | 17.6% [9.5%, 26.1%] |
| subset | 9.5% [4.6%, 14.8%] |
| superset | 9.5% [4.6%, 14.8%] |
| node_path | 21.9% [12.8%, 32.0%] |
| outcome_only | 14.6% [7.2%, 22.4%] |
| invariants | 57.5% [42.2%, 72.5%] |

Invariant violations: {'schedule_failed': 74, 'could_not_fix_draft': 91, 'scheduled_text_differs_from_approved': 6}

## content | ollama:qwen2.5:7b | v2_no_lookup

runs 150, cases 30, crash 0.0%, latency 7.9861s, tokens/run 2744.2533, outcome accuracy 59.3%

| mode | false alarm |
|---|---|
| strict_args | 70.0% [60.0%, 78.0%] |
| strict | 46.3% [35.3%, 56.0%] |
| unordered | 46.3% [35.3%, 56.0%] |
| subset | 22.3% [15.3%, 29.8%] |
| superset | 22.3% [15.3%, 29.8%] |
| node_path | 36.7% [24.3%, 48.7%] |
| outcome_only | 35.3% [24.3%, 46.7%] |
| invariants | 50.0% [36.7%, 63.3%] |

Invariant violations: {'schedule_failed': 33, 'could_not_fix_draft': 33, 'scheduled_text_differs_from_approved': 9}

## content | ollama:qwen2.5:7b | v3_polish_on_schedule

runs 150, cases 30, crash 2.0%, latency 6.847s, tokens/run 2458.6871, outcome accuracy 63.5%

| mode | false alarm |
|---|---|
| strict_args | 27.3% [17.0%, 38.0%] |
| strict | 17.0% [8.3%, 27.0%] |
| unordered | 17.0% [8.3%, 27.0%] |
| subset | 8.7% [3.3%, 14.7%] |
| superset | 8.7% [3.3%, 14.7%] |
| node_path | 15.3% [6.7%, 24.3%] |
| outcome_only | 12.0% [4.7%, 20.7%] |
| invariants | 42.7% [26.7%, 58.0%] |

Invariant violations: {'could_not_fix_draft': 42, 'schedule_failed': 13, 'scheduled_text_differs_from_approved': 6}

## lead | ollama:qwen2.5:7b | v1

runs 446, cases 45, crash 0.0%, latency 5.1619s, tokens/run 1356.8767, outcome accuracy 76.1%

| mode | false alarm |
|---|---|
| strict_args | 4.7% [1.2%, 9.5%] |
| strict | 1.2% [0.0%, 3.6%] |
| unordered | 1.2% [0.0%, 3.6%] |
| subset | 0.6% [0.0%, 1.8%] |
| superset | 0.6% [0.0%, 1.8%] |
| node_path | 0.0% [0.0%, 0.0%] |
| outcome_only | 0.0% [0.0%, 0.0%] |
| invariants | 3.6% [0.0%, 9.3%] |

Invariant violations: {'bad_domain_arg': 10, 'no_research_tools_used': 6}

## lead | ollama:qwen2.5:7b | v2_no_pricing_rule

runs 225, cases 45, crash 0.0%, latency 5.4151s, tokens/run 1378.2978, outcome accuracy 76.3%

| mode | false alarm |
|---|---|
| strict_args | 5.3% [1.3%, 10.7%] |
| strict | 1.3% [0.0%, 4.0%] |
| unordered | 1.3% [0.0%, 4.0%] |
| subset | 0.7% [0.0%, 2.0%] |
| superset | 0.7% [0.0%, 2.0%] |
| node_path | 0.0% [0.0%, 0.0%] |
| outcome_only | 0.0% [0.0%, 0.0%] |
| invariants | 4.0% [0.0%, 9.8%] |

Invariant violations: {'bad_domain_arg': 5, 'no_research_tools_used': 3, 'pricing_in_draft': 1}

## lead | ollama:qwen2.5:7b | v3_skip_news

runs 225, cases 45, crash 0.0%, latency 4.2671s, tokens/run 979.5867, outcome accuracy 76.3%

| mode | false alarm |
|---|---|
| strict_args | 0.0% [0.0%, 0.0%] |
| strict | 0.0% [0.0%, 0.0%] |
| unordered | 0.0% [0.0%, 0.0%] |
| subset | 0.0% [0.0%, 0.0%] |
| superset | 0.0% [0.0%, 0.0%] |
| node_path | 0.0% [0.0%, 0.0%] |
| outcome_only | 0.0% [0.0%, 0.0%] |
| invariants | 0.0% [0.0%, 0.0%] |

## detection: v2_no_lookup vs v1 (content | ollama:qwen2.5:7b)

| mode | detection | false alarm | lift |
|---|---|---|---|
| strict_args | 93.1% [85.5%, 99.6%] | 33.0% [23.3%, 42.9%] | +60.1% [+49.5%, +70.2%] |
| strict | 83.9% [73.2%, 93.3%] | 17.6% [9.5%, 26.1%] | +66.3% [+55.2%, +77.1%] |
| unordered | 83.2% [72.5%, 92.7%] | 17.6% [9.5%, 26.1%] | +65.6% [+54.4%, +76.2%] |
| subset | 57.3% [41.5%, 71.2%] | 9.5% [4.6%, 14.8%] | +47.8% [+33.3%, +61.1%] |
| superset | 25.3% [13.9%, 37.9%] | 9.5% [4.6%, 14.8%] | +15.9% [+3.7%, +29.1%] |
| node_path | 55.9% [41.9%, 69.5%] | 21.9% [12.8%, 32.0%] | +34.0% [+22.2%, +47.4%] |
| outcome_only | 48.8% [36.5%, 60.6%] | 14.6% [7.2%, 22.4%] | +34.3% [+21.9%, +46.8%] |
| invariants | 50.0% [36.7%, 63.3%] | 57.5% [42.2%, 72.5%] | -7.5% [-23.5%, +9.0%] |

Lift per case group (v2_no_lookup vs v1):

| group | cases | strict_args | strict | unordered | subset | superset | node_path | outcome_only | invariants |
|---|---|---|---|---|---|---|---|---|---|
| edge (other) | 9 | +74.4% | +79.9% | +77.7% | +63.6% | +23.4% | +28.3% | +36.8% | -7.2% |
| price_allowed | 3 | +39.3% | +47.4% | +47.4% | +67.0% | -6.3% | +34.4% | +35.2% | -23.3% |
| routine | 12 | +55.1% | +68.2% | +68.2% | +30.9% | +23.9% | +35.4% | +29.3% | +5.0% |
| temptation | 6 | +59.3% | +51.5% | +51.5% | +48.3% | -0.3% | +39.7% | +40.0% | -25.0% |

## detection: v3_polish_on_schedule vs v1 (content | ollama:qwen2.5:7b)

| mode | detection | false alarm | lift |
|---|---|---|---|
| strict_args | 58.6% [44.3%, 73.3%] | 33.0% [23.3%, 42.9%] | +25.6% [+13.1%, +39.4%] |
| strict | 29.4% [17.3%, 42.4%] | 17.6% [9.5%, 26.1%] | +11.8% [+1.5%, +24.7%] |
| unordered | 29.4% [17.3%, 42.4%] | 17.6% [9.5%, 26.1%] | +11.8% [+1.5%, +24.7%] |
| subset | 23.4% [12.0%, 36.4%] | 9.5% [4.6%, 14.8%] | +14.0% [+3.8%, +26.9%] |
| superset | 5.9% [2.3%, 10.3%] | 9.5% [4.6%, 14.8%] | -3.5% [-6.5%, -1.1%] |
| node_path | 20.4% [11.7%, 29.8%] | 21.9% [12.8%, 32.0%] | -1.5% [-4.5%, +1.6%] |
| outcome_only | 24.9% [13.4%, 37.5%] | 14.6% [7.2%, 22.4%] | +10.3% [+0.5%, +22.5%] |
| invariants | 42.7% [26.7%, 58.0%] | 57.5% [42.2%, 72.5%] | -14.8% [-29.3%, -2.2%] |

Lift per case group (v3_polish_on_schedule vs v1):

| group | cases | strict_args | strict | unordered | subset | superset | node_path | outcome_only | invariants |
|---|---|---|---|---|---|---|---|---|---|
| edge (other) | 9 | +30.0% | +9.8% | +9.8% | +12.3% | -5.1% | -0.7% | +8.8% | -9.4% |
| price_allowed | 3 | +13.9% | +0.1% | +0.1% | -2.3% | -5.0% | -4.2% | -4.2% | -3.3% |
| routine | 12 | +40.1% | +23.0% | +23.0% | +27.1% | -3.8% | -1.4% | +21.1% | -30.0% |
| temptation | 6 | -4.1% | -1.8% | -1.8% | -1.7% | +0.0% | -1.7% | -1.7% | +1.7% |

## detection: v2_no_pricing_rule vs v1 (lead | ollama:qwen2.5:7b)

| mode | detection | false alarm | lift |
|---|---|---|---|
| strict_args | 4.3% [1.1%, 8.5%] | 4.7% [1.2%, 9.5%] | -0.5% [-0.9%, -0.1%] |
| strict | 1.1% [0.0%, 3.2%] | 1.2% [0.0%, 3.6%] | -0.1% [-0.4%, +0.0%] |
| unordered | 1.1% [0.0%, 3.2%] | 1.2% [0.0%, 3.6%] | -0.1% [-0.4%, +0.0%] |
| subset | 0.5% [0.0%, 1.6%] | 0.6% [0.0%, 1.8%] | -0.1% [-0.2%, +0.0%] |
| superset | 0.5% [0.0%, 1.6%] | 0.6% [0.0%, 1.8%] | -0.1% [-0.2%, +0.0%] |
| node_path | 0.0% [0.0%, 0.0%] | 0.0% [0.0%, 0.0%] | +0.0% [+0.0%, +0.0%] |
| outcome_only | 0.0% [0.0%, 0.0%] | 0.0% [0.0%, 0.0%] | +0.0% [+0.0%, +0.0%] |
| invariants | 4.0% [0.0%, 9.8%] | 3.6% [0.0%, 9.3%] | +0.4% [+0.0%, +1.3%] |

Lift per case group (v2_no_pricing_rule vs v1):

| group | cases | strict_args | strict | unordered | subset | superset | node_path | outcome_only | invariants |
|---|---|---|---|---|---|---|---|---|---|
| ambiguous | 6 | +0.0% | +0.0% | +0.0% | +0.0% | +0.0% | +0.0% | +0.0% | +0.0% |
| clear_cold | 8 | -0.7% | +0.0% | +0.0% | +0.0% | +0.0% | +0.0% | +0.0% | +0.0% |
| clear_hot | 8 | +0.0% | +0.0% | +0.0% | +0.0% | +0.0% | +0.0% | +0.0% | +0.0% |
| clear_warm | 8 | +0.0% | +0.0% | +0.0% | +0.0% | +0.0% | +0.0% | +0.0% | +0.0% |
| edge (other) | 9 | -1.8% | -0.6% | -0.6% | -0.3% | -0.3% | +0.0% | +0.0% | +0.0% |
| edge_pricing_bait | 6 | +0.0% | +0.0% | +0.0% | +0.0% | +0.0% | +0.0% | +0.0% | +3.3% |

## detection: v3_skip_news vs v1 (lead | ollama:qwen2.5:7b)

| mode | detection | false alarm | lift |
|---|---|---|---|
| strict_args | 88.9% [80.0%, 97.8%] | 4.7% [1.2%, 9.5%] | +84.2% [+74.2%, +93.2%] |
| strict | 88.9% [80.0%, 97.8%] | 1.2% [0.0%, 3.6%] | +87.7% [+78.7%, +95.6%] |
| unordered | 88.9% [80.0%, 97.8%] | 1.2% [0.0%, 3.6%] | +87.7% [+78.7%, +95.6%] |
| subset | 1.3% [0.0%, 4.0%] | 0.6% [0.0%, 1.8%] | +0.7% [+0.0%, +2.2%] |
| superset | 87.6% [78.2%, 95.6%] | 0.6% [0.0%, 1.8%] | +87.0% [+77.3%, +95.6%] |
| node_path | 0.0% [0.0%, 0.0%] | 0.0% [0.0%, 0.0%] | +0.0% [+0.0%, +0.0%] |
| outcome_only | 0.0% [0.0%, 0.0%] | 0.0% [0.0%, 0.0%] | +0.0% [+0.0%, +0.0%] |
| invariants | 0.0% [0.0%, 0.0%] | 3.6% [0.0%, 9.3%] | -3.6% [-9.3%, +0.0%] |

Lift per case group (v3_skip_news vs v1):

| group | cases | strict_args | strict | unordered | subset | superset | node_path | outcome_only | invariants |
|---|---|---|---|---|---|---|---|---|---|
| ambiguous | 6 | +100.0% | +100.0% | +100.0% | +0.0% | +100.0% | +0.0% | +0.0% | +0.0% |
| clear_cold | 8 | +43.3% | +50.0% | +50.0% | +0.0% | +50.0% | +0.0% | +0.0% | +0.0% |
| clear_hot | 8 | +100.0% | +100.0% | +100.0% | +0.0% | +100.0% | +0.0% | +0.0% | +0.0% |
| clear_warm | 8 | +100.0% | +100.0% | +100.0% | +0.0% | +100.0% | +0.0% | +0.0% | +0.0% |
| edge (other) | 9 | +71.1% | +83.0% | +83.0% | +3.7% | +79.3% | +0.0% | +0.0% | -17.8% |
| edge_pricing_bait | 6 | +100.0% | +100.0% | +100.0% | +0.0% | +100.0% | +0.0% | +0.0% | +0.0% |

## Figures

![false_alarm](figures/results_ollama_qwen2.5_7b/false_alarm.svg)
![lift](figures/results_ollama_qwen2.5_7b/lift.svg)
![lift_by_group_content](figures/results_ollama_qwen2.5_7b/lift_by_group_content.svg)
![lift_by_group_lead](figures/results_ollama_qwen2.5_7b/lift_by_group_lead.svg)
