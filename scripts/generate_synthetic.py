#!/usr/bin/env python3
"""Generates the synthetic manuscripts in synthetic/: invented prose at exact word counts, built to stress import,
navigation, Search, autosave, backup and Publication. Deterministic: the same seed gives the same bytes on any
machine and any Python 3.9+, because the random numbers come from a fixed SplitMix64 generator, not `random`.

    python3 scripts/generate_synthetic.py                 # write every profile and update manifest.json
    python3 scripts/generate_synthetic.py --only 25k      # one profile
    python3 scripts/generate_synthetic.py --check         # fail if any committed output differs
    python3 scripts/generate_synthetic.py --out DIR       # write somewhere else (nothing in manifest.json changes)

Every word is invented except a small set of function words and the Unicode samples listed in UNICODE_SAMPLES.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wtl  # noqa: E402

GENERATOR_VERSION = 1
MASK = (1 << 64) - 1

# name, target words, seed, chapter layout, long paragraph sizes (in words)
PROFILES = [
    {"id": "synthetic-25k", "words": 25_000, "seed": 25, "chapters": 12, "parts": 0, "long_paragraphs": [2_000]},
    {"id": "synthetic-50k", "words": 50_000, "seed": 50, "chapters": 30, "parts": 0, "long_paragraphs": [5_000]},
    {"id": "synthetic-100k", "words": 100_000, "seed": 100, "chapters": 3, "parts": 0, "long_paragraphs": [5_000, 12_000]},
    {"id": "synthetic-250k", "words": 250_000, "seed": 250, "chapters": 120, "parts": 5, "long_paragraphs": [5_000, 20_000]},
    {"id": "synthetic-1m", "words": 1_000_000, "seed": 1000, "chapters": 400, "parts": 0, "long_paragraphs": [5_000, 20_000, 50_000]},
]

FUNCTION_WORDS = ["the", "and", "of", "to", "a", "in", "was", "she", "he", "it", "that", "with", "for", "on", "at", "by", "from", "as", "but", "not"]
ONSETS = ["b", "br", "c", "ch", "d", "dr", "f", "fl", "g", "gr", "h", "j", "k", "l", "m", "n", "p", "pr", "qu", "r", "s", "sh", "st", "t", "th", "tr", "v", "w", "z"]
VOWELS = ["a", "e", "i", "o", "u", "ai", "ea", "ou", "io"]
CODAS = ["", "", "", "n", "r", "s", "l", "m", "nd", "st", "th", "ck"]

# Each sample names what it tests. Words inside them count with the same rule as everything else (scripts/wtl.py).
UNICODE_SAMPLES = [
    ("latin-accents", "Ærøskøbing, Dvořák, naïve café, señora Muñoz"),
    ("decomposed-accent", "café au lait"),
    ("greek", "Ελληνικά γράμματα"),
    ("cyrillic", "Кириллица и слова"),
    ("cjk", "日本語の文章 中文句子 한국어 문장"),
    ("right-to-left", "עברית ثم العربية"),
    ("emoji", "a lighthouse 🌊📚✨"),
    ("emoji-zwj", "the family 👩‍👩‍👧 waved"),
    ("soft-hyphen", "extra­ordinary"),
    ("no-break-space", "Chapter Nine"),
    ("zero-width-space", "split​word"),
    ("typography", "“curly quotes” — an em dash … and ‘single’ ones"),
    ("ligature", "the ﬁnal ﬂight"),
    ("supplementary-plane", "𝔉𝔯𝔞𝔨𝔱𝔲𝔯 and 𝒮𝒸𝓇𝒾𝓅𝓉"),
]

TITLE_WORDS = ["Lighthouse", "Harbour", "Winter", "Letters", "Return", "Orchard", "Station", "Tide", "Archive", "Lantern", "Ferry", "Garden",
               "Crossing", "Signal", "Quarry", "Mirror", "Bridge", "Ledger", "Morning", "Kitchen"]


class Rng:
    """SplitMix64: tiny, well-known and identical everywhere."""

    def __init__(self, seed: int):
        self.state = seed & MASK

    def next(self) -> int:
        self.state = (self.state + 0x9E3779B97F4A7C15) & MASK
        z = self.state
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK
        return z ^ (z >> 31)

    def below(self, n: int) -> int:
        return self.next() % n

    def pick(self, items):
        return items[self.below(len(items))]


# Invented words are rebuilt when they contain one of these, so random syllables don't spell common slurs or swearing.
AVOID = ("nig", "fag", "fuc", "fuk", "cun", "cum", "shit", "tit", "dick", "cock", "kik", "spic", "chink", "rape", "slut", "whor", "bitch", "kun")


def invented(rng: Rng) -> str:
    while True:
        word = "".join(rng.pick(ONSETS) + rng.pick(VOWELS) for _ in range(1 + rng.below(3))) + rng.pick(CODAS)
        if not any(bad in word for bad in AVOID):
            return word


def sentence(rng: Rng, budget: int) -> tuple[str, int]:
    """A sentence of at most `budget` words (at least one); returns the text and its exact word count."""
    n = max(1, min(budget, 6 + rng.below(18)))
    out = [rng.pick(FUNCTION_WORDS) if rng.below(3) == 0 else invented(rng) for _ in range(n)]
    out[0] = out[0].capitalize()
    if n > 6 and rng.below(4) == 0:
        out.insert(n // 2, ",")
    text = " ".join(out).replace(" ,", ",") + rng.pick([".", ".", ".", "?", "!", "…"])
    return text, n


def paragraph(rng: Rng, words: int) -> str:
    parts, left = [], words
    while left > 0:
        text, n = sentence(rng, left)
        parts.append(text)
        left -= n
    return " ".join(parts)


def number_words(n: int) -> str:
    ones = ["Zero", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine"]
    return ones[n] if n < 10 else str(n)


def plan_titles(rng: Rng, count: int) -> list[str]:
    titles = []
    for i in range(count):
        if i and i % 7 == 6:
            titles.append("Interlude")  # the same title on many chapters
        else:
            titles.append(f"The {rng.pick(TITLE_WORDS)} {rng.pick(TITLE_WORDS)}")
    if count >= 3:
        titles[1] = "Ærø — the 🌊 crossing (第二章)"  # Unicode in a heading
    if count >= 10:
        titles[9] = "A title long enough to run past any sensible limit: " + " ".join(invented(rng) for _ in range(60))
    return titles


def build(profile: dict) -> list[dict]:
    rng = Rng(profile["seed"])
    count = profile["chapters"]
    titles = plan_titles(rng, count)
    level = "Heading2" if profile["parts"] else "Heading1"
    per_part = count // profile["parts"] if profile["parts"] else 0
    # Uneven chapter lengths: weights from 1 to 8, so some chapters are short and some long.
    weights = [1 + rng.below(8) for _ in range(count)]
    longs = {(2 * k + 1) * count // (2 * len(profile["long_paragraphs"])): size
             for k, size in enumerate(profile["long_paragraphs"])}
    target = profile["words"]
    out: list[dict] = [
        {"style": "Title", "text": f"Synthetic Manuscript {profile['words']:,} Words"},
        {"style": "Subtitle", "text": "Invented text for testing. No real writing."},
    ]
    heading_words = sum(wtl.words(f"Chapter {i + 1}: {t}") for i, t in enumerate(titles))
    body = target - heading_words - 20 * count // 10 - sum(profile["long_paragraphs"])
    shares = [w * body // sum(weights) for w in weights]
    total = sum(wtl.words(b["text"]) for b in out)
    sample = 0

    def add(style: str, text: str) -> None:
        nonlocal total
        out.append({"style": style, "text": text})
        total += wtl.words(text)

    for i in range(count):
        if per_part and i % per_part == 0:
            add("Heading1", f"Part {number_words(i // per_part + 1)}")
        heading = f"Chapter {i + 1}: {titles[i]}"
        add(level, heading)
        if count >= 12 and i == count // 2:
            # An exact duplicate heading, as when a chapter heading is pasted twice.
            add("Normal", paragraph(rng, 40))
            add(level, heading)
        if i in longs:
            add("Normal", paragraph(rng, longs[i]))
        budget = shares[i]
        while budget > 0:
            text = paragraph(rng, min(budget, 30 + rng.below(220)))
            if rng.below(9) == 0:
                text = f"{text} {UNICODE_SAMPLES[sample % len(UNICODE_SAMPLES)][1]}."
                sample += 1
            budget -= wtl.words(text)
            add("Normal", text)
    present = "\n".join(b["text"] for b in out)
    for _, s in UNICODE_SAMPLES:
        if s not in present:
            add("Normal", s + ".")
    # Land on the exact word count: pad with one more paragraph, or trim words from the end.
    if total < target:
        add("Normal", paragraph(rng, target - total))
    while total > target:
        last = out[-1]
        if last["style"] != "Normal":
            raise SystemExit(f"{profile['id']}: cannot trim into a heading")
        before = wtl.words(last["text"])
        tokens = last["text"].split(" ")
        tokens.pop()
        if not tokens:
            out.pop()
            total -= before
            continue
        last["text"] = " ".join(tokens).rstrip(",") + "."
        total += wtl.words(last["text"]) - before
    assert total == target == sum(wtl.words(b["text"]) for b in out), (profile["id"], total)
    return out


def describe(profile: dict, blocks: list[dict], files: dict[str, bytes]) -> dict:
    body = [b for b in blocks if b["style"] == "Normal"]
    heads = [b["text"] for b in blocks if b["style"].startswith("Heading") and b["text"].startswith("Chapter")]
    dupes = sorted({h for h in heads if heads.count(h) > 1})
    titles = [h.split(": ", 1)[1] for h in heads]
    text = "\n".join(b["text"] for b in blocks)
    return {
        "id": profile["id"],
        "seed": profile["seed"],
        "generator_version": GENERATOR_VERSION,
        "counts": {
            "words": sum(wtl.words(b["text"]) for b in blocks),
            "chapters": len(heads),
            "parts": sum(1 for b in blocks if b["text"].startswith("Part ")),
            "paragraphs": len(blocks),
            "characters": len(wtl.to_txt(blocks)),
            "longest_paragraph_words": max(wtl.words(b["text"]) for b in body),
        },
        "features": {
            "exact_duplicate_headings": dupes,
            "repeated_titles": sorted({t for t in titles if titles.count(t) > 1}),
            "unicode_samples": [label for label, s in UNICODE_SAMPLES if s in text],
            "heading_levels": "Part = Heading 1, Chapter = Heading 2" if profile["parts"] else "Chapter = Heading 1",
            "txt_heading_lines": "Lines that start with “Chapter ” or “Part ”",
        },
        "files": {name: {"path": f"synthetic/{name}", "bytes": len(data), "sha256": wtl.sha256(data)} for name, data in files.items()},
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", help="one profile, such as 25k or synthetic-25k")
    ap.add_argument("--check", action="store_true", help="fail if any committed output differs from a fresh build")
    ap.add_argument("--out", type=Path, help="write here instead of synthetic/ and leave manifest.json alone")
    args = ap.parse_args()
    profiles = [p for p in PROFILES if not args.only or p["id"] in (args.only, f"synthetic-{args.only}")]
    if not profiles:
        raise SystemExit(f"no profile {args.only!r}; choose from {[p['id'] for p in PROFILES]}")
    out_dir = args.out or wtl.ROOT / "synthetic"
    out_dir.mkdir(parents=True, exist_ok=True)
    entries, problems = [], []
    for profile in profiles:
        blocks = build(profile)
        title = blocks[0]["text"]
        files = {f"{profile['id']}.txt": wtl.to_txt(blocks).encode("utf-8"),
                 f"{profile['id']}.docx": wtl.to_docx(blocks, title, "WriMo test library", "en-US", italics=False)}
        for name, data in files.items():
            path = out_dir / name
            if args.check:
                if not path.exists() or path.read_bytes() != data:
                    problems.append(str(path))
            else:
                path.write_bytes(data)
        entry = describe(profile, blocks, files)
        entries.append(entry)
        c = entry["counts"]
        print(f"{profile['id']}: {c['words']} words, {c['chapters']} chapters, {c['paragraphs']} paragraphs, longest paragraph {c['longest_paragraph_words']} words")
    if not args.out and not args.only:
        manifest_path = wtl.ROOT / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
        if args.check:
            if manifest.get("synthetic") != entries:
                problems.append("manifest.json (synthetic)")
        else:
            manifest["synthetic"] = entries
            wtl.write_json(manifest_path, manifest)
    if problems:
        print("out of date: " + ", ".join(problems), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
