"""Fetch only listed public ranges and check both downloaded and existing files."""

import io
import subprocess
import zipfile
import hashlib
from recover import CONFIG, old, read, sha


def download(url, *args):
    if not url.startswith(
        (
            "https://cachelib-workload-sharing.s3.amazonaws.com/pub/cdn/",
            "https://nginx.org/download/nginx-1.31.11.zip",
        )
    ):
        raise ValueError("Unknown source")
    return subprocess.check_output(
        [
            "curl.exe",
            "--fail",
            "--silent",
            "--show-error",
            "--retry",
            "1",
            "--max-filesize",
            "8388608",
            "--max-time",
            "180",
            *args,
            url,
        ]
    )


def obtain(path, digest, get):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        content = get()
        if hashlib.sha256(content).hexdigest() != digest:
            raise ValueError(
                f"Unexpected response for {path.name}. Check the source version and range support."
            )
        with path.open("xb") as stream:
            stream.write(content)
    if sha(path) != digest:
        raise ValueError(f"File differs from the manifest: {path.name}")
    print("Verified", path.name)


def fragments():
    for key, r in read(CONFIG / "fragments.json").items():
        assert r["stop"] - r["start"] + 1 == 8388608 and r["stop"] < r["size"]
        obtain(
            old / "inputs" / (key + ".part"),
            r["sha256"],
            lambda: download(r["url"], "--range", f"{r['start']}-{r['stop']}"),
        )


def nginx():
    r = read(CONFIG / "nginx.json")

    def get():
        raw = download(r["url"])
        if hashlib.sha256(raw).hexdigest() != r["sha256"]:
            raise ValueError("Distribution checksum mismatch")
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            prefix = "nginx-1.31.11/"
            for name in z.namelist():
                if name.startswith(prefix + "docs/") and name.endswith("LICENSE"):
                    (old / "proxy" / ("NGINX-" + name.split("/")[-1] + ".txt")).write_bytes(
                        z.read(name)
                    )
            return z.read(prefix + "nginx.exe")

    obtain(old / "proxy" / "nginx.exe", r["binary"], get)
