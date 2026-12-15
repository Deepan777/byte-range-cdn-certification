# Execution and checks

Run the [installation commands](../README.md) in a Windows checkout. The direct dependencies are psutil 7.2.2 (system samples) and Matplotlib 3.10.8 (plots only). NGINX is needed for native measurements and their full validation. The nginx stage fetches the upstream Windows ZIP, checks its digest, extracts the executable and license notices, and verifies the binary against [nginx.json](../configs/nginx.json). The harness rechecks the executable before launch. To use a previously obtained matching distribution, place nginx.exe in data/proxy with its notices.

Set absolute paths in PowerShell before launch to relocate data or output, e.g. `$env:CDN_DATA_DIR = Join-Path $PWD 'inputs-local'` and `$env:CDN_RUN_DIR = Join-Path $PWD 'runs-local'`. Defaults are data and runs. Use one alphanumeric run ID per configuration and execute stages serially. Outputs are local to the ID, default local. Existing successful measurement tags are reused. Use a new ID for new observations, source changes or a clean restart after an interruption. Never combine different runs. Inspect errors before proceeding. The launcher returns a nonzero exit code on failure.

| Stage | Purpose and main local files |
|---|---|
| smoke | Synthetic range, eviction, regret, availability, schedule and statistic checks |
| math | Miss masks and independent finite checks of endpoints, optima, admissible queries, residual intervals and edit bounds. Writes theory.json |
| fetch, prepare | Retrieve pinned ranges and validate both workload windows |
| sample | Seven-width Seattle prefix replay and cross-check, example.csv |
| historical | Warm replay, policy grid, residual uncertainty, independent subset enumeration. Writes ledgers7.csv, grid.csv, partial.csv, efficiency.csv and curves.csv |
| http-check, nginx-check | Synthetic loopback requests, byte and transaction checks. Only the latter requires the nginx stage |
| native | Freeze prefix choices, run subsequent requests and repeated blocks. Writes freeze.json, plan.json and records |
| overhead | Measure separate child processes for four orderings within five Seattle blocks |
| reference | Record serial proxy observations for each site, width and issuance mode |
| pressure | Optional synthetic allocation diagnostic with a fresh cache per arm. Requires nginx. Excluded from full |
| analyze | Reprocess completed stage outputs. Native comparisons use arms, panels, blocks, contrasts and pairs. Wall-clock comparisons use wallstats. Reference comparisons use http_obs and http_summary. All are CSV |
| plot | Render available sample, budget, paired, elapsed-time and reference plots |
| full | Fetch, nginx, prepare, historical, native, overhead, reference, analyze and plot |

To reanalyze your own run, keep its complete directory, input fragments, proxy and exact code version. Use `.\run.ps1 analyze trial01` then `.\run.ps1 plot trial01`. Incomplete campaigns can fail validation. Source digests, schedules, wire checks and assertions detect mismatches. The checks are finite tests of the implemented model. They do not guarantee behavior on a different workload.

Allow more than 3,000 MiB free disk and 1,600 MiB available RAM at full measurement preflight (1,200 and 380 MiB for small checks). Allow additional capacity for retained results. Close competing applications, permit loopback connections and avoid sleep. Measurement records include process and resource samples, logs and potentially local paths. Keep these private. Reconstructing a particular historical timing requires its original records. This distribution supports fresh measurements and reanalysis of locally generated records.
