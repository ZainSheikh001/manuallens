# Retrieval evaluation: `ocr` on `all`

- Date: 2026-12-21T05:04:30+05:00  
- Commit: `014222d`
- Questions scored: 45 (unverified: 45)
- 95% CIs: percentile bootstrap, 1,000 resamples, seed 0

> **Provisional:** some gold questions are not yet verified by the owner.

## Overall

| Metric | Value [95% CI] |
| --- | --- |
| recall@1 | 0.111 [0.022, 0.222] |
| recall@5 | 0.422 [0.267, 0.578] |
| recall@10 | 0.533 [0.378, 0.667] |
| ndcg@10 | 0.311 [0.205, 0.410] |
| mrr | 0.241 [0.146, 0.335] |

## By question type

| Type | n | Recall@5 | nDCG@10 |
| --- | --- | --- | --- |
| diagram | 8 | 0.250 [0.000, 0.625] | 0.179 [0.038, 0.353] |
| error_code | 11 | 0.364 [0.091, 0.636] | 0.269 [0.086, 0.474] |
| table | 13 | 0.308 [0.077, 0.538] | 0.276 [0.120, 0.437] |
| text | 13 | 0.692 [0.385, 0.923] | 0.463 [0.251, 0.664] |

Retrieval latency: p50 27 ms, p95 37 ms

## Misses at Recall@5 (first 20)

| id | type | gold | top 3 retrieved | label |
| --- | --- | --- | --- | --- |
| e01 | error_code | daikin_ftxs_fdxs_l p104 | daikin_rs6300014 p1, daikin_rxt_a p111, fujitsu_astg30cmta p11 | _to label_ |
| e02 | error_code | daikin_ftxs_fdxs_l p104 | daikin_rx_w p159, daikin_rx_w p142, daikin_rxsq_ta p168 | _to label_ |
| e03 | error_code | daikin_ftxm_w p101 | daikin_rxsq_ta p205, daikin_rxsq_ta p194, daikin_skyair_rzq_tb p297 | _to label_ |
| e04 | error_code | daikin_ftxm_w p101 | daikin_rxt_a p79, daikin_rx_w p151, daikin_rxsq_ta p194 | _to label_ |
| e06 | error_code | daikin_rx_w p131 | daikin_rsd6412007 p28, daikin_rsd6412007 p25, daikin_rsd6412007 p17 | _to label_ |
| e08 | error_code | lg_wm8900hba p43 | lg_wm8900hba p1, lg_wm2077cw p1, daikin_rxsq_ta p169 | _to label_ |
| e11 | error_code | fujitsu_astg12cmca p12 | daikin_rx_w p119, daikin_multi_mxm_a p92, daikin_ftxs_fdxs_l p99 | _to label_ |
| t01 | table | daikin_ftxs_fdxs_l p152 | daikin_ftkb_axvju p76, daikin_multi_mxm_a p150, daikin_rx_w p196 | _to label_ |
| t02 | table | daikin_ftxs_fdxs_l p152 | daikin_multi_mxm_a p150, daikin_rx_w p196, daikin_rxt_a p121 | _to label_ |
| t03 | table | daikin_rxsq_ta p280 | daikin_skyair_rzq_tb p355, daikin_rx_w p196, daikin_multi_mxm_a p150 | _to label_ |
| t06 | table | daikin_ftxs_fdxs_l p16 | daikin_rsd6412007 p10, daikin_rsd6412007 p14, daikin_rsd6412007 p13 | _to label_ |
| t08 | table | fujitsu_astg12cmca p2 | daikin_rza_design p17, daikin_rza_design p10, daikin_rza_design p13 | _to label_ |
| t09 | table | fujitsu_astg12cmca p2 | daikin_rza_design p64, daikin_rza_design p63, daikin_rza_design p59 | _to label_ |
| t10 | table | lg_wm2077cw p13 | lg_wm8900hba p26, lg_wm8900hba p27, lg_wm8000 p23 | _to label_ |
| t11 | table | lg_wm2077cw p13 | lg_wm8900hba p30, lg_wm8900hba p29, lg_wm2077cw p16 | _to label_ |
| t12 | table | lg_wm2077cw p13 | lg_wm8900hba p26, lg_wm8900hba p27, lg_wm8000 p25 | _to label_ |
| d01 | diagram | fujitsu_astg12cmca p10 | daikin_rxsq_ta p221, daikin_skyair_rzq_tb p312, daikin_ftk_ftx_b p119 | _to label_ |
| d02 | diagram | fujitsu_astg12cmca p10 | fujitsu_abt54rba3w p46, fujitsu_abt54rba3w p44, fujitsu_art90tuaj p19 | _to label_ |
| d03 | diagram | fujitsu_astg12cmca p10 | fujitsu_art90tuaj p19, fujitsu_artc90latu p17, fujitsu_aut30rldw p55 | _to label_ |
| d04 | diagram | fujitsu_astg12cmca p10 | fujitsu_astg30cmta p21, fujitsu_auta45lclu p13, fujitsu_asta30lfc p23 | _to label_ |

## Configuration

```json
{
  "split": "all",
  "top_k": 10,
  "gold": "data\\gold\\questions.jsonl",
  "system": "ocr",
  "embed_model": "BAAI/bge-small-en-v1.5",
  "chunk_tokens": 500,
  "overlap_tokens": 50,
  "pages": 3162,
  "chunks": 4835,
  "ocr_chunks": 44,
  "pages_without_chunks": 10,
  "chunk_tokens_median": 340,
  "chunk_tokens_p95": 502,
  "chunks_over_512_tokens": 0
}
```
