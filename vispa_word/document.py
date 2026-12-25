"""Lecture et écriture .docx en conservant la mise en page d'origine."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Emu, Pt
from lxml import etree


ALIGN_LEFT = "left"
ALIGN_CENTER = "center"
ALIGN_RIGHT = "right"
ALIGN_JUSTIFY = "justify"

_ALIGN_TO_WD = {
    ALIGN_LEFT: WD_ALIGN_PARAGRAPH.LEFT,
    ALIGN_CENTER: WD_ALIGN_PARAGRAPH.CENTER,
    ALIGN_RIGHT: WD_ALIGN_PARAGRAPH.RIGHT,
    ALIGN_JUSTIFY: WD_ALIGN_PARAGRAPH.JUSTIFY,
}

_WD_TO_ALIGN = {
    WD_ALIGN_PARAGRAPH.LEFT: ALIGN_LEFT,
    WD_ALIGN_PARAGRAPH.CENTER: ALIGN_CENTER,
    WD_ALIGN_PARAGRAPH.RIGHT: ALIGN_RIGHT,
    WD_ALIGN_PARAGRAPH.JUSTIFY: ALIGN_JUSTIFY,
    WD_ALIGN_PARAGRAPH.DISTRIBUTE: ALIGN_JUSTIFY,
}


@dataclass
class TextRun:
    text: str
    bold: bool = False
    italic: bool = False
    underline: bool = False
    font_name: str = "Calibri"
    font_size_pt: float = 11.0


@dataclass
class Paragraph:
    runs: list[TextRun] = field(default_factory=list)
    alignment: str = ALIGN_LEFT
    source_index: int | None = None

    @property
    def text(self) -> str:
        return "".join(run.text for run in self.runs)


@dataclass
class PageLayout:
    width_emu: int = 7_560_310  # A4
    height_emu: int = 10_692_630
    margin_left_emu: int = 914_400
    margin_right_emu: int = 914_400
    margin_top_emu: int = 914_400
    margin_bottom_emu: int = 914_400
    sect_pr_xml: str | None = None


@dataclass
class WordDocument:
    paragraphs: list[Paragraph] = field(default_factory=list)
    layout: PageLayout = field(default_factory=PageLayout)
    source_path: Path | None = None
    original_bytes: bytes | None = None

    def plain_text(self) -> str:
        return "\n".join(paragraph.text for paragraph in self.paragraphs)


def new_document() -> WordDocument:
    return WordDocument(
        paragraphs=[Paragraph(runs=[TextRun(text="")])],
        layout=PageLayout(),
    )


def _alignment_of(paragraph) -> str:
    value = paragraph.alignment
    if value is None:
        ppr = paragraph._p.find(qn("w:pPr"))
        if ppr is not None:
            jc = ppr.find(qn("w:jc"))
            if jc is not None:
                raw = (jc.get(qn("w:val")) or "").lower()
                mapping = {
                    "left": ALIGN_LEFT,
                    "start": ALIGN_LEFT,
                    "center": ALIGN_CENTER,
                    "right": ALIGN_RIGHT,
                    "end": ALIGN_RIGHT,
                    "both": ALIGN_JUSTIFY,
                    "justify": ALIGN_JUSTIFY,
                    "distribute": ALIGN_JUSTIFY,
                }
                return mapping.get(raw, ALIGN_LEFT)
        return ALIGN_LEFT
    return _WD_TO_ALIGN.get(value, ALIGN_LEFT)


def _run_from_docx(run) -> TextRun:
    font = run.font
    name = font.name or "Calibri"
    size = font.size.pt if font.size is not None else 11.0
    underline = bool(run.underline) if run.underline is not None else False
    return TextRun(
        text=run.text or "",
        bold=bool(run.bold),
        italic=bool(run.italic),
        underline=underline,
        font_name=name,
        font_size_pt=float(size),
    )


def _paragraph_from_docx(paragraph, source_index: int) -> Paragraph:
    runs = [_run_from_docx(run) for run in paragraph.runs]
    if not runs:
        runs = [TextRun(text=paragraph.text or "")]
    return Paragraph(runs=runs, alignment=_alignment_of(paragraph), source_index=source_index)


def _layout_from_document(document: Document) -> PageLayout:
    layout = PageLayout()
    if not document.sections:
        return layout
    section = document.sections[0]
    if section.page_width:
        layout.width_emu = int(section.page_width)
    if section.page_height:
        layout.height_emu = int(section.page_height)
    if section.left_margin:
        layout.margin_left_emu = int(section.left_margin)
    if section.right_margin:
        layout.margin_right_emu = int(section.right_margin)
    if section.top_margin:
        layout.margin_top_emu = int(section.top_margin)
    if section.bottom_margin:
        layout.margin_bottom_emu = int(section.bottom_margin)
    sect_pr = section._sectPr
    if sect_pr is not None:
        layout.sect_pr_xml = etree.tostring(sect_pr, encoding=str)
    return layout


def load_docx(path: str | Path) -> WordDocument:
    file_path = Path(path)
    document = Document(str(file_path))
    paragraphs = [
        _paragraph_from_docx(paragraph, index)
        for index, paragraph in enumerate(document.paragraphs)
    ]
    if not paragraphs:
        paragraphs = [Paragraph(runs=[TextRun(text="")])]
    return WordDocument(
        paragraphs=paragraphs,
        layout=_layout_from_document(document),
        source_path=file_path,
        original_bytes=file_path.read_bytes(),
    )


def _clear_runs(paragraph) -> None:
    element = paragraph._p
    for child in list(element):
        if child.tag == qn("w:r"):
            element.remove(child)


def _apply_run(paragraph, run: TextRun) -> None:
    docx_run = paragraph.add_run(run.text)
    docx_run.bold = run.bold
    docx_run.italic = run.italic
    docx_run.underline = run.underline
    if run.font_name:
        docx_run.font.name = run.font_name
        rpr = docx_run._element.get_or_add_rPr()
        rfonts = rpr.find(qn("w:rFonts"))
        if rfonts is None:
            rfonts = etree.SubElement(rpr, qn("w:rFonts"))
        rfonts.set(qn("w:ascii"), run.font_name)
        rfonts.set(qn("w:hAnsi"), run.font_name)
        rfonts.set(qn("w:cs"), run.font_name)
    if run.font_size_pt:
        docx_run.font.size = Pt(run.font_size_pt)


def _write_paragraph(paragraph, model: Paragraph) -> None:
    _clear_runs(paragraph)
    paragraph.alignment = _ALIGN_TO_WD.get(model.alignment, WD_ALIGN_PARAGRAPH.LEFT)
    runs = model.runs or [TextRun(text="")]
    for run in runs:
        _apply_run(paragraph, run)


def _apply_layout(document: Document, layout: PageLayout) -> None:
    if not document.sections:
        return
    section = document.sections[0]
    if layout.sect_pr_xml:
        # Keep original section properties (headers, page size, margins, columns).
        return
    section.page_width = Emu(layout.width_emu)
    section.page_height = Emu(layout.height_emu)
    section.left_margin = Emu(layout.margin_left_emu)
    section.right_margin = Emu(layout.margin_right_emu)
    section.top_margin = Emu(layout.margin_top_emu)
    section.bottom_margin = Emu(layout.margin_bottom_emu)


def save_docx(model: WordDocument, path: str | Path) -> Path:
    """Write *model* to *path*, preserving original package parts when possible."""
    target = Path(path)
    if model.original_bytes:
        document = Document(str(_write_temp_original(model.original_bytes)))
    elif model.source_path and model.source_path.is_file():
        document = Document(str(model.source_path))
    else:
        document = Document()

    existing = list(document.paragraphs)
    models = model.paragraphs or [Paragraph(runs=[TextRun(text="")])]

    for index, para_model in enumerate(models):
        if index < len(existing):
            _write_paragraph(existing[index], para_model)
        else:
            created = document.add_paragraph()
            _write_paragraph(created, para_model)

    if len(existing) > len(models):
        for extra in existing[len(models) :]:
            parent = extra._p.getparent()
            if parent is not None:
                parent.remove(extra._p)

    _apply_layout(document, model.layout)
    target.parent.mkdir(parents=True, exist_ok=True)
    document.save(str(target))
    model.source_path = target
    model.original_bytes = target.read_bytes()
    return target


def _write_temp_original(data: bytes) -> Path:
    import tempfile

    handle = tempfile.NamedTemporaryFile(suffix=".docx", delete=False)
    handle.write(data)
    handle.close()
    return Path(handle.name)


def section_snapshot(path: str | Path) -> dict[str, int | str | None]:
    """Return layout values used to verify a round trip."""
    document = Document(str(path))
    section = document.sections[0]
    sect_pr = section._sectPr
    return {
        "page_width": int(section.page_width) if section.page_width else None,
        "page_height": int(section.page_height) if section.page_height else None,
        "left_margin": int(section.left_margin) if section.left_margin else None,
        "right_margin": int(section.right_margin) if section.right_margin else None,
        "top_margin": int(section.top_margin) if section.top_margin else None,
        "bottom_margin": int(section.bottom_margin) if section.bottom_margin else None,
        "sect_pr": etree.tostring(sect_pr, encoding=str) if sect_pr is not None else None,
    }
