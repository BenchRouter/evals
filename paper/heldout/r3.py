"""R3: R2 plus the baselines a reviewer asked for (Gemini 4 Neon review, 2026-11-19), added after R2's results were seen.

New role, on all held-out cases, three reps each:
  fixed:gemini-3.8-flash-minimal   the incumbent at reasoning effort "minimal", its lowest setting
                                   (OpenRouter refuses to disable reasoning on this model: "Reasoning is mandatory")
R2's roles (the three cheap models, the pick and the incumbent) are reused from R2's own calls, copied into r3/ on the
first run, so every comparison is paired on the same calls. Output in r3/.

    OPENROUTER_ENV_FILE=~/Developer/.env python3 r3.py plan | call | score | summary
"""
import shutil

import r1
import r2

MINIMAL = "#minimal"  # model key suffix: the incumbent called with reasoning effort "minimal"

r1.OUT = r1.HERE / "r3"
r1.CALLS, r1.JUDGEMENTS, r1.SCORES = r1.OUT / "calls.jsonl", r1.OUT / "judgements.jsonl", r1.OUT / "scores.jsonl"
r1.TITLE = "# R3: R2 plus the incumbent at minimal reasoning, on the random held-out set"
r1.FIXED = {**r1.FIXED,
            "gemini-3.8-flash-minimal": r1.INCUMBENT + MINIMAL}

_call = r1.call  # r2's wrapper, which adds a pick's request fields


def call(model: str, body: dict, bearer: str) -> dict:
    if model.endswith(MINIMAL):
        model, body = model.removesuffix(MINIMAL), {**body, "reasoning": {"effort": "minimal"}}
    return _call(model, body, bearer)


r1.call = call


def seed_from_r2() -> None:
    """Copy R2's calls and judgements once, so R2's roles are not called again and stay paired with the new roles."""
    r1.OUT.mkdir(exist_ok=True)
    for name in ("calls.jsonl", "judgements.jsonl"):
        src, dst = r1.HERE / "r2" / name, r1.OUT / name
        if not dst.exists():
            shutil.copyfile(src, dst)


if __name__ == "__main__":
    seed_from_r2()
    r1.main()
