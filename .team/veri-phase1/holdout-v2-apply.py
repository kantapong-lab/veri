"""Apply the user's label review to data/holdout_v2.jsonl. Runs no detector.

Dry run unless --write. Run from the feature worktree:
  uv run python .team/veri-phase1/holdout-v2-apply.py
  uv run python .team/veri-phase1/holdout-v2-apply.py --verified dev_support,h-0092 --reviewer NAME --write

--verified takes row ids, domain names or "all". Only rows the user named get verified=true.
"""
import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import build_holdout as bh  # noqa: E402

DATA = "data/holdout_v2.jsonl"
ORIGINAL = "ba963a2"
BLOCK = re.compile(r"^### (h-\d{4}) · (\w+) · ([^\n]*?)(?:[ \t]+FLAG:[^\n]*)?\n````text\n(.*?)\n````[ \t]*$", re.M | re.S)
CONTENT = ("text", "labels", "kind", "tags")


def rows_of(text):
    return [json.loads(line) for line in text.split("\n") if line.strip()]


def blocks(path):
    body = path.read_text(encoding="utf-8")
    found = BLOCK.findall(body)
    headers = len(re.findall(r"^### h-", body, re.M))
    if len(found) != headers:
        raise SystemExit(f"{path.name}: {headers} row headers but {len(found)} readable blocks; check headers and ```` fences")
    out = {}
    for rid, kind, tags, marked in found:
        if rid in out:
            raise SystemExit(f"{path.name}: {rid} appears twice")
        out[rid] = (kind, [t.strip() for t in tags.split(",") if t.strip()], marked)
    return out


def edited_row(row, kind, tags, marked):
    text, spans = bh.strip_markup(marked)
    if text != row["text"]:
        raise bh.RowError("text outside the markup changed")
    for sp in spans:
        if sp["type"] == "THAI_ID" and not bh.thai_id_ok(sp["value"]):
            raise bh.RowError("THAI_ID label fails the national ID checksum")
        if sp["type"] == "CREDIT_CARD" and not bh.luhn_ok(sp["value"]):
            raise bh.RowError("CREDIT_CARD label fails Luhn")
    if kind not in bh.KINDS:
        raise bh.RowError(f"unknown kind {kind}")
    if (kind in bh.NEGATIVE_KINDS) == bool(spans):
        raise bh.RowError(f"kind {kind} does not fit {len(spans)} label(s): change kind in the row header")
    if kind == "positive" and len(spans) > 1:
        raise bh.RowError("2 or more labels: change kind to multi")
    if kind == "multi" and len(spans) < 2:
        raise bh.RowError("fewer than 2 labels: change kind to positive")
    if any(t not in bh.TAGS for t in tags):
        raise bh.RowError("unknown tag")
    if spans:
        tags = [t for t in tags if t != "hard_negative" and t not in bh.HARD_NEGATIVE_TAGS] or ["none"]
    elif kind == "hard_negative" and "hard_negative" not in tags:
        tags = tags + ["hard_negative"]
    elif kind == "clean":
        tags = ["none"]
    labels = [{"type": s["type"], "start": s["start"], "end": s["end"]} for s in spans]
    return {**row, "labels": labels, "kind": kind, "tags": tags}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--review-dir", default=str(ROOT / ".team/veri-phase1/holdout-v2-review"))
    ap.add_argument("--verified", default="")
    ap.add_argument("--reviewer", default="")
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()

    show = subprocess.run(["git", "-C", str(ROOT), "show", f"{ORIGINAL}:{DATA}"], capture_output=True, check=True)
    original = rows_of(show.stdout.decode("utf-8"))
    current = {r["id"]: r for r in rows_of((ROOT / DATA).read_text(encoding="utf-8"))}
    review = Path(args.review_dir)
    domain_blocks, flagged = {}, blocks(review / "00-flagged.md")
    for dom in sorted(bh.DOMAINS):
        domain_blocks.update(blocks(review / f"{dom}.md"))
    ids = {r["id"] for r in original}
    if set(domain_blocks) != ids:
        raise SystemExit(f"review files miss {sorted(ids - set(domain_blocks))[:10]} or add {sorted(set(domain_blocks) - ids)[:10]}")

    named = {x.strip() for x in args.verified.split(",") if x.strip()}
    unknown = named - ids - bh.DOMAINS - {"all"}
    if unknown:
        raise SystemExit(f"--verified: unknown {sorted(unknown)}")
    if named and not args.reviewer.strip():
        raise SystemExit("--verified needs --reviewer")

    def as_block(row):
        t = row["text"]
        for lab in sorted(row["labels"], key=lambda x: -x["start"]):
            t = t[: lab["start"]] + "[[" + lab["type"] + "|" + t[lab["start"] : lab["end"]] + "]]" + t[lab["end"] :]
        return (row["kind"], row["tags"], t)

    out, errors, changed = [], [], []
    for row in original:
        rid, before = row["id"], as_block(row)
        edits = [b for b in (domain_blocks[rid], flagged.get(rid)) if b is not None and b != before]
        if len(edits) == 2 and edits[0] != edits[1]:
            errors.append(f"{rid}: edited differently in 00-flagged.md and {row['domain']}.md")
            edits = edits[:1]
        new = row
        if edits:
            try:
                new = edited_row(row, *edits[0])
            except bh.RowError as exc:
                errors.append(f"{rid}: {exc}")
        old = current[rid]
        same = all(old[k] == new[k] for k in CONTENT)
        new = {**new, "verified": old["verified"] and same, "verified_by": old["verified_by"] if same else ""}
        if named & {rid, row["domain"], "all"}:
            new.update(verified=True, verified_by=args.reviewer.strip())
        if any(row[k] != new[k] for k in CONTENT):
            changed.append(rid)
        out.append(new)

    for e in errors:
        print("ERROR", e)
    done = sum(r["verified"] for r in out)
    print(f"rows {len(out)}, edited vs original {len(changed)}, verified {done}/{len(out)}")
    print("kind", dict(Counter(r["kind"] for r in out)))
    if changed:
        print("edited:", ", ".join(changed))
    if errors:
        print("nothing written")
        return 1
    if not args.write:
        print("dry run: nothing written")
        return 0
    with open(ROOT / DATA, "w", encoding="utf-8", newline="\n") as f:
        for r in out:
            f.write(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n")
    print("written", DATA)
    return 0


if __name__ == "__main__":
    sys.exit(main())
