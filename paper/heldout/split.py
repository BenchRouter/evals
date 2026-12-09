#!/usr/bin/env python3
"""Random held-out split.

Per template: pool the selection cases (templates/<slug>/cases.jsonl) with the held-out cases
(heldout/<slug>.jsonl), then draw HELDOUT_N cases at random as the new held-out set. The rest
become the selection cases that the search sees.

The draw depends only on SEED, the template slug and the sorted case ids, so a rerun gives the
same split. Cases that the label audit marked as having more than one accepted answer are
removed from the pool before the draw (the product scorer accepts one reference only); they
are kept in paper/heldout/split-excluded.jsonl.

Case ids from the earlier held-out set (<slug>-heldout-0NN) are written as <slug>-1NN, so that
an id does not say which set a case is in. The draw uses the original ids.

    python3 split.py            # write the split and split-manifest.json
    python3 split.py --check    # verify the files on disk match the draw; write nothing
"""
import hashlib, json, random, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
SEED = "your-evals-are-all-you-need/split/2026-11-18"
HELDOUT_N = 8


def read(p):
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()]


def dump(rows):
    return "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)


def original_id(i):
    m = re.fullmatch(r"(.+)-1(\d\d)", i)
    return f"{m[1]}-heldout-0{m[2]}" if m else i


def public_id(i):
    m = re.fullmatch(r"(.+)-heldout-0(\d\d)", i)
    return f"{m[1]}-1{m[2]}" if m else i


def main(check):
    manifest, excluded, ok = {"seed": SEED, "heldout_n": HELDOUT_N, "templates": {}}, [], True
    prior = {r["id"] for r in read(HERE / "split-excluded.jsonl")} if (HERE / "split-excluded.jsonl").exists() else set()
    for d in sorted((REPO / "templates").iterdir()):
        slug = d.name
        sel_p, held_p = d / "cases.jsonl", REPO / "heldout" / f"{slug}.jsonl"
        pool = {original_id(r["id"]): r for r in read(sel_p) + read(held_p)}
        drop = sorted(i for i, r in pool.items() if r.get("accepted_alternatives"))
        excluded += [pool.pop(i) for i in drop]
        ids = sorted(pool)
        rng = random.Random(hashlib.sha256(f"{SEED}/{slug}".encode()).hexdigest())
        held = sorted(rng.sample(ids, HELDOUT_N))
        sel = [i for i in ids if i not in set(held)]
        manifest["templates"][slug] = {"pool": len(ids), "selection": len(sel),
                                       "heldout": [public_id(i) for i in held]}
        if check:
            same = ([original_id(r["id"]) for r in read(held_p)] == held
                    and [original_id(r["id"]) for r in read(sel_p)] == sel)
            ok &= same
            if not same:
                print("MISMATCH", slug)
        else:
            sel_p.write_text(dump([{**pool[i], "id": public_id(i)} for i in sel]))
            held_p.write_text(dump([{**pool[i], "id": public_id(i)} for i in held]))
    if check:
        print("split matches the draw" if ok else "split does NOT match the draw")
        sys.exit(0 if ok else 1)
    if excluded:
        (HERE / "split-excluded.jsonl").write_text(dump(excluded))
    manifest["excluded_ids"] = sorted(prior | {r["id"] for r in excluded})
    (HERE / "split-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    t = manifest["templates"]
    print(f"{len(t)} templates; selection {sum(v['selection'] for v in t.values())}; "
          f"held-out {sum(len(v['heldout']) for v in t.values())}; excluded now {len(excluded)}")


if __name__ == "__main__":
    main("--check" in sys.argv)
