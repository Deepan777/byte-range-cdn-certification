# Byte-Range CDN Configuration Certification

Windows research software for byte-range cache replay, origin-dispatch modeling, relative-regret certification, sequential measurement selection and loopback HTTP validation.

## Getting started

Use a short checkout path on a Windows 11 x64 machine with Python 3.11 (tested with 3.11.5), PowerShell and curl.exe. Run from the checkout root.

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\run.ps1 smoke
.\run.ps1 math
.\run.ps1 http-check
~~~

The launcher prefers the local environment. Where PowerShell scripts are restricted, substitute `.\.venv\Scripts\python.exe -B src\workflow.py sample --run local` for `.\run.ps1 sample local` and change the stage as needed. Keep Python assertions enabled.

## Data and execution

~~~powershell
.\run.ps1 fetch
.\run.ps1 prepare
.\run.ps1 sample
.\run.ps1 plot
.\run.ps1 nginx
.\run.ps1 nginx-check
~~~

These commands retrieve and verify public trace ranges and NGINX 1.31.11 separately. The sample replays one prefix. Both HTTP checks use synthetic requests. Allow at least 1.2 GiB free for the checks. See [data acquisition](data/README.md).

For a fresh full run, use `.\run.ps1 full trial01` **or** run these stages after acquisition with a common new ID. Allow several hours on a quiet machine and at least 3 GiB free for measurements plus room for the environment, data and logs.

~~~powershell
.\run.ps1 historical trial01
.\run.ps1 native trial01
.\run.ps1 overhead trial01
.\run.ps1 reference trial01
.\run.ps1 analyze trial01
.\run.ps1 plot trial01
~~~

The native stage measures the subsequent workload. The separate reference proxy implements merged, capped and single-slice requests. Analysis compares measurement orders, computes paired contrasts and checks wire accounting. All measurements use localhost. No recorded timings are bundled. New timings depend on scheduling, load and cache management.

## Layout

- [configs](configs) contains source manifests and the proxy template.
- [src](src) contains preprocessing, replay, certification, campaign drivers and statistical checks.
- [tests](tests) contains synthetic regression tests. [plotting](plotting) renders local CSV summaries as SVG.
- [Workflow](docs/reproducibility.md) describes commands and outputs. [Configuration](docs/experimental_configuration.md) maps parameters, units and methods to source files.

## Additional checks

See [charge intervals and concurrent range requests](extensions/README.md) for exact subset verification, HTTP/2 and cache locking on Windows.

## Citation and permissions

Use [CITATION.cff](CITATION.cff) and identify the version and exact commit used. All rights reserved. See [RIGHTS.md](RIGHTS.md) for terms and third-party attribution.
