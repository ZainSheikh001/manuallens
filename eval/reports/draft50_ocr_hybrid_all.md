# Retrieval evaluation: `ocr_hybrid` on `all`

- Date: 2026-12-21T05:05:11+05:00  
- Commit: `014222d-dirty`
- Questions scored: 45 (unverified: 45)
- 95% CIs: percentile bootstrap, 1,000 resamples, seed 0

> **Provisional:** some gold questions are not yet verified by the owner.

## Overall

| Metric | Value [95% CI] |
| --- | --- |
| recall@1 | 0.333 [0.200, 0.489] |
| recall@5 | 0.556 [0.400, 0.689] |
| recall@10 | 0.756 [0.622, 0.867] |
| ndcg@10 | 0.516 [0.395, 0.628] |
| mrr | 0.443 [0.324, 0.563] |

## By question type

| Type | n | Recall@5 | nDCG@10 |
| --- | --- | --- | --- |
| diagram | 8 | 0.750 [0.375, 1.000] | 0.519 [0.266, 0.752] |
| error_code | 11 | 0.364 [0.091, 0.636] | 0.381 [0.170, 0.596] |
| table | 13 | 0.462 [0.154, 0.769] | 0.518 [0.292, 0.727] |
| text | 13 | 0.692 [0.462, 0.923] | 0.626 [0.402, 0.833] |

Retrieval latency: p50 37 ms, p95 64 ms

## Misses at Recall@5 (first 20)

| id | type | gold | top 3 retrieved | label |
| --- | --- | --- | --- | --- |
| e01 | error_code | daikin_ftxs_fdxs_l p104 | daikin_rsd6412007 p6, daikin_rsd6412007 p7, daikin_rsd6412007 p9 | _to label_ |
| e03 | error_code | daikin_ftxm_w p101 | daikin_rxsq_ta p205, daikin_rxt_a p79, daikin_multi_mxm_a p98 | _to label_ |
| e04 | error_code | daikin_ftxm_w p101 | daikin_ftxm_w p89, daikin_rxt_a p79, daikin_multi_mxm_a p98 | _to label_ |
| e05 | error_code | daikin_skyair_rzq_tb p252 | daikin_rx_w p146, daikin_rxsq_ta p176, daikin_rx_w p131 | _to label_ |
| e06 | error_code | daikin_rx_w p131 | daikin_rsd6412007 p28, daikin_rx_w p139, daikin_rsd6412007 p25 | _to label_ |
| e08 | error_code | lg_wm8900hba p43 | lg_wm8900hba p51, lg_wm8900hba p1, lg_wm8000 p39 | _to label_ |
| e11 | error_code | fujitsu_astg12cmca p12 | fujitsu_abt54rba3w p9, fujitsu_abt54rba3w p10, daikin_ftxs_fdxs_l p96 | _to label_ |
| t01 | table | daikin_ftxs_fdxs_l p152 | daikin_multi_mxm_a p150, daikin_ftkb_axvju p75, daikin_rxt_a p121 | _to label_ |
| t03 | table | daikin_rxsq_ta p280 | daikin_rx_w p196, daikin_ftk_ftx_b p95, daikin_multi_mxm_a p150 | _to label_ |
| t05 | table | daikin_ftxs_fdxs_l p16 | daikin_skyair_rzq_tb p92, daikin_rs6200006 p116, fujitsu_abt54rba3w p2 | _to label_ |
| t08 | table | fujitsu_astg12cmca p2 | daikin_rza_design p17, daikin_rza_design p18, daikin_rza_design p13 | _to label_ |
| t10 | table | lg_wm2077cw p13 | lg_wm8900hba p26, lg_wm8900hba p27, lg_wm8900hba p25 | _to label_ |
| t11 | table | lg_wm2077cw p13 | lg_wm2077cw p16, lg_wm8900hba p30, lg_wm8900hba p29 | _to label_ |
| t12 | table | lg_wm2077cw p13 | lg_wm8900hba p26, lg_wm8900hba p27, lg_wm8000 p25 | _to label_ |
| d01 | diagram | fujitsu_astg12cmca p10 | daikin_multi_mxm_a p35, daikin_multi_mxm_a p33, daikin_ftk_ftx_b p118 | _to label_ |
| d04 | diagram | fujitsu_astg12cmca p10 | daikin_ftk_ftx_b p75, daikin_ftk_ftx_b p77, daikin_ftxs_fdxs_l p31 | _to label_ |
| x01 | text | daikin_ftxs_fdxs_l p393 | daikin_rsd6412007 p6, daikin_rsd6412007 p9, daikin_ftxm_w p160 | _to label_ |
| x03 | text | daikin_ftxs_fdxs_l p10 | daikin_rsd6412007 p25, daikin_rx_w p12, daikin_ftxs_fdxs_l p414 | _to label_ |
| x04 | text | daikin_ftxs_fdxs_l p90 | daikin_rsd6412007 p14, daikin_ftxs_fdxs_l p87, daikin_rsd6412007 p6 | _to label_ |
| x13 | text | daikin_ftxs_fdxs_l p90 | daikin_rsd6412007 p47, daikin_ftxs_fdxs_l p231, daikin_ftxs_fdxs_l p196 | _to label_ |

## Configuration

```json
{
  "split": "all",
  "top_k": 10,
  "gold": "data\\gold\\questions.jsonl",
  "system": "ocr_hybrid",
  "rrf_k": 60,
  "embed_model": "BAAI/bge-small-en-v1.5",
  "chunk_tokens": 500,
  "overlap_tokens": 50,
  "pages": 3162,
  "chunks": 4835,
  "ocr_chunks": 44,
  "pages_without_chunks": 10,
  "chunk_tokens_median": 340,
  "chunk_tokens_p95": 502,
  "chunks_over_512_tokens": 0,
  "bm25": "rank_bm25.BM25Okapi k1=1.2 b=0.75"
}
```
