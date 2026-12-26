"""Body text inside tables, controls, and text boxes must load and save."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from lxml import etree

from vispa_word.document import load_docx, save_docx


DIALOGUE = (
    "KATARA",
    "007",
    "attention à la bombe d'eau !",
    "SOKKA",
    "015",
    "bravo ! tu viens d'éclabousser des cartes vieilles de cinq mille ans !",
    "désolée.",
)


def make_chapter_fixture(path: Path) -> None:
    """Reproduce a chapter script: page titles in the body, dialogue in a table."""
    document = Document()
    title = document.add_paragraph("TOME_05_CHAPITRE_05")
    title.alignment = 1
    document.add_paragraph("PAGE_01")
    document.add_paragraph("PAGE_02")
    table = document.add_table(rows=4, cols=2)
    rows = [
        ("KATARA", ["007", "attention à la bombe d'eau !"]),
        ("", ["aaa", "oui !"]),
        ("SOKKA", ["015", "bravo ! tu viens d'éclabousser des cartes vieilles de cinq mille ans !"]),
        ("KATARA", ["016", "désolée."]),
    ]
    for index, (speaker, lines) in enumerate(rows):
        table.rows[index].cells[0].text = speaker
        cell = table.rows[index].cells[1]
        cell.text = lines[0]
        for extra in lines[1:]:
            cell.add_paragraph(extra)
    document.add_paragraph("PAGE_03")
    document.save(str(path))


def _add_sdt_paragraph(document: Document, text: str) -> None:
    body = document.element.body
    sdt = etree.Element(qn("w:sdt"))
    content = etree.SubElement(sdt, qn("w:sdtContent"))
    paragraph = etree.SubElement(content, qn("w:p"))
    run = etree.SubElement(paragraph, qn("w:r"))
    node = etree.SubElement(run, qn("w:t"))
    node.text = text
    sect = body.find(qn("w:sectPr"))
    if sect is not None:
        sect.addprevious(sdt)
    else:
        body.append(sdt)


def _add_textbox_paragraph(document: Document, text: str) -> None:
    paragraph = document.add_paragraph()
    xml = (
        '<w:r xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:v="urn:schemas-microsoft-com:vml">'
        "<w:pict><v:shape><v:textbox><w:txbxContent>"
        f"<w:p><w:r><w:t>{text}</w:t></w:r></w:p>"
        "</w:txbxContent></v:textbox></v:shape></w:pict></w:r>"
    )
    paragraph._p.append(etree.fromstring(xml))


class DocxBodyTests(unittest.TestCase):
    def test_table_dialogue_loads_with_page_titles(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "chapter.docx"
            make_chapter_fixture(source)
            text = load_docx(source).plain_text()
            self.assertIn("PAGE_02", text)
            self.assertIn("PAGE_03", text)
            for line in DIALOGUE:
                self.assertIn(line, text)

    def test_table_dialogue_survives_save(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "chapter.docx"
            target = Path(folder) / "saved.docx"
            make_chapter_fixture(source)
            model = load_docx(source)
            save_docx(model, target)
            saved = Document(str(target))
            self.assertEqual(len(saved.tables), 1)
            reloaded = load_docx(target).plain_text()
            for line in DIALOGUE:
                self.assertIn(line, reloaded)

    def test_edited_table_dialogue_survives_save(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "chapter.docx"
            target = Path(folder) / "saved.docx"
            make_chapter_fixture(source)
            model = load_docx(source)
            for paragraph in model.paragraphs:
                if "bombe d'eau" in paragraph.text:
                    paragraph.runs[0].text = "attention à la vague !"
                    break
            else:
                self.fail("dialogue paragraph missing")
            save_docx(model, target)
            reloaded = load_docx(target).plain_text()
            self.assertIn("attention à la vague !", reloaded)
            self.assertNotIn("bombe d'eau", reloaded)
            self.assertIn("KATARA", reloaded)

    def test_content_control_and_textbox_load(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "nested.docx"
            document = Document()
            document.add_paragraph("PAGE_02")
            _add_sdt_paragraph(document, "KATARA in control")
            _add_textbox_paragraph(document, "SOKKA in text box")
            document.save(str(source))
            text = load_docx(source).plain_text()
            self.assertIn("PAGE_02", text)
            self.assertIn("KATARA in control", text)
            self.assertIn("SOKKA in text box", text)

    def test_hyperlink_text_loads(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "link.docx"
            document = Document()
            paragraph = document.add_paragraph("PAGE_02 ")
            hyperlink = etree.SubElement(paragraph._p, qn("w:hyperlink"))
            run = etree.SubElement(hyperlink, qn("w:r"))
            node = etree.SubElement(run, qn("w:t"))
            node.text = "dialogue in hyperlink"
            document.save(str(source))
            self.assertIn("dialogue in hyperlink", load_docx(source).plain_text())


if __name__ == "__main__":
    unittest.main()
