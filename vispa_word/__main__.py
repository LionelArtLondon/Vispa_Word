"""Point d'entrée de Vispa Word."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from vispa_word.paths import project_root


def _ensure_path() -> None:
    root = str(project_root())
    if root not in sys.path:
        sys.path.insert(0, root)


def _apply_windows_app_id() -> None:
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Vispa.Word")
    except Exception:
        pass


def _apply_app_icon(app) -> None:
    from PySide6 import QtGui

    from vispa_word.paths import icon_path

    path = icon_path()
    if path.is_file():
        app.setWindowIcon(QtGui.QIcon(str(path)))


def run_gui(open_path: str | None) -> int:
    from PySide6 import QtWidgets

    from vispa_word.main_window import LIGHT_QSS, MainWindow

    _apply_windows_app_id()
    app = QtWidgets.QApplication(sys.argv)
    app.setApplicationName("Vispa Word")
    app.setStyle("Fusion")
    app.setStyleSheet(LIGHT_QSS)
    _apply_app_icon(app)
    window = MainWindow(open_path=open_path)
    window.show()
    return app.exec()


def run_headless(args: argparse.Namespace) -> int:
    from PySide6 import QtWidgets

    from vispa_word.document import ALIGN_CENTER, load_docx, save_docx
    from vispa_word.editor_bridge import load_into_editor, model_from_editor
    from vispa_word.language import LanguageService
    from vispa_word.main_window import LIGHT_QSS, MainWindow
    from vispa_word.paths import language_root
    from vispa_word.pdf_export import export_pdf

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(LIGHT_QSS)
    _apply_app_icon(app)

    window = MainWindow(open_path=args.open)
    if args.align:
        window.set_alignment(args.align)
    if args.append:
        cursor = window.editor.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        cursor.insertText(args.append)
        window.editor.setTextCursor(cursor)
    model_from_editor(window.editor, window.model)

    if args.spellcheck:
        service = LanguageService(language_root=language_root())
        issues = service.check_text(window.editor.toPlainText(), locale=args.locale, suggestion_limit=5)
        print(f"spellcheck_issues={len(issues)}")
        for issue in issues:
            print(f"  {issue.word} -> {', '.join(issue.suggestions)}")

    if args.save:
        save_docx(window.model, args.save)
        print(f"saved_docx={Path(args.save).resolve()} size={Path(args.save).stat().st_size}")
    if args.export_pdf:
        export_pdf(window.editor, window.model, args.export_pdf)
        print(f"exported_pdf={Path(args.export_pdf).resolve()} size={Path(args.export_pdf).stat().st_size}")
    window.dirty = False
    window.close()
    return 0


def main(argv: list[str] | None = None) -> int:
    _ensure_path()
    parser = argparse.ArgumentParser(description="Vispa Word")
    parser.add_argument("document", nargs="?", help="Fichier .docx à ouvrir")
    parser.add_argument("--open", dest="open", help="Fichier .docx à ouvrir")
    parser.add_argument("--save", help="Enregistrer le document .docx")
    parser.add_argument("--export-pdf", dest="export_pdf", help="Exporter en PDF")
    parser.add_argument("--align", choices=["left", "center", "right", "justify"])
    parser.add_argument("--append", help="Ajouter du texte à la fin")
    parser.add_argument("--spellcheck", action="store_true")
    parser.add_argument("--locale", default="fr-FR")
    parser.add_argument("--headless", action="store_true", help="Exécuter sans interaction")
    args = parser.parse_args(argv)

    open_path = args.open or args.document
    if args.headless or args.save or args.export_pdf or args.spellcheck:
        args.open = open_path
        return run_headless(args)
    return run_gui(open_path)


if __name__ == "__main__":
    raise SystemExit(main())
