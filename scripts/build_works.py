#!/usr/bin/env python3
"""Builds the public-domain manuscripts: fetches each pinned source (or uses the copy already in works/<id>/source/),
checks its SHA-256, and writes the normalized UTF-8 text and DOCX next to it. Updates manifest.json.

    python3 scripts/build_works.py            # build from the committed sources; fetch any that are missing
    python3 scripts/build_works.py --check    # rebuild in memory and fail if any committed output differs

Standard library only. Run with `python3 -I` if you keep downloaded files elsewhere.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wtl  # noqa: E402

SOURCES = wtl.ROOT / "scripts" / "sources.json"
RAW = "https://raw.githubusercontent.com/{repo}/{commit}/{path}"
TRANSFORMATIONS = [
    "Decoded from the source encoding to Unicode and normalized to NFC; saved as UTF-8 without a byte-order mark, with LF line endings.",
    "Removed the Project Gutenberg header, licence, trademark and footer, and the producer credit line. The untouched source, with its licence, is kept in source/.",
    "Removed the transcriber's table of contents and any other ranges listed under drop_ranges in scripts/sources.json.",
    "Joined hard-wrapped lines into paragraphs with single spaces and removed leading and trailing spaces from each line. A paragraph whose every line is indented (verse, dedications, centred title lines) keeps its line breaks.",
    "Marked the work's title, subtitle and byline as Title and Subtitle, chapter headings as Heading 1 and chapter subtitles as Heading 2 in the DOCX. Heading wording is unchanged.",
    "In the DOCX only, set _underscored_ spans (Project Gutenberg's italic convention) in italics without the underscores. The TXT keeps the underscores as written.",
]


def fetch(work: dict) -> bytes:
    m = work["mirror"]
    target = wtl.ROOT / "works" / work["id"] / "source" / Path(m["path"]).name
    if target.exists():
        data = target.read_bytes()
    else:
        url = RAW.format(**m)
        print(f"fetching {url}", file=sys.stderr)
        with urllib.request.urlopen(url, timeout=60) as r:
            data = r.read()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    if work["sha256"] and wtl.sha256(data) != work["sha256"]:
        raise SystemExit(f"{work['id']}: source checksum {wtl.sha256(data)} does not match the pinned {work['sha256']}")
    return data


def find(lines: list[str], pattern: str, start: int = 0, occurrence: int = 1) -> int:
    rx = re.compile(pattern)
    seen = 0
    for i in range(start, len(lines)):
        if rx.search(lines[i]):
            seen += 1
            if seen == occurrence:
                return i
    raise SystemExit(f"pattern not found: {pattern!r}")


def body_lines(work: dict, text: str) -> list[str]:
    lines = [line.rstrip() for line in text.split("\n")]
    start = find(lines, r"^\*\*\* ?START OF")
    while not lines[start].endswith("***"):
        start += 1
    end = find(lines, r"^\*\*\* ?END OF", start)
    for i in range(start, end):
        if re.match(r"^End of (the )?Project Gutenberg", lines[i], re.I):
            end = i
            break
    body = lines[start + 1:end]
    if "keep_from" in work:
        body = body[find(body, work["keep_from"], 0, work.get("keep_from_occurrence", 1)):]
    if "keep_until" in work:
        body = body[:find(body, work["keep_until"])]
    for a, b in work["drop_ranges"]:
        i = find(body, a)
        j = find(body, b, i + 1)
        del body[i:j]
    return body


def paragraphs(lines: list[str]) -> list[list[str]]:
    out: list[list[str]] = []
    current: list[str] = []
    for line in lines + [""]:
        if line.strip():
            current.append(line)
        elif current:
            out.append(current)
            current = []
    return out


def join(lines: list[str]) -> str:
    if len(lines) > 1 and all(line[:1].isspace() for line in lines):
        return "\n".join(line.strip() for line in lines)
    return " ".join(line.strip() for line in lines)


def is_heading(work: dict, line: str) -> bool:
    if "chapter_titles" in work:
        return line.strip() in work["chapter_titles"]
    return re.match(work["chapter_pattern"], line) is not None


def structure(work: dict, text: str) -> list[dict]:
    paras = paragraphs(body_lines(work, text))
    first = next(i for i, p in enumerate(paras) if is_heading(work, p[0]))
    front = paras[:first]
    if work.get("front_split_first") and front:
        front = [[line] for line in front[0]] + front[1:]
    blocks = []
    for i, p in enumerate(front):
        style = "Title" if i == 0 else "Subtitle" if i < work["title_paragraphs"] else "Normal"
        blocks.append({"style": style, "text": join(p)})
    for k, extra in enumerate(work.get("front_prepend", [])):
        blocks.insert(1 + k, {"style": "Subtitle", "text": extra})
    sub = re.compile(work["subtitle_after"]) if "subtitle_after" in work else None
    rest = paras[first:]
    i = 0
    while i < len(rest):
        p = rest[i]
        if is_heading(work, p[0]) and (len(p) == 1 or sub):
            blocks.append({"style": "Heading1", "text": p[0].strip()})
            tail = p[1:]
            if sub and sub.match(p[0]):
                if tail:
                    blocks.append({"style": "Heading2", "text": " ".join(line.strip() for line in tail)})
                    tail = []
                elif i + 1 < len(rest) and len(rest[i + 1]) == 1 and not is_heading(work, rest[i + 1][0]):
                    blocks.append({"style": "Heading2", "text": rest[i + 1][0].strip()})
                    i += 1
            if tail:
                blocks.append({"style": "Normal", "text": join(tail)})
        else:
            blocks.append({"style": "Normal", "text": join(p)})
        i += 1
    if "trim_trailing" in work:
        while blocks and re.match(work["trim_trailing"], blocks[-1]["text"]):
            blocks.pop()
    return [{"style": b["style"], "text": wtl.nfc(b["text"])} for b in blocks]


def header_field(text: str, name: str) -> str | None:
    m = re.search(rf"^{name}:\s*(.+)$", text, re.M)
    return re.sub(r"\s*\[e?book #\d+\]$", "", m.group(1).strip(), flags=re.I) if m else None


def rights(work: dict) -> dict:
    return {
        "united_states": f"Public domain in the United States: first published in {work['first_published']}, more than 95 years ago.",
        "elsewhere": work["rights_elsewhere"],
        "normalized_files": "No copyright is claimed in the normalized TXT and DOCX. They carry no Project Gutenberg name or licence.",
        "source_file": "The untouched source in source/ keeps the Project Gutenberg header and licence, which must stay with it if it is redistributed.",
    }


def build(work: dict) -> tuple[dict, dict[str, bytes]]:
    raw = fetch(work)
    text = wtl.nfc(raw.decode(work["encoding"]).replace("\r\n", "\n").replace("\r", "\n"))
    blocks = structure(work, text)
    chaps = wtl.chapters(blocks)
    if len(chaps) != work["expected_chapters"]:
        raise SystemExit(f"{work['id']}: found {len(chaps)} chapters, expected {work['expected_chapters']}: {[c['title'] for c in chaps]}")
    txt = wtl.to_txt(blocks).encode("utf-8")
    docx = wtl.to_docx(blocks, work["title"], work["author"], work["lang_tag"])
    source_name = Path(work["mirror"]["path"]).name
    files = {f"source/{source_name}": raw, f"{work['id']}.txt": txt, f"{work['id']}.docx": docx}
    entry = {
        "id": work["id"],
        "title": work["title"],
        "author": work["author"],
        "language": work["language"],
        "kind": work["kind"],
        "first_published": work["first_published"],
        "edition": {
            "source": "Project Gutenberg",
            "ebook": work["gutenberg_ebook"],
            "gutenberg_url": f"https://www.gutenberg.org/ebooks/{work['gutenberg_ebook']}",
            "release": header_field(text, "Release Date") or header_field(text, "Posting Date"),
            "source_encoding": header_field(text, "Character set encoding"),
            "fetched_from": RAW.format(**work["mirror"]),
            "mirror": "GITenberg (a GitHub mirror of Project Gutenberg kept by the Free Ebook Foundation), pinned to a commit",
        },
        "rights": rights(work),
        "counts": {
            "words": sum(wtl.words(b["text"]) for b in blocks),
            "chapter_words": sum(c["words"] for c in chaps),
            "chapters": len(chaps),
            "paragraphs": len(blocks),
            "characters": len(wtl.to_txt(blocks)),
        },
        "chapters": chaps,
        "files": {name: {"path": f"works/{work['id']}/{name}", "bytes": len(data), "sha256": wtl.sha256(data)} for name, data in files.items()},
        "transformations": TRANSFORMATIONS + work.get("notes", []),
    }
    return entry, files


def sources_md(entries: list[dict], config: dict) -> str:
    by_id = {w["id"]: w for w in config["works"]}
    out = [
        "# Sources and rights",
        "",
        "Generated by `scripts/build_works.py` from `scripts/sources.json` and `manifest.json`. Edit those, not this file.",
        "",
        "Every work here is in the public domain in the United States. Each was taken from Project Gutenberg's plain-text",
        "edition through GITenberg, a GitHub mirror of Project Gutenberg kept by the Free Ebook Foundation, at a pinned commit,",
        "because that copy can be fetched and checked byte for byte. A mirrored file can be an older revision than the one",
        "gutenberg.org serves today; the SHA-256 below identifies exactly which text was used.",
        "",
        "The untouched source file is kept in each work's `source/` folder with its Project Gutenberg header and licence.",
        "The normalized `.txt` and `.docx` carry no Project Gutenberg name or licence, and no copyright is claimed in them.",
        "Rights outside the United States depend on local law; the notes below are a starting point, not legal advice.",
        "",
    ]
    for e in entries:
        w = by_id[e["id"]]
        died = f", died {w['author_died']}" if w.get("author_died") else ""
        src = next(v for k, v in e["files"].items() if k.startswith("source/"))
        out += [
            f"## {e['title']}",
            "",
            f"- **Author:** {e['author']}{died}",
            f"- **First published:** {e['first_published']}",
            f"- **Language:** {e['language']} ({e['kind']})",
            f"- **Edition:** Project Gutenberg eBook #{e['edition']['ebook']}, released {e['edition']['release']}, {e['edition']['source_encoding']}",
            f"- **Fetched from:** {e['edition']['fetched_from']}",
            f"- **Source SHA-256:** `{src['sha256']}`",
            f"- **Chapters:** {e['counts']['chapters']}, **words:** {e['counts']['words']:,}",
            f"- **United States:** {e['rights']['united_states']}",
            f"- **Elsewhere:** {e['rights']['elsewhere']}",
            "",
        ]
    out += ["## Changes made to every work", ""] + [f"- {t}" for t in TRANSFORMATIONS] + [""]
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="fail if any committed output differs from a fresh build")
    ap.add_argument("--pin", action="store_true", help="record the SHA-256 of each source in scripts/sources.json")
    args = ap.parse_args()
    config = json.loads(SOURCES.read_text(encoding="utf-8"))
    entries, problems = [], []
    for work in config["works"]:
        entry, files = build(work)
        if args.pin:
            work["sha256"] = entry["files"][next(k for k in files if k.startswith("source/"))]["sha256"]
        for name, data in files.items():
            path = wtl.ROOT / "works" / work["id"] / name
            if args.check:
                if not path.exists() or path.read_bytes() != data:
                    problems.append(str(path.relative_to(wtl.ROOT)))
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
        entries.append(entry)
        c = entry["counts"]
        print(f"{work['id']}: {c['words']} words, {c['chapters']} chapters, {c['paragraphs']} paragraphs")
    if args.pin:
        wtl.write_json(SOURCES, config)
    sources_path = wtl.ROOT / "SOURCES.md"
    rendered = sources_md(entries, config)
    if args.check:
        if not sources_path.exists() or sources_path.read_text(encoding="utf-8") != rendered:
            problems.append("SOURCES.md")
    else:
        sources_path.write_text(rendered, encoding="utf-8")
    manifest_path = wtl.ROOT / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    if args.check:
        if manifest.get("works") != entries:
            problems.append("manifest.json (works)")
    else:
        manifest["works"] = entries
        wtl.write_json(manifest_path, manifest)
    if problems:
        print("out of date: " + ", ".join(problems), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
