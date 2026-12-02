# WriMo test library

Manuscripts for testing [WriMo](https://wrimo.app) and other writing tools with realistic, long, multilingual text:
six complete public-domain novels and novellas, and five synthetic manuscripts from 25,000 to 1,000,000 words.
Every file is plain UTF-8 text or a DOCX with real heading styles, and every file is listed in `manifest.json` with its
size, SHA-256, word and chapter counts.

This library is separate from WriMo's source code and is not tied to any WriMo version. Nothing here is bundled with
the app or run by routine CI.

## Download one manuscript without cloning

Each file has its own address. Open the file on GitHub and use **Download raw file**, or fetch it directly:

```
curl -LO https://raw.githubusercontent.com/johnapaz/wrimo-test-library/main/works/time-machine/time-machine.docx
```

Replace the path with any path from the tables below. To check the download, compare its SHA-256
(`sha256sum time-machine.docx` on Linux, `shasum -a 256` on macOS, `Get-FileHash` in PowerShell) with the `sha256`
for that path in `manifest.json`.

To pin a test to an exact version of a file, use a commit instead of `main` in the address.

## Public-domain works

| Work | Language | Words | Chapters | Files |
| --- | --- | ---: | ---: | --- |
| The Time Machine, H. G. Wells (1895) | English | 32,544 | 17 | `works/time-machine/time-machine.txt`, `.docx` |
| The Strange Case of Dr. Jekyll and Mr. Hyde, Robert Louis Stevenson (1886) | English | 25,605 | 10 | `works/jekyll-and-hyde/jekyll-and-hyde.txt`, `.docx` |
| The Great Gatsby, F. Scott Fitzgerald (1925) | English | 48,448 | 9 | `works/great-gatsby/great-gatsby.txt`, `.docx` |
| The Awakening, Kate Chopin (1899) | English | 49,720 | 39 | `works/the-awakening/the-awakening.txt`, `.docx` |
| Die Verwandlung, Franz Kafka (1915) | German | 19,156 | 3 | `works/die-verwandlung/die-verwandlung.txt`, `.docx` |
| La vida de Lazarillo de Tormes, anonymous (1554) | Spanish | 20,098 | 8 | `works/lazarillo-de-tormes/lazarillo-de-tormes.txt`, `.docx` |

Each work folder also has `source/`, the untouched Project Gutenberg file the normalized copies were built from.
[SOURCES.md](SOURCES.md) gives the edition, source address, checksum, rights and every change made.

What the normalized files look like:

- **TXT:** one paragraph per line, a blank line between paragraphs, UTF-8 without a byte-order mark, LF line endings,
  Unicode NFC. Wording, spelling and punctuation are as in the source. Verse and other indented line groups keep their
  line breaks. Project Gutenberg's `_underscore_` italics are kept as written.
- **DOCX:** the same paragraphs with Word's built-in styles: Title and Subtitle for the front matter, Heading 1 for
  chapters (each starting a new page), Heading 2 for chapter subtitles, Normal for body text, and real italics.

Chapter headings are the book's own: Roman numerals, `Tratado Primero`, `STORY OF THE DOOR`. Plain-text importers that
only recognise lines such as `Chapter 1` will not find them in the TXT; the DOCX carries them as headings.

## Synthetic manuscripts

Invented, meaningless text built by `scripts/generate_synthetic.py` from a fixed seed, so every run gives the same bytes.

| File | Words | Chapters | Longest paragraph | TXT size |
| --- | ---: | ---: | ---: | ---: |
| `synthetic/synthetic-25k.txt`, `.docx` | 25,000 | 13 | 2,000 words | 0.2 MB |
| `synthetic/synthetic-50k.txt`, `.docx` | 50,000 | 31 | 5,000 words | 0.3 MB |
| `synthetic/synthetic-100k.txt`, `.docx` | 100,000 | 3 | 12,000 words | 0.6 MB |
| `synthetic/synthetic-250k.txt`, `.docx` | 250,000 | 121, in 5 parts | 20,000 words | 1.6 MB |
| `synthetic/synthetic-1m.txt`, `.docx` | 1,000,000 | 401 | 50,000 words | 6.5 MB |

They include chapters of very uneven length, an exact duplicate chapter heading, a repeated chapter title
(`Interlude`), a heading of more than 60 words, Unicode in a heading, and these Unicode samples in the text: accented
Latin, a decomposed accent, Greek, Cyrillic, Chinese, Japanese, Korean, Hebrew, Arabic, emoji including a joined family
emoji, soft hyphen, no-break space, zero-width space, curly quotes and dashes, ligatures and supplementary-plane letters.
`manifest.json` lists each file's features.

In the TXT, chapter lines start with `Chapter `, and part lines in the 250k file start with `Part `. In the DOCX, chapters
are Heading 1, except in the 250k file, where parts are Heading 1 and chapters are Heading 2.

The 1,000,000-word manuscript is meant to be larger than a writing app will usually accept in one import, so it tests
how a refusal is handled as well as raw scale.

## Using the library for tests

[SCENARIOS.md](SCENARIOS.md) describes what to test with each manuscript: import, responsiveness, navigation, Search,
autosave, backup and restore, Undo, DOCX and PDF publication, and several projects at once.

- Always work on a disposable copy, in a test profile or a fresh browser profile. Never use personal manuscripts.
- Full-size benchmarks are opt-in and run for release candidates, not on every change.

## Rebuild and check

Everything needs only Python 3.9 or later, with no packages to install.

```
python3 scripts/validate.py                 # check every file against manifest.json
python3 scripts/validate.py --rebuild       # also rebuild everything in memory and compare
python3 scripts/build_works.py              # rebuild the public-domain files from works/*/source
python3 scripts/generate_synthetic.py       # rebuild the synthetic files
python3 scripts/generate_synthetic.py --only 25k --out /tmp/wtl   # one synthetic file, elsewhere
```

`build_works.py` uses the committed source files. If one is missing it downloads it from the pinned address in
`scripts/sources.json` and refuses it unless the checksum matches.

## Licences

- The scripts, documentation and `manifest.json` are under the MIT licence in [LICENSE](LICENSE).
- The literary works are in the public domain in the United States. No copyright is claimed in the normalized files.
  The files in `source/` keep Project Gutenberg's own licence. See [SOURCES.md](SOURCES.md), including notes on other
  countries.
- The synthetic manuscripts are dedicated to the public domain under CC0 1.0.

Maintainers and coding agents: read [AGENTS.md](AGENTS.md) before changing anything.
