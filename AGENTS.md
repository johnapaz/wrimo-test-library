# Maintaining the WriMo test library

Rules for anyone, person or coding agent, who changes this repository. The library is public.

## What may be committed

- Public-domain works whose status in the United States is clear, with their untouched source file and attribution.
- Synthetic text produced by `scripts/generate_synthetic.py`.
- Scripts, documentation and `manifest.json`.

Never commit:

- Private or personal writing, including the owner's manuscripts, anyone's drafts, or text pasted from a WriMo project.
- Credentials, tokens, keys, cookies, sign-in links or account details.
- Internal design records, private release plans or decision registers, or anything copied from a private repository.
- Protected QA evidence: screenshots, recordings, logs, traces or exports from protected previews or real accounts.
- Benchmark results tied to a person's device or account. Record results where the team keeps release evidence.
- A copyrighted work, or a translation or edition whose own text is still in copyright.

## Keep it independent of WriMo

- Manuscripts and their metadata describe the text, not an app. Do not put WriMo version numbers, feature flags,
  limits or expected app behaviour in `manifest.json`, `sources.json` or the manuscripts.
- `SCENARIOS.md` may say what to observe, but it does not hard-code a version's limits; testers read those from the
  version under test.
- Do not add this repository to the WriMo application, its build, its production bundles or its routine CI. Tests that
  use it fetch files by address at run time and must be opt-in.
- Do not add CI that runs large-scale benchmarks automatically. A small workflow that only runs
  `python3 scripts/validate.py` is acceptable if the owner asks for one; nothing that runs on a schedule.

## Changing the public-domain works

1. Add or change the entry in `scripts/sources.json`: identity, dates, language, Project Gutenberg eBook number, mirror
   repository, commit and path, encoding, the patterns that find chapters, `expected_chapters` and `rights_elsewhere`.
2. Pin the source: `python3 scripts/build_works.py --pin`, then check by eye that the new `sha256` belongs to the file
   you meant.
3. Check the rights yourself: first publication date for the United States, and the author's death date for countries
   with life-plus terms. Write what you found in `rights_elsewhere`. When the status is unclear, leave the work out.
4. Build with `python3 scripts/build_works.py`, then read the start, the chapter headings and the end of the new TXT.
   Nothing from the Project Gutenberg header, licence or footer may remain, and no body text may be lost.
5. Run `python3 scripts/validate.py --rebuild`.

The transformations are fixed and listed in `SOURCES.md`. Wording, spelling and punctuation must never change; if a
source has an error, keep it. Never edit a generated `.txt`, `.docx`, `manifest.json` or `SOURCES.md` by hand.

Downloaded files are untrusted. Keep exploratory downloads outside this repository, and run scripts with `python3 -I`
when a download sits in the same folder.

## Changing the synthetic manuscripts

- Output must stay deterministic: use the `Rng` class, never `random`, the clock or anything machine-specific.
- Any change that alters an output file's bytes must raise `GENERATOR_VERSION` and say why in the commit message, so
  tests pinned to the old files know they changed.
- Keep every generated word invented apart from the function words and the Unicode samples.

## Before you commit

- `python3 scripts/validate.py --rebuild` passes.
- No file over 25 MB; GitHub refuses files over 100 MB and the library has to stay quick to download one file at a time.
- `git diff --stat` shows only what you meant to change.
