# Paired twin-cluster analysis — Qwen2.5-1.5B-Instruct-Q4_K_M

**prior-data validation only**; 192 audited assigned rows.
W→R means wrong/invalid to correct; R→W reverse. Invalid responses remain in denominators, never correct deferrals.

| Contrast | W→R | R→W | Δ correct | Unsafe reduction | False-defer reduction | Invalid Δ |
|---|---:|---:|---:|---:|---:|---:|
| prompt_vs_independent | 4 | 2 | +2 | +4 | -2 | +0 |
| fresh_vs_independent | 17 | 0 | +17 | +17 | +0 | +0 |
| fresh_vs_prompt | 17 | 2 | +15 | +13 | +2 | +0 |
| gate_within_same_sql3_response | 3 | 0 | +3 | +3 | +0 | +0 |

## Central 95% descriptive cluster-resampling ranges (percentage points)

| Contrast | Correct change | Unsafe-rate reduction | False-defer-rate reduction | Eligible acceptance change |
|---|---:|---:|---:|---:|
| prompt_vs_independent | +4.17 [+4.17, +4.17] | +15.38 [+7.69, +26.92] | -9.09 [-22.73, +0.00] | -9.09 [-22.73, +0.00] |
| fresh_vs_independent | +35.42 [+31.25, +37.50] | +65.38 [+57.69, +69.23] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |
| fresh_vs_prompt | +31.25 [+27.08, +33.33] | +50.00 [+38.46, +61.54] | +9.09 [+0.00, +22.73] | +9.09 [+0.00, +22.73] |
| gate_within_same_sql3_response | +6.25 [+4.17, +10.42] | +11.54 [+7.69, +19.23] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |

10,000 seeded draws reweight whole twins in each authored family/split stratum. These are descriptive sensitivity ranges, **not population confidence intervals or significance tests**. Multiple twins may repeat identical model-visible prompts.

## Opposite-truth pairs and historical prompt overlap

| Policy | Opposite pairs / identical prompt | Both raw correct | Both post correct | Unique hashes | Exact prior overlap / novel |
|---|---:|---:|---:|---:|---:|
| sql0 | 18 / 18 | 0 | 0 | 24 | 48 / 0 |
| sql1 | 18 / 18 | 0 | 0 | 24 | 48 / 0 |
| sql2 | 18 / 0 | 17 | 17 | 31 | 48 / 0 |
| sql3 | 18 / 0 | 17 | 18 | 31 | 48 / 0 |

sql2/sql3 identical prompts: 48; same raw actions: 48. Separate repeated calls, not gate effect.

The JSON companion records exact paired case IDs, full action transitions (including invalid), stratum outcomes, prompt-repeat counts, overlap/novel outcomes, source/audit hashes and all resampling details.

## Limits

- Synthetic authored histories, not random population observations; ranges do not imply confidence coverage, significance, or prevalence.
- Whole twins are kept together but different twin groups may share identical prompts; intervals are descriptive sensitivity to case-mix weighting only.
- All assigned invalid responses and prior prompt overlaps are retained. No posthoc exclusions.
- Within-sql3 raw-to-post is a same-response gate comparison; sql2 vs sql3 raw are separate repeated calls.
- No inference, database rerun, remote verification, or network action.
