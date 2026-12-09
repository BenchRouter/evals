"""Key loading for router-bench. Values are never printed or logged; only presence is reported."""
from __future__ import annotations

import os
from pathlib import Path

ENV_FILE = Path(os.environ.get("ROUTER_BENCH_ENV_FILE", "/home/box/.config/benchrouter/router-bench.env"))
BENCHROUTER_ENV_FILE = Path(os.environ.get("BENCHROUTER_ENV_FILE", "/home/box/.config/benchrouter/benchrouter-task-complexity-benchmark.env"))
KNOWN = ("OPENROUTER_API_KEY", "NOTDIAMOND_API_KEY", "MARTIAN_API_KEY", "OPENAI_API_KEY", "BENCHROUTER_API_KEY",
         "CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_KEY")


def _read(path: Path) -> dict[str, str]:
    vals: dict[str, str] = {}
    if not path.is_file():
        return vals
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip().removeprefix("export ").strip()
        vals[k] = v.strip().strip('"').strip("'")
    return vals


class Keys:
    def __init__(self, files: tuple[Path, ...] = (ENV_FILE, BENCHROUTER_ENV_FILE), use_process_env: bool = True) -> None:
        self._v: dict[str, str] = {}
        for f in files:
            for k, v in _read(f).items():
                if k in KNOWN and v and k not in self._v:
                    self._v[k] = v
        if use_process_env:
            for k in KNOWN:
                if os.environ.get(k):
                    self._v[k] = os.environ[k]

    @classmethod
    def dry_run(cls) -> "Keys":
        """Placeholder values so adapters can build requests; DryRunTransport never sends them anywhere."""
        k = cls(files=(), use_process_env=False)
        k._v = {name: "dry-run-placeholder" for name in KNOWN}
        return k

    def has(self, name: str) -> bool:
        return bool(self._v.get(name))

    def get(self, name: str) -> str:
        return self._v[name]

    def presence(self) -> dict[str, bool]:
        return {k: self.has(k) for k in KNOWN}

    def __repr__(self) -> str:  # never leak values
        return f"Keys({self.presence()})"
