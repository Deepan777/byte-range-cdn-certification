# Workload acquisition

The public [Meta CDN workloads](https://cachelib.org/docs/Cache_Library_User_Guides/Cachebench_FB_HW_eval/) are distributed separately under the [CacheLib license](https://github.com/meta/CacheLib/blob/main/LICENSE). Consult the upstream terms before use. This directory contains no trace rows.

[fragments.json](../configs/fragments.json) lists the exact source URLs, file sizes, inclusive byte offsets and expected SHA-256 values for each local file. The source names are:

| Site | CSV |
|---|---|
| seattle | sea1c01_20250414_20250421_1.0000.csv |
| nha | rnha0c01_20230315_20230322_0.8000.csv |
| prn | rprn0c01_20230315_20230322_0.2000.csv |
| eag | reag0c01_20230315_20230322_0.2000.csv |

From the checkout root run `.\run.ps1 fetch` then `.\run.ps1 prepare`. The downloader requests 8 MiB at each of three positions per file (20%, 50%, 80%). It checks existing files and saves verified bytes under data/inputs as the manifest key plus .part, e.g. seattle2.part. If range requests fail, extract exactly start through stop (inclusive) in binary mode from the matching upstream file. Do not convert line endings. Supply all 12 parts and rerun fetch. A changed upstream version or a modified response will fail verification.

The reader drops the first partial line. The first eight fields are timestamp, object identifier, operation, object size, response bytes, header bytes and inclusive range endpoints. Operation 1 is required. Two -1 endpoints denote the entire object. Valid demands must have in-object ranges and positive responses with admissible headers. Body size may differ from range length by at most the larger of 512 bytes and 1% of length. Internally, intervals are half open.

For historical replay, raw rows 1–36,000 share a key dictionary and exclude objects with inconsistent sizes. Rows through 6,000 initialize the cache. Native evaluation starts at raw row 36,001 and maps (identifier, size) to a local integer **before** filtering. Prefix and suffix share the same mapping. The prefix uses 80 raw rows in profile 2 and 160 otherwise. The scored suffix contains eligible demands after that prefix. The two windows serve different purposes and have different key rules. No real object contents are needed.
