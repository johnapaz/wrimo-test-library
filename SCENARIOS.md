# Test scenarios

What to test with each manuscript. These describe what to do and what to watch for, not one app version's numbers:
take limits and targets from the version under test, and record results with the release evidence, not here.

## Ground rules

- Use a disposable copy of each file, in a test profile or a fresh browser profile, never a profile with real writing.
- Keep a copy of `manifest.json` beside your results so every number can be traced to an exact file.
- Small checks (the 25k and 50k files, one public-domain work) suit everyday manual testing.
- Full benchmarks (100k and up, timings, several projects) are opt-in and run for release candidates. Note the device,
  operating system, browser and version, and whether the device was on battery.

## Which manuscript for what

| Need | Use |
| --- | --- |
| Real prose, ordinary chapters | The Time Machine, Jekyll and Hyde |
| Dialogue, many short paragraphs | The Great Gatsby (1,650 paragraphs) |
| Many short chapters | The Awakening (39 chapters) |
| German, long sentences, ß and umlauts | Die Verwandlung |
| Spanish, accents, chapter subtitles | Lazarillo de Tormes |
| Verse with line breaks inside a paragraph | The Great Gatsby (dedication, epigraph, songs), The Awakening |
| Exact size steps | synthetic 25k, 50k, 100k, 250k, 1M |
| Very long paragraphs | synthetic 100k (12,000 words), 250k (20,000), 1M (50,000) |
| Few huge chapters | synthetic 100k (3 chapters) |
| Two heading levels | synthetic 250k (parts and chapters) |
| Duplicate and repeated headings, a 60-word heading | any synthetic file from 25k up |
| Unicode stress | any synthetic file |
| Over typical import limits | synthetic 1M |

## Import

1. Import each TXT and DOCX into a new project.
2. Compare what arrives with `manifest.json`: paragraph count, chapter count, word count, first and last paragraph.
3. DOCX: chapters arrive as headings, subtitles as a lower heading level, italics as italics.
4. TXT: note which headings the importer recognises. Synthetic files use `Chapter ` and `Part ` lines; the public-domain
   works use the book's own headings, which a `Chapter`-only rule will not find.
5. Unicode: every sample listed under `features.unicode_samples` arrives unchanged, including the decomposed accent,
   zero-width space and joined emoji.
6. Synthetic 1M: if it is over the version's limits, the refusal is clear, names the limit, and leaves the project as
   it was. If it is accepted, run the responsiveness checks below on it.

## Responsiveness

- Type in the middle of the longest paragraph and at the end of the largest file. Watch for delay between key and
  character, and for dropped keys.
- Scroll from start to end; jump to the last chapter; resize the window; switch to a phone-width layout and to
  200% zoom.
- Note anything that freezes the page for more than a moment.

## Navigation

- The outline or chapter list shows every chapter in order, including both copies of the duplicate heading and every
  `Interlude`, and each entry goes to the right place.
- The 60-word heading wraps or truncates without breaking the layout.
- In the 250k file, parts and chapters show as two levels.
- Navigation lands on the right chapter in the 401-chapter file.

## Search

- Search for an accented word (`Dvořák`, `señora`, `Lázaro`, `Mistkäfer` and `großen` in Kafka) with and without accents, and note how
  the version treats them.
- Search `café`, which appears once composed and once decomposed (`cafe` plus a combining accent), and note whether
  both are found.
- Search Chinese, Japanese, Korean, Hebrew and Arabic samples, and an emoji.
- Search a common word (`the`) in the 1M or 250k file: result count, time to first result, and whether the page stays
  usable.
- Search inside the 50,000-word paragraph and confirm the match is shown in view.

## Autosave

- Edit at the start, middle and end of the 250k file; reload; the edits are there and nothing else changed.
- Make an edit and close the tab straight away; reopen; note what was kept.
- Watch whether saving makes typing stutter in the largest file the version accepts.

## Backup and restore

1. Import a manuscript, make a known edit, and take a backup.
2. Restore it into a clean profile.
3. Export or copy the text out and compare it with the original plus your edit: word count, paragraph count, and the
   Unicode samples.
4. Repeat with two projects in the same backup.

## Undo

- Undo straight after an import: note whether it removes the whole import in one step and leaves the project usable.
- Paste a whole chapter of the 100k file, then undo and redo.
- Make many small edits in a long paragraph and undo them all.

## Publication

- Export each public-domain work to DOCX and PDF.
- Chapters start where expected, headings keep their levels, italics survive, and verse keeps its line breaks.
- The PDF shows every Unicode sample from a synthetic file without missing-glyph boxes; note any script that falls back
  to another font.
- The 60-word heading and the 50,000-word paragraph lay out without overflow or a hang.
- Compare word counts of the exported text with `manifest.json`.

## Several projects

- Import three or more manuscripts as separate projects, including one large one.
- Switch between them; edits stay in the right project; Search and the outline show only the open project.
- Delete one disposable project and confirm the others are untouched.
