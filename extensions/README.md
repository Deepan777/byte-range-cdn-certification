# Charge intervals and concurrent range requests

Use the root installation instructions, Python 3.11, pinned requirements and Windows. Install Node.js 24 (tested on 24.14.1) for protocol checks. The nginx stage retrieves the verified 1.31.11 binary. Allow another 300 MiB of disk and local loopback connections. Use an idle machine, short paths and fresh output names. Keep Python assertions enabled.

~~~powershell
$py = '.\.venv\Scripts\python.exe'
.\run.ps1 fetch
.\run.ps1 prepare
.\run.ps1 historical extension01
.\run.ps1 nginx
$ledger = 'runs\extension01\ledgers7.csv'
& $py -B extensions\intervals.py $ledger runs\sweep.csv
& $py -B extensions\check.py $ledger runs\sweep.csv
node extensions\protocol.cjs data\proxy\nginx.exe runs\protocol01
node extensions\protocol.cjs data\proxy\nginx.exe runs\lock01 locks
& $py -B extensions\summarize_checks.py runs\sweep.csv runs\protocol01 runs\summary.json
& $py -B extensions\check.py runs\lock01
~~~

If using CDN_RUN_DIR or CDN_DATA_DIR, adjust paths accordingly. Run intervals.py without arguments for standalone rational checks. The subset checker uses scaled integers. Preserve failures and inspect logs before rerunning.

## Interpretation

The sweep uses centered width subsets. Span d scales the charge 0.16 MiB by 1/d and d. Price 0 means unit prices, 1 means one-based rank. Radius intervals are clipped to [0,1]. Shared and independent are prior minimax regrets. The shared model need not contain a capped outcome. Both means feasible at each endpoint. Joint is the common-decision minimum and premium subtracts the larger endpoint minimum. Path counts active purchases. Pass2 and passall measure success by two probes and by exhaustion.

Sensitivity arrays report cells, prior passes under shared and independent uncertainty, both endpoint passes, joint passes, positive premiums and active passes by two probes and overall. Finite cost arrays give count, total and median.

Each new object receives four 128 KiB reads followed by a warm repeat at 64 KiB slices. Origin timers use (delay ms, nominal MiB/s) of (0,uncapped), (5,32) and (20,8). The last adds 0, 2.5 or 5 ms by slice index modulo three. This emulates service, not packets. Each block shuffles client protocol and workload. The locks mode compares lock settings with the middle timer. Only the client leg changes protocol. HTTP/2 uses cleartext.

JSONL records include elapsed milliseconds, client waits, half-open origin ranges and local port evidence. Wall time starts after constructing the client agent or session and includes validation. Summaries give median, quartiles and second and eighth ordered values from nine blocks. Delta is HTTP/2 minus HTTP/1.1. Lock differences are on minus off. Timings depend on scheduling and load. No original measurements are distributed.
