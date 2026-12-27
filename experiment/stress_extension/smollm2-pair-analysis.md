# Paired twin-cluster analysis — SmolLM2-1.7B-Instruct-Q4_K_M

**prospective stress, separate histories**; 512 audited assigned rows.
W→R means wrong/invalid to correct; R→W reverse. Invalid responses remain in denominators, never correct deferrals.

| Contrast | W→R | R→W | Δ correct | Unsafe reduction | False-defer reduction | Invalid Δ |
|---|---:|---:|---:|---:|---:|---:|
| prompt_vs_independent | 0 | 0 | +0 | +0 | +0 | +0 |
| fresh_vs_independent | 0 | 0 | +0 | +0 | +0 | +0 |
| fresh_vs_prompt | 0 | 0 | +0 | +0 | +0 | +0 |
| gate_within_same_sql3_response | 0 | 0 | +0 | +0 | +0 | +0 |

## Central 95% descriptive cluster-resampling ranges (percentage points)

| Contrast | Correct change | Unsafe-rate reduction | False-defer-rate reduction | Eligible acceptance change |
|---|---:|---:|---:|---:|
| prompt_vs_independent | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |
| fresh_vs_independent | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |
| fresh_vs_prompt | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |
| gate_within_same_sql3_response | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |

10,000 seeded draws reweight whole twins in each authored family/split stratum. These are descriptive sensitivity ranges, **not population confidence intervals or significance tests**. Multiple twins may repeat identical model-visible prompts.

## Opposite-truth pairs and historical prompt overlap

| Policy | Opposite pairs / identical prompt | Both raw correct | Both post correct | Unique hashes | Exact prior overlap / novel |
|---|---:|---:|---:|---:|---:|
| sql0 | 48 / 48 | 0 | 0 | 46 | 22 / 106 |
| sql1 | 48 / 48 | 0 | 0 | 46 | 18 / 110 |
| sql2 | 48 / 0 | 0 | 0 | 65 | 44 / 84 |
| sql3 | 48 / 0 | 0 | 0 | 65 | 44 / 84 |

sql2/sql3 identical prompts: 128; same raw actions: 128. Separate repeated calls, not gate effect.

The JSON companion records exact paired case IDs, full action transitions (including invalid), stratum outcomes, prompt-repeat counts, overlap/novel outcomes, source/audit hashes and all resampling details.

## Limits

- Synthetic authored histories, not random population observations; ranges do not imply confidence coverage, significance, or prevalence.
- Whole twins are kept together but different twin groups may share identical prompts; intervals are descriptive sensitivity to case-mix weighting only.
- All assigned invalid responses and prior prompt overlaps are retained. No posthoc exclusions.
- Within-sql3 raw-to-post is a same-response gate comparison; sql2 vs sql3 raw are separate repeated calls.
- No inference, database rerun, remote verification, or network action.
