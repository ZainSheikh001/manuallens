# Retrieval evaluation: `bm25` on `all`

- Date: 2026-12-21T02:27:56+05:00  
- Commit: `229d0bc-dirty`
- Questions scored: 45 (unverified: 45)
- 95% CIs: percentile bootstrap, 1,000 resamples, seed 0

> **Provisional:** some gold questions are not yet verified by the owner.

## Overall

| Metric | Value [95% CI] |
| --- | --- |
| recall@1 | 0.244 [0.133, 0.378] |
| recall@5 | 0.667 [0.533, 0.800] |
| recall@10 | 0.733 [0.600, 0.867] |
| ndcg@10 | 0.492 [0.389, 0.607] |
| mrr | 0.414 [0.310, 0.525] |

## By question type

| Type | n | Recall@5 | nDCG@10 |
| --- | --- | --- | --- |
| diagram | 8 | 0.875 [0.625, 1.000] | 0.578 [0.361, 0.774] |
| error_code | 11 | 0.545 [0.273, 0.818] | 0.379 [0.178, 0.595] |
| table | 13 | 0.615 [0.385, 0.846] | 0.476 [0.264, 0.697] |
| text | 13 | 0.692 [0.462, 0.923] | 0.551 [0.372, 0.732] |

Retrieval latency: p50 32 ms, p95 61 ms

## Misses at Recall@5 (first 15)

| id | type | gold | top 3 retrieved | label |
| --- | --- | --- | --- | --- |
| e03 | error_code | daikin_ftxm_w p101 | daikin_ftxm_w p89, daikin_ftxm_w p21, daikin_multi_mxm_a p94 | _to label_ |
| e04 | error_code | daikin_ftxm_w p101 | daikin_ftxm_w p89, daikin_ftxm_w p21, daikin_ftxm_w p28 | _to label_ |
| e05 | error_code | daikin_skyair_rzq_tb p252 | daikin_rx_w p131, daikin_rx_w p146, daikin_skyair_rzq_tb p1 | _to label_ |
| e08 | error_code | lg_wm8900hba p43 | lg_wm8900hba p55, lg_wm8900hba p56, lg_wm8900hba p51 | _to label_ |
| e11 | error_code | fujitsu_astg12cmca p12 | daikin_ftxm_w p61, fujitsu_abt54rba3w p10, fujitsu_abt54rba3w p9 | _to label_ |
| t03 | table | daikin_rxsq_ta p280 | daikin_ftk_ftx_b p95, daikin_rx_w p196, daikin_rxsq_ta p279 | _to label_ |
| t05 | table | daikin_ftxs_fdxs_l p16 | daikin_rs6200006 p116, whirlpool_w11254174 p6, fujitsu_art54luak p2 | _to label_ |
| t10 | table | lg_wm2077cw p13 | lg_wm8900hba p26, lg_wm8900hba p27, lg_wm8900hba p29 | _to label_ |
| t11 | table | lg_wm2077cw p13 | lg_wm2077cw p16, lg_wm8000 p7, lg_wm8000 p27 | _to label_ |
| t12 | table | lg_wm2077cw p13 | lg_wm8900hba p27, lg_wm8900hba p26, lg_wm8000 p25 | _to label_ |
| d04 | diagram | fujitsu_astg12cmca p10 | daikin_ftk_ftx_b p75, daikin_ftkb_axvju p17, daikin_ftk_ftx_b p77 | _to label_ |
| x01 | text | daikin_ftxs_fdxs_l p393 | daikin_ftxm_w p160, daikin_ftk_ftx_b p105, daikin_rx_w p211 | _to label_ |
| x03 | text | daikin_ftxs_fdxs_l p10 | daikin_rx_w p12, daikin_skyair_rzq_tb p12, daikin_multi_mxm_a p13 | _to label_ |
| x04 | text | daikin_ftxs_fdxs_l p90 | daikin_ftxs_fdxs_l p398, daikin_ftxs_fdxs_l p87, daikin_rsd6412007 p6 | _to label_ |
| x10 | text | lg_wm2077cw p16 | lg_wm2077cw p11, lg_wm8900hba p33, lg_wm2077cw p1 | _to label_ |

## Configuration

```json
{
  "split": "all",
  "top_k": 10,
  "gold": "data\\gold\\questions.jsonl",
  "system": "bm25",
  "bm25": "rank_bm25.BM25Okapi k1=1.2 b=0.75",
  "pages": 3162
}
```
