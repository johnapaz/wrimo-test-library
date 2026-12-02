"""Shared helpers for the WriMo test library: the paragraph model, plain-text and DOCX writers, counts and hashes.

Standard library only, so every output is reproducible from the sources with any Python 3.9+.
A document is a list of blocks: {"style": "Title"|"Subtitle"|"Heading1"|"Heading2"|"Normal", "text": str}.
Text may contain "\n" (a line break inside one paragraph, such as verse) and _underscored_ spans, which the
DOCX writer sets in italics and the plain-text writer keeps as written.
"""
from __future__ import annotations

import hashlib
import io
import json
import re
import unicodedata
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
WORD = re.compile(r"[\w’'-]*\w[\w’'-]*", re.UNICODE)
ITALIC = re.compile(r"_([^_\n]+?)_")
ZIP_DATE = (1980, 1, 1, 0, 0, 0)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def words(text: str) -> int:
    """Words are runs of letters or digits, allowing inner apostrophes and hyphens. Underscores used as italic marks don't count."""
    return len(WORD.findall(text.replace("_", " ")))


def nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def to_txt(blocks: list[dict]) -> str:
    """One paragraph per line, a blank line between paragraphs, LF endings, UTF-8 without BOM. Verse keeps its line breaks."""
    return "\n\n".join(b["text"] for b in blocks) + "\n"


def chapters(blocks: list[dict]) -> list[dict]:
    """Heading 1 sections with their word counts. Text before the first Heading 1 is front matter."""
    out: list[dict] = []
    for b in blocks:
        if b["style"] == "Heading1":
            out.append({"title": b["text"], "words": 0, "paragraphs": 0})
        elif out and b["style"] != "Heading2":
            out[-1]["words"] += words(b["text"])
            out[-1]["paragraphs"] += 1
        elif out:
            out[-1]["subtitle"] = b["text"]
    return out


# --- DOCX ---------------------------------------------------------------------------------------------------------

CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/><Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/><Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/></Types>"""

RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/><Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/></Relationships>"""

DOC_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>"""

APP = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"><Application>wrimo-test-library</Application></Properties>"""


def _style(style_id: str, name: str, ppr: str, rpr: str, ui: int) -> str:
    return (f'<w:style w:type="paragraph" w:styleId="{style_id}"><w:name w:val="{name}"/><w:basedOn w:val="Normal"/>'
            f'<w:next w:val="Normal"/><w:uiPriority w:val="{ui}"/><w:qFormat/><w:pPr>{ppr}</w:pPr><w:rPr>{rpr}</w:rPr></w:style>')


def styles_xml(lang: str) -> str:
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            '<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/>'
            f'<w:sz w:val="24"/><w:szCs w:val="24"/><w:lang w:val="{lang}"/></w:rPr></w:rPrDefault>'
            '<w:pPrDefault><w:pPr><w:spacing w:after="160" w:line="360" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>'
            '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/></w:style>'
            + _style("Title", "Title", '<w:jc w:val="center"/><w:spacing w:after="240"/>', '<w:sz w:val="48"/><w:szCs w:val="48"/>', 10)
            + _style("Subtitle", "Subtitle", '<w:jc w:val="center"/>', '<w:i/><w:sz w:val="28"/><w:szCs w:val="28"/>', 11)
            + _style("Heading1", "heading 1", '<w:keepNext/><w:pageBreakBefore/><w:spacing w:before="480" w:after="240"/><w:outlineLvl w:val="0"/>',
                     '<w:b/><w:sz w:val="32"/><w:szCs w:val="32"/>', 9)
            + _style("Heading2", "heading 2", '<w:keepNext/><w:spacing w:before="120" w:after="240"/><w:outlineLvl w:val="1"/>',
                     '<w:i/><w:sz w:val="28"/><w:szCs w:val="28"/>', 9)
            + '</w:styles>')


def _runs(text: str, italics: bool) -> str:
    out = []
    pos = 0
    spans = [(m.start(), m.end(), m.group(1)) for m in ITALIC.finditer(text)] if italics else []
    pieces: list[tuple[str, bool]] = []
    for start, end, inner in spans:
        if start > pos:
            pieces.append((text[pos:start], False))
        pieces.append((inner, True))
        pos = end
    if pos < len(text):
        pieces.append((text[pos:], False))
    for piece, italic in pieces:
        rpr = "<w:rPr><w:i/></w:rPr>" if italic else ""
        lines = piece.split("\n")
        body = "<w:br/>".join(f'<w:t xml:space="preserve">{escape(line)}</w:t>' for line in lines)
        out.append(f"<w:r>{rpr}{body}</w:r>")
    return "".join(out)


def document_xml(blocks: list[dict], italics: bool = True) -> str:
    paras = []
    for b in blocks:
        ppr = "" if b["style"] == "Normal" else f'<w:pPr><w:pStyle w:val="{b["style"]}"/></w:pPr>'
        paras.append(f"<w:p>{ppr}{_runs(b['text'], italics)}</w:p>")
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
            + "".join(paras)
            + '<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="720" w:footer="720" w:gutter="0"/></w:sectPr>'
            '</w:body></w:document>')


def core_xml(title: str, author: str, lang: str) -> str:
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/">'
            f"<dc:title>{escape(title)}</dc:title><dc:creator>{escape(author)}</dc:creator><dc:language>{lang}</dc:language>"
            "</cp:coreProperties>")


def to_docx(blocks: list[dict], title: str, author: str, lang: str, italics: bool = True) -> bytes:
    """A minimal, valid WordprocessingML package. Fixed timestamps and order make the bytes reproducible."""
    parts = [
        ("[Content_Types].xml", CONTENT_TYPES),
        ("_rels/.rels", RELS),
        ("docProps/app.xml", APP),
        ("docProps/core.xml", core_xml(title, author, lang)),
        ("word/_rels/document.xml.rels", DOC_RELS),
        ("word/document.xml", document_xml(blocks, italics)),
        ("word/styles.xml", styles_xml(lang)),
    ]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, text in parts:
            info = zipfile.ZipInfo(name, ZIP_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            info.create_system = 3
            z.writestr(info, text.encode("utf-8"), compresslevel=9)
    return buf.getvalue()


def docx_blocks(data: bytes) -> list[dict]:
    """Reads back what to_docx wrote, as an independent check: paragraph style and plain text, line breaks as "\n"."""
    xml = zipfile.ZipFile(io.BytesIO(data)).read("word/document.xml").decode("utf-8")
    out = []
    for p in re.findall(r"<w:p>(.*?)</w:p>", xml, re.S):
        style = re.search(r'<w:pStyle w:val="([^"]+)"/>', p)
        text = "".join("\n" if m.group(0) == "<w:br/>" else m.group(1) for m in re.finditer(r"<w:t[^>]*>([^<]*)</w:t>|<w:br/>", p))
        text = text.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")
        out.append({"style": style.group(1) if style else "Normal", "text": text})
    return out


def write_json(path: Path, value) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
