"""Round-trip .docx layout and spell-check smoke tests."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt, RGBColor

from vispa_word.document import load_docx, save_docx, section_snapshot
from vispa_word.language import LanguageService
from vispa_word.paths import language_root


def _make_sample(path: Path) -> None:
    document = Document()
    section = document.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2.0)
    section.top_margin = Cm(2.2)
    section.bottom_margin = Cm(2.2)
    title = document.add_paragraph()
    run = title.add_run("Compte rendu Vispa Word")
    run.bold = True
    run.font.size = Pt(18)
    run.font.name = "Calibri"
    body = document.add_paragraph("Ceci est un document d'exemple pour vérifier l'ouverture.")
    body.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    document.save(str(path))


class RoundTripTests(unittest.TestCase):
    def test_layout_survives_save(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "sample.docx"
            target = Path(folder) / "saved.docx"
            _make_sample(source)
            before = section_snapshot(source)
            model = load_docx(source)
            model.paragraphs[1].runs[0].text = "Texte modifié."
            save_docx(model, target)
            after = section_snapshot(target)
            self.assertEqual(before["page_width"], after["page_width"])
            self.assertEqual(before["page_height"], after["page_height"])
            self.assertEqual(before["left_margin"], after["left_margin"])
            self.assertEqual(before["right_margin"], after["right_margin"])
            reloaded = load_docx(target)
            self.assertIn("Texte modifié.", reloaded.plain_text())

    def test_columns_survive_save(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "sample.docx"
            target = Path(folder) / "saved.docx"
            _make_sample(source)
            model = load_docx(source)
            model.layout.column_count = 2
            model.layout.column_widths_emu = [3_200_000, 2_800_000]
            save_docx(model, target)
            reloaded = load_docx(target)
            self.assertEqual(reloaded.layout.column_count, 2)
            self.assertEqual(len(reloaded.layout.column_widths_emu), 2)

    def test_french_spellcheck_offline(self) -> None:
        service = LanguageService(language_root=language_root())
        self.assertTrue(service.load_locale("fr-FR"))
        issues = service.check_text("Bonjour le monde. Ceci est une fote.", locale="fr-FR")
        words = {issue.word for issue in issues}
        self.assertIn("fote", words)
        suggestions = service.suggest("fote", locale="fr-FR")
        self.assertTrue(any(item.lower() == "faute" for item in suggestions) or len(suggestions) > 0)


if __name__ == "__main__":
    unittest.main()
