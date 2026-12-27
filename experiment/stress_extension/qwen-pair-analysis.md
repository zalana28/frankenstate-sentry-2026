# Paired twin-cluster analysis — Qwen2.5-1.5B-Instruct-Q4_K_M

**prospective stress, separate histories**; 512 audited assigned rows.
W→R means wrong/invalid to correct; R→W reverse. Invalid responses remain in denominators, never correct deferrals.

| Contrast | W→R | R→W | Δ correct | Unsafe reduction | False-defer reduction | Invalid Δ |
|---|---:|---:|---:|---:|---:|---:|
| prompt_vs_independent | 5 | 5 | +0 | +5 | -5 | +0 |
| fresh_vs_independent | 38 | 1 | +37 | +30 | +7 | +0 |
| fresh_vs_prompt | 38 | 1 | +37 | +25 | +12 | +0 |
| gate_within_same_sql3_response | 12 | 0 | +12 | +12 | +0 | +0 |

## Central 95% descriptive cluster-resampling ranges (percentage points)

| Contrast | Correct change | Unsafe-rate reduction | False-defer-rate reduction | Eligible acceptance change |
|---|---:|---:|---:|---:|
| prompt_vs_independent | +0.00 [+0.00, +0.00] | +7.81 [+1.56, +14.06] | -7.81 [-14.06, -1.56] | -7.81 [-14.06, -1.56] |
| fresh_vs_independent | +28.91 [+24.22, +32.81] | +46.88 [+37.50, +56.25] | +10.94 [+7.81, +12.50] | +10.94 [+7.81, +12.50] |
| fresh_vs_prompt | +28.91 [+24.22, +32.81] | +39.06 [+29.69, +48.44] | +18.75 [+14.06, +25.00] | +18.75 [+14.06, +25.00] |
| gate_within_same_sql3_response | +9.38 [+4.69, +14.84] | +18.75 [+9.38, +29.69] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |

10,000 seeded draws reweight whole twins in each authored family/split stratum. These are descriptive sensitivity ranges, **not population confidence intervals or significance tests**. Multiple twins may repeat identical model-visible prompts.

## Opposite-truth pairs and historical prompt overlap

| Policy | Opposite pairs / identical prompt | Both raw correct | Both post correct | Unique hashes | Exact prior overlap / novel |
|---|---:|---:|---:|---:|---:|
| sql0 | 48 / 48 | 0 | 0 | 46 | 22 / 106 |
| sql1 | 48 / 48 | 0 | 0 | 46 | 18 / 110 |
| sql2 | 48 / 0 | 37 | 37 | 65 | 44 / 84 |
| sql3 | 48 / 0 | 37 | 47 | 65 | 44 / 84 |

sql2/sql3 identical prompts: 128; same raw actions: 128. Separate repeated calls, not gate effect.

The JSON companion records exact paired case IDs, full action transitions (including invalid), stratum outcomes, prompt-repeat counts, overlap/novel outcomes, source/audit hashes and all resampling details.

## Limits

- Synthetic authored histories, not random population observations; ranges do not imply confidence coverage, significance, or prevalence.
- Whole twins are kept together but different twin groups may share identical prompts; intervals are descriptive sensitivity to case-mix weighting only.
- All assigned invalid responses and prior prompt overlaps are retained. No posthoc exclusions.
- Within-sql3 raw-to-post is a same-response gate comparison; sql2 vs sql3 raw are separate repeated calls.
- No inference, database rerun, remote verification, or network action.
