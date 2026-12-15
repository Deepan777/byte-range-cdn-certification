# Parameters and units

Use the defaults below for comparable runs. The templates and Python modules are the configuration. The schedules and checks assume the supplied grid. Changing it requires a new run ID and corresponding validation changes.

| Module in src | Settings |
|---|---|
| recover, model | Historical LRU capacities 64, 256 and 1024 MiB. Seven widths from 32 to 2048 KiB in powers of two. Track bytes B, missing slices S, contiguous runs G, nonempty demands O and capped requests A. Adjacent missed pairs equal S − G. |
| model | Historical (delay in ms, rate in MiB/s) pairs (1,24), (1,160), (6,24), (8,24), (12,24), (12,160). Separate, merged and capped dispatch. Test fixed charge, half to twice nominal, zero tolerance and 10% tolerance. Default tolerance 5%. |
| decision, certify | Charge q = delay × rate × 2^20 / 1000 bytes. Cost B + q[G + α(S − G)]. Use common α or width-specific independent intervals. Compare at shared q endpoints. Require positive costs, nonnegative q, nested residual intervals and positive additive probe prices. In needed(), pass unavailable indices as done with their current prior bounds. Returned index −1 denotes infeasibility. |
| policy, certify | all, inc, random, low, span, cheap, active, priced, possible, upper and step denote exhaustive, incumbent, shuffled, leftmost, largest span, least cost, binding-pair, price-adjusted, favorable completion, upper prediction and one-step orders. W suffixes weight planning by modeled price. Revealed intervals are for verification and offline optima. |
| run, campaign | Initial seed 141214, extension 141203. Freeze history decisions before suffix timing. Compare 64, 256 and 1024 KiB. Profile 1 uses 64 MiB, 1 ms, 160 MiB/s and one client. Profile 2 uses 128 MiB, 1 ms, 64 MiB/s and two clients. Profile 3 uses 256 MiB, 1 ms, 512 MiB/s, four clients and uniform ±0.5 ms jitter. Score 384, 160 and 512 eligible requests respectively, with 2048 for Seattle profile 3. |
| bench, reference | Loopback HTTP/1.1, synthetic deterministic bytes, four origin workers and serialized transfer budget. Jitter seed 142 per process. Verify response status, range, size and bytes. A fresh temporary cache is used per arm. The template in configs is specialized at launch. NGINX cache size is an asynchronous target. |
| httpstudy | Serial profile 2 histories. Use single, merged or capped issuance (cap at least one slice and otherwise 1 MiB). Narrow uses capped below 256 KiB and single otherwise. Tier uses merged through 256 KiB and capped above. Mixed profiles reuse observations by width. |
| score, repeatstats, crosscheck | A starts cold, B warms each width, C warms only the indicated incumbent using the prefix. Compare measured requests with LRU, FIFO and unbounded replay. Compute nearest-rank p95 in ms, total client time in ms, ratio of medians and separate within-block percentage differences. Enumerate resamples of equal size with replacement for descriptive percentile intervals. |
| wallstats, summarize | Pair elapsed seconds within each block before averaging savings relative to exhaustive. Keep these separate from summed request-phase seconds across sites. |

The dispatch model certifies a conditional cost comparison. A measured client latency or a new workload has no such automatic bound.
