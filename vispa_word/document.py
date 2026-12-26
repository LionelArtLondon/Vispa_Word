"""Lecture et écriture .docx en conservant la mise en page d'origine."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Emu, Pt
from docx.text.paragraph import Paragraph as DocxParagraph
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

_MC_FALLBACK = "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"
_W_P = qn("w:p")
_W_R = qn("w:r")
_W_T = qn("w:t")
_W_TAB = qn("w:tab")
_W_BR = qn("w:br")
_W_CR = qn("w:cr")
_W_PPR = qn("w:pPr")
_W_RPR = qn("w:rPr")
_W_DEL = qn("w:del")
_W_TXBX = qn("w:txbxContent")
_W_SECTPR = qn("w:sectPr")
_SKIP_CONTAINERS = {_W_DEL, qn("w:moveFrom"), _MC_FALLBACK}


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
    border_top: bool = False
    border_bottom: bool = False

    @property
    def text(self) -> str:
        return "".join(run.text for run in self.runs)


@dataclass
class TableCell:
    paragraphs: list[Paragraph] = field(default_factory=list)
    width_emu: int | None = None


@dataclass
class TableRow:
    cells: list[TableCell] = field(default_factory=list)


@dataclass
class Table:
    rows: list[TableRow] = field(default_factory=list)
    column_widths_emu: list[int] = field(default_factory=list)


@dataclass
class PageLayout:
    width_emu: int = 7_560_310  # A4
    height_emu: int = 10_692_630
    margin_left_emu: int = 914_400
    margin_right_emu: int = 914_400
    margin_top_emu: int = 914_400
    margin_bottom_emu: int = 914_400
    sect_pr_xml: str | None = None
    column_count: int = 1
    column_gap_emu: int = 457_200
    column_widths_emu: list[int] = field(default_factory=list)


@dataclass
class WordDocument:
    paragraphs: list[Paragraph] = field(default_factory=list)
    layout: PageLayout = field(default_factory=PageLayout)
    source_path: Path | None = None
    original_bytes: bytes | None = None
    blocks: list[Paragraph | Table] = field(default_factory=list)

    def plain_text(self) -> str:
        return "\n".join(paragraph.text for paragraph in self.paragraphs)


def new_document() -> WordDocument:
    paragraph = Paragraph(runs=[TextRun(text="")])
    return WordDocument(
        paragraphs=[paragraph],
        layout=PageLayout(),
        blocks=[paragraph],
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


def _on_off(rpr, tag: str) -> bool:
    if rpr is None:
        return False
    node = rpr.find(qn(tag))
    if node is None:
        return False
    value = (node.get(qn("w:val")) or "true").lower()
    return value not in {"0", "false", "off", "none"}


def _inside_textbox(node, stop) -> bool:
    current = node.getparent()
    while current is not None and current is not stop:
        if current.tag == _W_TXBX:
            return True
        current = current.getparent()
    return False


def _run_from_xml(run_element) -> TextRun:
    rpr = run_element.find(_W_RPR)
    font_name = "Calibri"
    font_size = 11.0
    if rpr is not None:
        rfonts = rpr.find(qn("w:rFonts"))
        if rfonts is not None:
            font_name = (
                rfonts.get(qn("w:ascii"))
                or rfonts.get(qn("w:hAnsi"))
                or rfonts.get(qn("w:cs"))
                or font_name
            )
        sz = rpr.find(qn("w:sz"))
        if sz is not None and sz.get(qn("w:val")):
            try:
                font_size = float(sz.get(qn("w:val"))) / 2.0
            except ValueError:
                font_size = 11.0
    parts: list[str] = []
    for node in run_element.iter():
        if node is not run_element and _inside_textbox(node, run_element):
            continue
        if node.tag == _W_T:
            parts.append(node.text or "")
        elif node.tag == _W_TAB:
            parts.append("\t")
        elif node.tag in {_W_BR, _W_CR}:
            parts.append("\n")
    underline = False
    if rpr is not None:
        underline_node = rpr.find(qn("w:u"))
        if underline_node is not None:
            underline = (underline_node.get(qn("w:val")) or "single").lower() not in {
                "0",
                "false",
                "off",
                "none",
            }
    return TextRun(
        text="".join(parts),
        bold=_on_off(rpr, "w:b"),
        italic=_on_off(rpr, "w:i"),
        underline=underline,
        font_name=font_name,
        font_size_pt=font_size,
    )


def _collect_runs(paragraph_element) -> list[TextRun]:
    runs: list[TextRun] = []

    def walk(node) -> None:
        for child in node:
            if child.tag in _SKIP_CONTAINERS or child.tag == _W_TXBX:
                continue
            if child.tag == _W_R:
                runs.append(_run_from_xml(child))
            elif child.tag != _W_PPR:
                walk(child)

    walk(paragraph_element)
    return [run for run in runs if run.text or run.bold or run.italic or run.underline]


def _iter_textbox_paragraphs(paragraph_element):
    for txbx in paragraph_element.iter(_W_TXBX):
        if _inside_textbox(txbx, paragraph_element):
            continue
        parent = txbx.getparent()
        skipped = False
        while parent is not None and parent is not paragraph_element:
            if parent.tag in _SKIP_CONTAINERS:
                skipped = True
                break
            parent = parent.getparent()
        if skipped:
            continue
        yield from _iter_paragraph_elements(txbx)


def _iter_paragraph_elements(container):
    """Yield paragraph XML nodes in reading order, including tables and controls."""
    for child in container:
        if child.tag in _SKIP_CONTAINERS or child.tag == _W_SECTPR:
            continue
        if child.tag == _W_P:
            yield child
            yield from _iter_textbox_paragraphs(child)
        else:
            yield from _iter_paragraph_elements(child)


def _border_on(paragraph_element, side: str) -> bool:
    ppr = paragraph_element.find(_W_PPR)
    if ppr is None:
        return False
    pbdr = ppr.find(qn("w:pBdr"))
    if pbdr is None:
        return False
    node = pbdr.find(qn(f"w:{side}"))
    if node is None:
        return False
    value = (node.get(qn("w:val")) or "single").lower()
    return value not in {"nil", "none", "0", "false", "off"}


def _paragraph_from_element(paragraph_element, document: Document, source_index: int) -> Paragraph:
    wrapped = DocxParagraph(paragraph_element, document)
    runs = _collect_runs(paragraph_element)
    if not runs:
        runs = [TextRun(text="")]
    return Paragraph(
        runs=runs,
        alignment=_alignment_of(wrapped),
        source_index=source_index,
        border_top=_border_on(paragraph_element, "top"),
        border_bottom=_border_on(paragraph_element, "bottom"),
    )


def _twips_attr(element, attr: str) -> int | None:
    if element is None:
        return None
    raw = element.get(qn(attr))
    if not raw:
        return None
    try:
        return int(raw) * 635
    except ValueError:
        return None


def _table_column_widths(table_element) -> list[int]:
    grid = table_element.find(qn("w:tblGrid"))
    if grid is None:
        return []
    widths = []
    for col in grid.findall(qn("w:gridCol")):
        width = _twips_attr(col, "w:w")
        if width:
            widths.append(width)
    return widths


def _cell_width_emu(cell_element) -> int | None:
    tcpr = cell_element.find(qn("w:tcPr"))
    if tcpr is None:
        return None
    return _twips_attr(tcpr.find(qn("w:tcW")), "w:w")


def _blocks_from_container(container, document: Document, counter: list[int]) -> list[Paragraph | Table]:
    blocks: list[Paragraph | Table] = []
    for child in container:
        if child.tag in _SKIP_CONTAINERS or child.tag == _W_SECTPR:
            continue
        if child.tag == _W_P:
            blocks.append(_paragraph_from_element(child, document, counter[0]))
            counter[0] += 1
            for textbox_paragraph in _iter_textbox_paragraphs(child):
                blocks.append(_paragraph_from_element(textbox_paragraph, document, counter[0]))
                counter[0] += 1
        elif child.tag == qn("w:tbl"):
            blocks.append(_table_from_element(child, document, counter))
        else:
            blocks.extend(_blocks_from_container(child, document, counter))
    return blocks


def _table_from_element(table_element, document: Document, counter: list[int]) -> Table:
    rows: list[TableRow] = []
    widths = _table_column_widths(table_element)
    for row_element in table_element.findall(qn("w:tr")):
        cells: list[TableCell] = []
        for cell_element in row_element.findall(qn("w:tc")):
            paragraphs: list[Paragraph] = []
            for block in _blocks_from_container(cell_element, document, counter):
                if isinstance(block, Paragraph):
                    paragraphs.append(block)
                else:
                    paragraphs.extend(_flatten_blocks([block]))
            if not paragraphs:
                paragraphs = [Paragraph(runs=[TextRun(text="")], source_index=counter[0])]
                counter[0] += 1
            cells.append(TableCell(paragraphs=paragraphs, width_emu=_cell_width_emu(cell_element)))
        if cells:
            rows.append(TableRow(cells=cells))
    return Table(rows=rows, column_widths_emu=widths)


def _flatten_blocks(blocks: list[Paragraph | Table]) -> list[Paragraph]:
    paragraphs: list[Paragraph] = []
    for block in blocks:
        if isinstance(block, Paragraph):
            paragraphs.append(block)
        else:
            for row in block.rows:
                for cell in row.cells:
                    paragraphs.extend(cell.paragraphs)
    return paragraphs


def _paragraphs_from_document(document: Document) -> list[Paragraph]:
    elements = list(_iter_paragraph_elements(document.element.body))
    paragraphs = [
        _paragraph_from_element(element, document, index)
        for index, element in enumerate(elements)
    ]
    if not paragraphs:
        paragraphs = [Paragraph(runs=[TextRun(text="")])]
    return paragraphs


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
        cols = sect_pr.find(qn("w:cols"))
        if cols is not None:
            raw_num = cols.get(qn("w:num"))
            if raw_num:
                layout.column_count = max(1, int(raw_num))
            raw_space = cols.get(qn("w:space"))
            if raw_space:
                layout.column_gap_emu = int(raw_space) * 635  # twips to EMU
            widths = []
            for col in cols.findall(qn("w:col")):
                raw_w = col.get(qn("w:w"))
                if raw_w:
                    widths.append(int(raw_w) * 635)
            layout.column_widths_emu = widths
    return layout


def load_docx(path: str | Path) -> WordDocument:
    file_path = Path(path)
    document = Document(str(file_path))
    blocks = _blocks_from_container(document.element.body, document, [0])
    paragraphs = _flatten_blocks(blocks) or [Paragraph(runs=[TextRun(text="")])]
    return WordDocument(
        paragraphs=paragraphs,
        layout=_layout_from_document(document),
        source_path=file_path,
        original_bytes=file_path.read_bytes(),
        blocks=blocks or paragraphs,
    )


def _clear_paragraph_content(paragraph) -> None:
    element = paragraph._p
    for child in list(element):
        if child.tag != _W_PPR:
            element.remove(child)


def _apply_run(paragraph, run: TextRun) -> None:
    pieces = (run.text or "").split("\n")
    for index, piece in enumerate(pieces):
        docx_run = paragraph.add_run(piece)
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
        if index < len(pieces) - 1:
            docx_run.add_break()


def _write_paragraph(paragraph, model: Paragraph) -> None:
    _clear_paragraph_content(paragraph)
    paragraph.alignment = _ALIGN_TO_WD.get(model.alignment, WD_ALIGN_PARAGRAPH.LEFT)
    runs = model.runs or [TextRun(text="")]
    for run in runs:
        _apply_run(paragraph, run)


def _paragraph_unchanged(original: Paragraph, model: Paragraph) -> bool:
    if original.text != model.text or original.alignment != model.alignment:
        return False
    original_flags = [(run.bold, run.italic, run.underline) for run in original.runs if run.text]
    model_flags = [(run.bold, run.italic, run.underline) for run in model.runs if run.text]
    return original_flags == model_flags or not model_flags


def _twips(emu: int) -> str:
    return str(max(0, int(round(emu / 635))))


def _apply_columns(section, layout: PageLayout) -> None:
    sect_pr = section._sectPr
    cols = sect_pr.find(qn("w:cols"))
    if cols is None:
        cols = etree.SubElement(sect_pr, qn("w:cols"))
    for child in list(cols):
        cols.remove(child)
    count = max(1, int(layout.column_count or 1))
    cols.set(qn("w:num"), str(count))
    cols.set(qn("w:space"), _twips(layout.column_gap_emu or 457_200))
    widths = list(layout.column_widths_emu or [])
    equal = len(widths) != count
    cols.set(qn("w:equalWidth"), "1" if equal else "0")
    if not equal:
        for index, width in enumerate(widths):
            col = etree.SubElement(cols, qn("w:col"))
            col.set(qn("w:w"), _twips(width))
            if index < count - 1:
                col.set(qn("w:space"), _twips(layout.column_gap_emu or 457_200))
    layout.sect_pr_xml = etree.tostring(sect_pr, encoding=str)


def _apply_layout(document: Document, layout: PageLayout) -> None:
    if not document.sections:
        return
    section = document.sections[0]
    if not layout.sect_pr_xml:
        section.page_width = Emu(layout.width_emu)
        section.page_height = Emu(layout.height_emu)
        section.left_margin = Emu(layout.margin_left_emu)
        section.right_margin = Emu(layout.margin_right_emu)
        section.top_margin = Emu(layout.margin_top_emu)
        section.bottom_margin = Emu(layout.margin_bottom_emu)
    _apply_columns(section, layout)


def _write_models_into_document(document: Document, models: list[Paragraph]) -> None:
    elements = list(_iter_paragraph_elements(document.element.body))
    for index, para_model in enumerate(models):
        if index < len(elements):
            wrapped = DocxParagraph(elements[index], document)
            original = _paragraph_from_element(elements[index], document, index)
            if not _paragraph_unchanged(original, para_model):
                _write_paragraph(wrapped, para_model)
        else:
            created = document.add_paragraph()
            _write_paragraph(created, para_model)

    if len(elements) > len(models):
        for extra in elements[len(models) :]:
            wrapped = DocxParagraph(extra, document)
            _write_paragraph(wrapped, Paragraph(runs=[TextRun(text="")]))


def save_docx(model: WordDocument, path: str | Path) -> Path:
    """Write *model* to *path*, preserving original package parts when possible."""
    target = Path(path)
    if model.original_bytes:
        document = Document(str(_write_temp_original(model.original_bytes)))
    elif model.source_path and model.source_path.is_file():
        document = Document(str(model.source_path))
    else:
        document = Document()

    models = model.paragraphs or [Paragraph(runs=[TextRun(text="")])]
    if model.original_bytes or (model.source_path and model.source_path.is_file()):
        _write_models_into_document(document, models)
    else:
        existing = list(document.paragraphs)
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
