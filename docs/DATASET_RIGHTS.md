# Research source rights and attribution

The four acquired datasets remain ignored under `datasets/`. Their local `manifest.json` files bind source URLs, versions where known, file sizes and SHA-256 hashes. The Phase 06 acquisition report records integrity, schemas and quality. Do not package raw files in the software release, upload complete datasets to Supabase or treat the sources as one supply chain.

| Source | Publisher record and attribution | Rights status |
| --- | --- | --- |
| Walmart M5 | [Kaggle M5 Forecasting Accuracy](https://www.kaggle.com/competitions/m5-forecasting-accuracy/data), competition source; local manifest has no pinned source version | Redistribution permission was not established. Keep raw M5 and derived row-level data out of the release pending a source-rights decision. |
| FreshRetailNet-50K | [Dingdong Limited dataset card](https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K), pinned local revision `08c1fab7f9257bc73679d415d65d644165d351d4` | Publisher card identifies CC BY 4.0. Credit publisher and link license if distributing permitted extracts. |
| DataCo Supply Chain | [Fabian Constante, Fernando Silva and António Pereira, DataCo SMART SUPPLY CHAIN FOR BIG DATA ANALYSIS, version 5, DOI 10.17632/8gx2fvg2k6.5](https://data.mendeley.com/datasets/8gx2fvg2k6/5) | Publisher identifies CC BY 4.0. Its raw file contains personal fields; the bounded adapter excludes those fields. |
| UCI Online Retail II | [Daqing Chen, Online Retail II, UCI, DOI 10.24432/C5CG6D](https://archive.ics.uci.edu/dataset/502/online+retail+ii) | Publisher identifies CC BY 4.0; recorded unit prices are GBP. |

CC BY 4.0 attribution applies to those three datasets, not to unrelated software or the academic synopsis. The repository MIT [LICENSE](../LICENSE) covers the owner's software as documented in [ATTRIBUTION.md](../ATTRIBUTION.md); third-party packages keep their own licenses. The synopsis has a separate ownership and attribution record and no automatic MIT grant. Public release of row-level research data, including M5-derived rows, requires a separate rights review. Aggregate findings and source citations can accompany the academic report without including raw source files.
