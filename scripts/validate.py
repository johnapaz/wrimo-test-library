#!/usr/bin/env python3
"""Checks every manuscript listed in manifest.json without rebuilding anything:

- each file exists and matches the bytes and SHA-256 recorded in the manifest;
- each TXT is valid UTF-8 with no byte-order mark and LF line endings, and its word count matches the manifest;
- each public-domain TXT is NFC (the synthetic files deliberately keep one decomposed accent);
- each DOCX opens as a zip, has the expected parts, and reads back paragraph for paragraph as the TXT;
- each DOCX's chapter headings match the manifest.

    python3 scripts/validate.py              # check what is committed
    python3 scripts/validate.py --rebuild    # also rebuild everything in memory and compare (slower)

Exit status 0 means every check passed. Standard library only.
"""
from __future__ import annotations

import argparse
import io
import json
import subprocess
import sys
import unicodedata
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wtl  # noqa: E402

PARTS = {"[Content_Types].xml", "_rels/.rels", "word/document.xml", "word/styles.xml", "docProps/core.xml"}


def check_txt(name: str, data: bytes, expected_words: int, require_nfc: bool, problems: list[str]) -> list[str] | None:
    if data.startswith(b"\xef\xbb\xbf"):
        problems.append(f"{name}: has a byte-order mark")
    if b"\r" in data:
        problems.append(f"{name}: has CR line endings")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as e:
        problems.append(f"{name}: not valid UTF-8 ({e})")
        return None
    if require_nfc and not unicodedata.is_normalized("NFC", text):
        problems.append(f"{name}: not NFC")
    if not text.endswith("\n") or text.endswith("\n\n"):
        problems.append(f"{name}: should end with exactly one newline")
    paras = text[:-1].split("\n\n")
    words = sum(wtl.words(p) for p in paras)
    if words != expected_words:
        problems.append(f"{name}: {words} words, manifest says {expected_words}")
    return paras


def check_docx(name: str, data: bytes, paras: list[str] | None, headings: list[str], heading_style: str,
               italics: bool, problems: list[str]) -> None:
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        missing = PARTS - set(z.namelist())
        if missing:
            problems.append(f"{name}: missing parts {sorted(missing)}")
            return
        if z.testzip() is not None:
            problems.append(f"{name}: corrupt zip member")
    except zipfile.BadZipFile as e:
        problems.append(f"{name}: not a zip ({e})")
        return
    blocks = wtl.docx_blocks(data)
    if paras is not None:
        expected = [wtl.ITALIC.sub(r"\1", p) if italics else p for p in paras]
        got = [b["text"] for b in blocks]
        if got != expected:
            first = next((i for i, (a, b) in enumerate(zip(got, expected)) if a != b), min(len(got), len(expected)))
            problems.append(f"{name}: paragraph {first + 1} differs from the TXT ({len(got)} vs {len(expected)} paragraphs)")
    found = [b["text"] for b in blocks if b["style"] == heading_style]
    if found != headings:
        problems.append(f"{name}: {len(found)} {heading_style} headings, manifest lists {len(headings)}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rebuild", action="store_true", help="also run both build scripts with --check")
    args = ap.parse_args()
    manifest = json.loads((wtl.ROOT / "manifest.json").read_text(encoding="utf-8"))
    problems: list[str] = []
    checked = 0

    def load(rec: dict) -> bytes | None:
        nonlocal checked
        path = wtl.ROOT / rec["path"]
        if not path.exists():
            problems.append(f"{rec['path']}: missing")
            return None
        data = path.read_bytes()
        if len(data) != rec["bytes"] or wtl.sha256(data) != rec["sha256"]:
            problems.append(f"{rec['path']}: size or SHA-256 differs from manifest.json")
        checked += 1
        return data

    for work in manifest.get("works", []):
        files = work["files"]
        source = next(v for k, v in files.items() if k.startswith("source/"))
        load(source)
        txt = load(files[f"{work['id']}.txt"])
        paras = check_txt(f"{work['id']}.txt", txt, work["counts"]["words"], True, problems) if txt is not None else None
        docx = load(files[f"{work['id']}.docx"])
        if docx is not None:
            check_docx(f"{work['id']}.docx", docx, paras, [c["title"] for c in work["chapters"]], "Heading1", True, problems)
    for item in manifest.get("synthetic", []):
        files = item["files"]
        txt = load(files[f"{item['id']}.txt"])
        paras = check_txt(f"{item['id']}.txt", txt, item["counts"]["words"], False, problems) if txt is not None else None
        docx = load(files[f"{item['id']}.docx"])
        if docx is not None and paras is not None:
            style = "Heading2" if item["counts"]["parts"] else "Heading1"
            headings = [p for p in paras if p.startswith("Chapter ")]
            if len(headings) != item["counts"]["chapters"]:
                problems.append(f"{item['id']}.txt: {len(headings)} chapter lines, manifest says {item['counts']['chapters']}")
            check_docx(f"{item['id']}.docx", docx, paras, headings, style, False, problems)

    if args.rebuild:
        for script in ("build_works.py", "generate_synthetic.py"):
            r = subprocess.run([sys.executable, "-I", str(wtl.ROOT / "scripts" / script), "--check"], capture_output=True, text=True)
            if r.returncode:
                problems.append(f"{script} --check: {r.stderr.strip() or r.stdout.strip()}")

    for p in problems:
        print(f"FAIL {p}", file=sys.stderr)
    print(f"{checked} files checked, {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
