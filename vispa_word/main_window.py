"""Fenêtre principale de Vispa Word."""

from __future__ import annotations

from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets

from vispa_word.document import (
    ALIGN_CENTER,
    ALIGN_JUSTIFY,
    ALIGN_LEFT,
    ALIGN_RIGHT,
    WordDocument,
    load_docx,
    new_document,
    save_docx,
)
from vispa_word.document_editor import DocumentEditor
from vispa_word.editor_bridge import load_into_editor, model_from_editor
from vispa_word.language import LanguageService, VocabularyContext, normalize_locale
from vispa_word.paths import icon_path, language_root
from vispa_word.pdf_export import export_pdf
from vispa_word.window_chrome import WindowChromeMixin
from vispa_word.windows_assoc import register_docx_handler


LIGHT_QSS = """
QMainWindow, QWidget#Root {
    background: #d3dae3;
    color: #1f1f1f;
    font-family: "Segoe UI", "Calibri", sans-serif;
    font-size: 13px;
}
QFrame#titlebar {
    background: #1d3947;
    border-bottom: 1px solid #3c5b6b;
}
QFrame#titlebar QLabel#caption {
    color: #d5e2e8;
    font-family: "Segoe UI", sans-serif;
    font-size: 13px;
}
QFrame#titlebar QPushButton {
    background: transparent;
    color: #d5e2e8;
    border: none;
    font-size: 13px;
}
QFrame#titlebar QPushButton:hover { background: #31565d; }
QFrame#titlebar QPushButton#closeButton:hover { background: transparent; }
QMenuBar {
    background: #0e232c;
    color: #e8f2f5;
    border-bottom: 1px solid #3a6a7a;
    padding: 2px 6px;
}
QMenuBar::item { background: transparent; padding: 4px 8px; }
QMenuBar::item:selected { background: #175460; }
QMenu {
    background: #102631;
    color: #e8f2f5;
    border: 1px solid #3a6a7a;
    padding: 4px;
}
QMenu::item { padding: 6px 24px; border-radius: 4px; }
QMenu::item:selected { background: #175460; color: #e8f2f5; }
QToolBar {
    background: #0e232c;
    border: none;
    border-bottom: 1px solid #3a6a7a;
    spacing: 4px;
    padding: 6px 8px;
}
QToolButton {
    background: #17323e;
    border: 1px solid #3a6a7a;
    border-radius: 4px;
    padding: 5px 10px;
    color: #e8f2f5;
}
QToolButton:hover { background: #20525c; border-color: #2fd0c0; }
QToolButton:pressed, QToolButton:checked {
    background: #175460;
    border-color: #2fd0c0;
}
QComboBox, QSpinBox {
    background: #17323e;
    color: #e8f2f5;
    border: 1px solid #3a6a7a;
    border-radius: 4px;
    padding: 3px 6px;
    min-height: 24px;
}
QComboBox QAbstractItemView {
    background: #102631;
    color: #e8f2f5;
    selection-background-color: #175460;
    border: 1px solid #3a6a7a;
}
QStatusBar {
    background: #0e232c;
    color: #a3bcc5;
    border-top: 1px solid #3a6a7a;
}
QWidget#PageEditor {
    background: #d3dae3;
    color: #1a1a1a;
}
QScrollArea#Canvas {
    background: #d3dae3;
    border: none;
}
QToolTip {
    background: #f4f1e6;
    color: #1f1f1f;
    border: 1px solid #c8c2a8;
    padding: 4px 8px;
}
QDialog, QMessageBox {
    background: #e6eaef;
    color: #1f1f1f;
}
"""


class SpellDialog(QtWidgets.QDialog):
    def __init__(self, parent, editor, service: LanguageService, locale: str) -> None:
        super().__init__(parent)
        self.setWindowTitle("Orthographe")
        self.editor = editor
        self.service = service
        self.locale = locale
        self.ignored: set[str] = set()
        self.issues = []
        self.index = 0

        layout = QtWidgets.QVBoxLayout(self)
        self.word_label = QtWidgets.QLabel()
        self.word_label.setWordWrap(True)
        layout.addWidget(self.word_label)
        self.suggestions = QtWidgets.QListWidget()
        layout.addWidget(self.suggestions)
        buttons = QtWidgets.QHBoxLayout()
        self.replace_btn = QtWidgets.QPushButton("Remplacer")
        self.ignore_btn = QtWidgets.QPushButton("Ignorer")
        self.close_btn = QtWidgets.QPushButton("Fermer")
        buttons.addWidget(self.replace_btn)
        buttons.addWidget(self.ignore_btn)
        buttons.addWidget(self.close_btn)
        layout.addLayout(buttons)
        self.replace_btn.clicked.connect(self._replace)
        self.ignore_btn.clicked.connect(self._ignore)
        self.close_btn.clicked.connect(self.accept)
        self.suggestions.itemDoubleClicked.connect(lambda *_: self._replace())
        self.resize(420, 280)
        self._scan()
        self._show_current()

    def _scan(self) -> None:
        text = self.editor.toPlainText()
        vocab = VocabularyContext(ignored_words=frozenset(self.ignored))
        self.issues = list(
            self.service.check_text(text, locale=self.locale, vocabulary=vocab, suggestion_limit=8)
        )
        self.index = 0

    def _show_current(self) -> None:
        if self.index >= len(self.issues):
            self.word_label.setText("Aucune autre faute détectée.")
            self.suggestions.clear()
            self.replace_btn.setEnabled(False)
            self.ignore_btn.setEnabled(False)
            return
        issue = self.issues[self.index]
        self.word_label.setText(f"Mot inconnu : <b>{issue.word}</b>")
        self.suggestions.clear()
        for suggestion in issue.suggestions:
            self.suggestions.addItem(suggestion)
        if self.suggestions.count():
            self.suggestions.setCurrentRow(0)
        self.replace_btn.setEnabled(True)
        self.ignore_btn.setEnabled(True)
        self._highlight(issue.start, issue.length)

    def _highlight(self, start: int, length: int) -> None:
        cursor = self.editor.textCursor()
        cursor.setPosition(start)
        cursor.setPosition(start + length, QtGui.QTextCursor.MoveMode.KeepAnchor)
        self.editor.setTextCursor(cursor)

    def _replace(self) -> None:
        if self.index >= len(self.issues):
            return
        item = self.suggestions.currentItem()
        if item is None:
            return
        issue = self.issues[self.index]
        cursor = self.editor.textCursor()
        cursor.setPosition(issue.start)
        cursor.setPosition(issue.start + issue.length, QtGui.QTextCursor.MoveMode.KeepAnchor)
        cursor.insertText(item.text())
        self._scan()
        self._show_current()

    def _ignore(self) -> None:
        if self.index >= len(self.issues):
            return
        self.ignored.add(self.issues[self.index].word)
        self.index += 1
        if self.index >= len(self.issues):
            self._scan()
        self._show_current()


class MainWindow(WindowChromeMixin, QtWidgets.QMainWindow):
    def __init__(self, open_path: str | None = None) -> None:
        super().__init__()
        self.setWindowTitle("Vispa Word")
        icon = icon_path()
        if icon.is_file():
            self.setWindowIcon(QtGui.QIcon(str(icon)))
        self.resize(1100, 700)
        self.model: WordDocument = new_document()
        self.current_path: Path | None = None
        self.dirty = False
        self.locale = "fr-FR"
        self.language = LanguageService(language_root=language_root())
        self.language.load_locale(self.locale)

        root = QtWidgets.QWidget()
        root.setObjectName("Root")
        self.setCentralWidget(root)
        layout = QtWidgets.QVBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.install_titlebar()
        layout.addWidget(self.titlebar)

        self._build_menu()
        layout.addWidget(self.menuBar())
        self._build_toolbar()
        layout.addWidget(self.toolbar)
        layout.addWidget(self.format_toolbar)

        canvas = QtWidgets.QScrollArea()
        canvas.setObjectName("Canvas")
        canvas.setWidgetResizable(True)
        page_wrap = QtWidgets.QWidget()
        page_wrap.setObjectName("PageWrap")
        page_wrap.setStyleSheet("background: #d3dae3;")
        page_layout = QtWidgets.QVBoxLayout(page_wrap)
        page_layout.setContentsMargins(24, 16, 24, 16)
        self.editor = DocumentEditor()
        self.editor.set_layout_model(self.model.layout)
        page_layout.addWidget(self.editor, 1, QtCore.Qt.AlignmentFlag.AlignHCenter)
        canvas.setWidget(page_wrap)
        layout.addWidget(canvas, 1)
        layout.addWidget(self.statusBar())

        self.status = self.statusBar()
        self.status.showMessage("Prêt")
        self.editor.textChanged.connect(self._mark_dirty)
        self.editor.cursorPositionChanged.connect(self._sync_toolbar)
        self.editor.currentCharFormatChanged.connect(lambda *_: self._sync_toolbar())

        load_into_editor(self.editor, self.model)
        self._sync_toolbar()
        self._lock_toolbar_sizes()
        if open_path:
            self.open_file(open_path)

    def _build_menu(self) -> None:
        menu = self.menuBar()
        fichier = menu.addMenu("&Fichier")
        fichier.addAction(self._action("Nouveau", "Créer un document vide", self.new_file, "Ctrl+N"))
        fichier.addAction(self._action("Ouvrir…", "Ouvrir un fichier .docx", self.open_dialog, "Ctrl+O"))
        fichier.addAction(self._action("Enregistrer", "Enregistrer le document .docx", self.save_file, "Ctrl+S"))
        fichier.addAction(
            self._action("Enregistrer sous…", "Enregistrer sous un nouveau nom .docx", self.save_file_as, "Ctrl+Shift+S")
        )
        fichier.addAction(self._action("Exporter en PDF…", "Exporter le document au format PDF", self.export_pdf_dialog))
        fichier.addSeparator()
        fichier.addAction(
            self._action(
                "Associer les fichiers .docx",
                "Ouvrir les fichiers .docx avec Vispa Word pour cet utilisateur Windows",
                self.associate_docx,
            )
        )
        fichier.addSeparator()
        fichier.addAction(self._action("Quitter", "Fermer Vispa Word", self.close, "Alt+F4"))

        edition = menu.addMenu("&Édition")
        edition.addAction(self._action("Annuler", "Annuler la dernière modification", self.editor_undo, "Ctrl+Z"))
        edition.addAction(self._action("Rétablir", "Rétablir la modification annulée", self.editor_redo, "Ctrl+Y"))

        format_menu = menu.addMenu("&Format")
        format_menu.addAction(self._action("Gras", "Mettre le texte en gras", self.toggle_bold, "Ctrl+B"))
        format_menu.addAction(self._action("Italique", "Mettre le texte en italique", self.toggle_italic, "Ctrl+I"))
        format_menu.addAction(self._action("Souligné", "Souligner le texte", self.toggle_underline, "Ctrl+U"))

        outils = menu.addMenu("&Outils")
        outils.addAction(self._action("Orthographe…", "Vérifier l'orthographe hors ligne", self.run_spellcheck, "F7"))
        outils.addAction(self._action("Langue : français", "Utiliser le dictionnaire français VISPA", lambda: self.set_locale("fr-FR")))
        outils.addAction(self._action("Langue : anglais (R.-U.)", "Utiliser le dictionnaire anglais VISPA", lambda: self.set_locale("en-GB")))

    def _action(self, text, tip, slot, shortcut=None):
        action = QtGui.QAction(text, self)
        action.setToolTip(tip)
        action.setStatusTip(tip)
        if shortcut:
            action.setShortcut(shortcut)
        action.triggered.connect(slot)
        return action

    def _tool_button(self, text, tip, slot, checkable=False) -> QtWidgets.QToolButton:
        button = QtWidgets.QToolButton()
        button.setText(text)
        button.setToolTip(tip)
        button.setStatusTip(tip)
        button.setCheckable(checkable)
        button.setToolButtonStyle(QtCore.Qt.ToolButtonStyle.ToolButtonTextOnly)
        button.setSizePolicy(QtWidgets.QSizePolicy.Policy.Minimum, QtWidgets.QSizePolicy.Policy.Fixed)
        metrics = button.fontMetrics()
        button.setMinimumWidth(max(metrics.horizontalAdvance(text) + 28, button.sizeHint().width()))
        button.clicked.connect(slot)
        return button

    def _build_toolbar(self) -> None:
        self.toolbar = QtWidgets.QToolBar("Outils")
        self.toolbar.setMovable(False)
        self.toolbar.setIconSize(QtCore.QSize(16, 16))
        self.toolbar.setToolButtonStyle(QtCore.Qt.ToolButtonStyle.ToolButtonTextOnly)

        self.btn_new = self._tool_button("Nouveau", "Créer un document vide", self.new_file)
        self.btn_open = self._tool_button("Ouvrir", "Ouvrir un fichier .docx", self.open_dialog)
        self.btn_save = self._tool_button("Enregistrer", "Enregistrer le document .docx", self.save_file)
        self.btn_pdf = self._tool_button("PDF", "Exporter le document au format PDF", self.export_pdf_dialog)
        for button in (self.btn_new, self.btn_open, self.btn_save, self.btn_pdf):
            self.toolbar.addWidget(button)
        self.toolbar.addSeparator()

        self.font_combo = QtWidgets.QFontComboBox()
        self.font_combo.setToolTip("Choisir la police du texte sélectionné")
        self.font_combo.setMinimumWidth(150)
        self.font_combo.currentFontChanged.connect(self._apply_font)
        self.toolbar.addWidget(self.font_combo)

        self.size_combo = QtWidgets.QComboBox()
        self.size_combo.setToolTip("Choisir la taille du texte sélectionné")
        self.size_combo.setMinimumWidth(64)
        self.size_combo.setEditable(True)
        for size in (8, 9, 10, 11, 12, 14, 16, 18, 20, 24, 28, 36, 48):
            self.size_combo.addItem(str(size))
        self.size_combo.setCurrentText("11")
        self.size_combo.currentTextChanged.connect(self._apply_size)
        self.toolbar.addWidget(self.size_combo)
        self.toolbar.addSeparator()
        self.btn_spell = self._tool_button("Ortho.", "Vérifier l'orthographe hors ligne, avec suggestions", self.run_spellcheck)
        self.toolbar.addWidget(self.btn_spell)

        self.format_toolbar = QtWidgets.QToolBar("Mise en forme")
        self.format_toolbar.setMovable(False)
        self.format_toolbar.setToolButtonStyle(QtCore.Qt.ToolButtonStyle.ToolButtonTextOnly)

        self.btn_bold = self._tool_button("G", "Gras", self.toggle_bold, True)
        self.btn_italic = self._tool_button("I", "Italique", self.toggle_italic, True)
        self.btn_underline = self._tool_button("S", "Souligné", self.toggle_underline, True)
        font = self.btn_bold.font()
        font.setBold(True)
        self.btn_bold.setFont(font)
        italic = self.btn_italic.font()
        italic.setItalic(True)
        self.btn_italic.setFont(italic)
        under = self.btn_underline.font()
        under.setUnderline(True)
        self.btn_underline.setFont(under)
        for button in (self.btn_bold, self.btn_italic, self.btn_underline):
            self.format_toolbar.addWidget(button)
        self.format_toolbar.addSeparator()

        self.align_combo = QtWidgets.QComboBox()
        self.align_combo.setToolTip("Aligner le paragraphe")
        self.align_combo.addItem("Gauche", ALIGN_LEFT)
        self.align_combo.addItem("Centrer", ALIGN_CENTER)
        self.align_combo.addItem("Droite", ALIGN_RIGHT)
        self.align_combo.addItem("Justifier", ALIGN_JUSTIFY)
        self.align_combo.currentIndexChanged.connect(self._apply_alignment_choice)
        self.format_toolbar.addWidget(self.align_combo)
        self.format_toolbar.addSeparator()

        self.columns_combo = QtWidgets.QComboBox()
        self.columns_combo.setToolTip("Nombre de colonnes du document")
        self.columns_combo.addItem("1 colonne", 1)
        self.columns_combo.addItem("2 colonnes", 2)
        self.columns_combo.addItem("3 colonnes", 3)
        self.columns_combo.currentIndexChanged.connect(self._apply_columns_choice)
        self.format_toolbar.addWidget(self.columns_combo)

        self.btn_bullet = self._tool_button("Puces", "Liste à puces", self.toggle_bullets)
        self.btn_number = self._tool_button("Numéros", "Liste numérotée", self.toggle_numbers)
        self.format_toolbar.addWidget(self.btn_bullet)
        self.format_toolbar.addWidget(self.btn_number)

    def _lock_toolbar_sizes(self) -> None:
        buttons = self.toolbar.findChildren(QtWidgets.QToolButton) + self.format_toolbar.findChildren(QtWidgets.QToolButton)
        for button in buttons:
            text = button.text()
            if not text:
                continue
            button.ensurePolished()
            width = max(button.sizeHint().width(), button.fontMetrics().horizontalAdvance(text) + 28)
            button.setMinimumWidth(width)
            button.setMaximumWidth(16777215)
        self.font_combo.setMinimumWidth(150)
        self.size_combo.setMinimumWidth(64)

    def editor_undo(self) -> None:
        self.editor.undo()

    def editor_redo(self) -> None:
        self.editor.redo()

    def _mark_dirty(self) -> None:
        self.dirty = True
        name = self.current_path.name if self.current_path else "Sans titre"
        self.setWindowTitle(f"Vispa Word — {name} *")
        if self.titlebar:
            self.titlebar.set_caption(f"Vispa Word — {name}")

    def _sync_toolbar(self) -> None:
        fmt = self.editor.currentCharFormat()
        font = fmt.font()
        self.btn_bold.setChecked(font.bold())
        self.btn_italic.setChecked(font.italic())
        self.btn_underline.setChecked(font.underline())
        self.font_combo.blockSignals(True)
        self.font_combo.setCurrentFont(font)
        self.font_combo.blockSignals(False)
        size = font.pointSizeF() if font.pointSizeF() > 0 else 11
        self.size_combo.blockSignals(True)
        self.size_combo.setCurrentText(str(int(size) if size == int(size) else size))
        self.size_combo.blockSignals(False)
        align = self.editor.alignment()
        mapping = {
            QtCore.Qt.AlignmentFlag.AlignLeft: ALIGN_LEFT,
            QtCore.Qt.AlignmentFlag.AlignLeading: ALIGN_LEFT,
            QtCore.Qt.AlignmentFlag.AlignHCenter: ALIGN_CENTER,
            QtCore.Qt.AlignmentFlag.AlignCenter: ALIGN_CENTER,
            QtCore.Qt.AlignmentFlag.AlignRight: ALIGN_RIGHT,
            QtCore.Qt.AlignmentFlag.AlignTrailing: ALIGN_RIGHT,
            QtCore.Qt.AlignmentFlag.AlignJustify: ALIGN_JUSTIFY,
        }
        chosen = mapping.get(align & QtCore.Qt.AlignmentFlag.AlignHorizontal_Mask, ALIGN_LEFT)
        index = self.align_combo.findData(chosen)
        self.align_combo.blockSignals(True)
        self.align_combo.setCurrentIndex(max(0, index))
        self.align_combo.blockSignals(False)
        col_index = self.columns_combo.findData(max(1, self.model.layout.column_count))
        self.columns_combo.blockSignals(True)
        self.columns_combo.setCurrentIndex(max(0, col_index))
        self.columns_combo.blockSignals(False)

    def _merge_format(self, fmt: QtGui.QTextCharFormat) -> None:
        cursor = self.editor.textCursor()
        if not cursor.hasSelection():
            cursor.select(QtGui.QTextCursor.SelectionType.WordUnderCursor)
        cursor.mergeCharFormat(fmt)
        self.editor.mergeCurrentCharFormat(fmt)

    def toggle_bold(self) -> None:
        fmt = QtGui.QTextCharFormat()
        fmt.setFontWeight(
            QtGui.QFont.Weight.Normal if self.editor.fontWeight() > QtGui.QFont.Weight.Normal else QtGui.QFont.Weight.Bold
        )
        self._merge_format(fmt)

    def toggle_italic(self) -> None:
        fmt = QtGui.QTextCharFormat()
        fmt.setFontItalic(not self.editor.fontItalic())
        self._merge_format(fmt)

    def toggle_underline(self) -> None:
        fmt = QtGui.QTextCharFormat()
        fmt.setFontUnderline(not self.editor.fontUnderline())
        self._merge_format(fmt)

    def _apply_font(self, font: QtGui.QFont) -> None:
        fmt = QtGui.QTextCharFormat()
        fmt.setFontFamily(font.family())
        self._merge_format(fmt)

    def _apply_size(self, text: str) -> None:
        try:
            size = float(text.replace(",", "."))
        except ValueError:
            return
        if size <= 0:
            return
        fmt = QtGui.QTextCharFormat()
        fmt.setFontPointSize(size)
        self._merge_format(fmt)

    def set_alignment(self, alignment: str) -> None:
        mapping = {
            ALIGN_LEFT: QtCore.Qt.AlignmentFlag.AlignLeft,
            ALIGN_CENTER: QtCore.Qt.AlignmentFlag.AlignHCenter,
            ALIGN_RIGHT: QtCore.Qt.AlignmentFlag.AlignRight,
            ALIGN_JUSTIFY: QtCore.Qt.AlignmentFlag.AlignJustify,
        }
        self.editor.setAlignment(mapping[alignment])
        self._sync_toolbar()
        self._mark_dirty()

    def _apply_alignment_choice(self) -> None:
        alignment = self.align_combo.currentData()
        if alignment:
            self.set_alignment(alignment)

    def _apply_columns_choice(self) -> None:
        count = int(self.columns_combo.currentData() or 1)
        self.model.layout.column_count = count
        self.model.layout.column_widths_emu = []
        self.editor.set_layout_model(self.model.layout)
        self._mark_dirty()
        self.status.showMessage(f"{count} colonne{'s' if count > 1 else ''}")

    def toggle_bullets(self) -> None:
        self._toggle_list(QtGui.QTextListFormat.Style.ListDisc)

    def toggle_numbers(self) -> None:
        self._toggle_list(QtGui.QTextListFormat.Style.ListDecimal)

    def _toggle_list(self, style) -> None:
        cursor = self.editor.textCursor()
        current = cursor.currentList()
        if current and current.format().style() == style:
            block = cursor.blockFormat()
            block.setIndent(0)
            cursor.setBlockFormat(block)
            current.remove(cursor.block())
        else:
            fmt = QtGui.QTextListFormat()
            fmt.setStyle(style)
            cursor.createList(fmt)
        self.editor.setTextCursor(cursor)
        self._mark_dirty()

    def set_locale(self, locale: str) -> None:
        self.locale = normalize_locale(locale)
        ok = self.language.load_locale(self.locale)
        self.status.showMessage("Dictionnaire chargé" if ok else "Dictionnaire indisponible")

    def run_spellcheck(self) -> None:
        if not self.language.is_available(self.locale):
            QtWidgets.QMessageBox.warning(self, "Orthographe", "Le dictionnaire hors ligne n'a pas pu être chargé.")
            return
        dialog = SpellDialog(self, self.editor, self.language, self.locale)
        dialog.exec()

    def _confirm_discard(self) -> bool:
        if not self.dirty:
            return True
        answer = QtWidgets.QMessageBox.question(
            self,
            "Vispa Word",
            "Le document a été modifié. Enregistrer avant de continuer ?",
            QtWidgets.QMessageBox.StandardButton.Save
            | QtWidgets.QMessageBox.StandardButton.Discard
            | QtWidgets.QMessageBox.StandardButton.Cancel,
        )
        if answer == QtWidgets.QMessageBox.StandardButton.Cancel:
            return False
        if answer == QtWidgets.QMessageBox.StandardButton.Save:
            return self.save_file()
        return True

    def new_file(self) -> None:
        if not self._confirm_discard():
            return
        self.model = new_document()
        self.current_path = None
        self.editor.set_layout_model(self.model.layout)
        load_into_editor(self.editor, self.model)
        self.dirty = False
        self.setWindowTitle("Vispa Word — Sans titre")
        if self.titlebar:
            self.titlebar.set_caption("Vispa Word — Sans titre")
        self.status.showMessage("Nouveau document")

    def open_dialog(self) -> None:
        if not self._confirm_discard():
            return
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "Ouvrir un document", "", "Documents Word (*.docx)"
        )
        if path:
            self.open_file(path)

    def open_file(self, path: str) -> None:
        file_path = Path(path)
        try:
            self.model = load_docx(file_path)
        except Exception as exc:
            QtWidgets.QMessageBox.critical(self, "Ouverture impossible", str(exc))
            return
        self.current_path = file_path
        self.editor.set_layout_model(self.model.layout)
        load_into_editor(self.editor, self.model)
        self.dirty = False
        self.setWindowTitle(f"Vispa Word — {file_path.name}")
        if self.titlebar:
            self.titlebar.set_caption(f"Vispa Word — {file_path.name}")
        self.status.showMessage(f"Ouvert : {file_path}")

    def save_file(self) -> bool:
        if self.current_path is None:
            return self.save_file_as()
        return self._write_docx(self.current_path)

    def save_file_as(self) -> bool:
        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "Enregistrer sous", "document.docx", "Documents Word (*.docx)"
        )
        if not path:
            return False
        if not path.lower().endswith(".docx"):
            path += ".docx"
        return self._write_docx(Path(path))

    def _write_docx(self, path: Path) -> bool:
        try:
            model_from_editor(self.editor, self.model)
            save_docx(self.model, path)
        except Exception as exc:
            QtWidgets.QMessageBox.critical(self, "Enregistrement impossible", str(exc))
            return False
        self.current_path = path
        self.dirty = False
        self.setWindowTitle(f"Vispa Word — {path.name}")
        if self.titlebar:
            self.titlebar.set_caption(f"Vispa Word — {path.name}")
        self.status.showMessage(f"Enregistré : {path}")
        return True

    def export_pdf_dialog(self) -> None:
        suggested = "document.pdf"
        if self.current_path:
            suggested = str(self.current_path.with_suffix(".pdf"))
        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "Exporter en PDF", suggested, "PDF (*.pdf)"
        )
        if path:
            self.export_pdf_to(path)

    def export_pdf_to(self, path: str) -> bool:
        try:
            model_from_editor(self.editor, self.model)
            export_pdf(self.editor, self.model, path)
        except Exception as exc:
            QtWidgets.QMessageBox.critical(self, "Export PDF impossible", str(exc))
            return False
        self.status.showMessage(f"PDF exporté : {path}")
        return True

    def associate_docx(self) -> None:
        try:
            command = register_docx_handler()
        except Exception as exc:
            QtWidgets.QMessageBox.critical(self, "Association impossible", str(exc))
            return
        QtWidgets.QMessageBox.information(
            self,
            "Fichiers .docx",
            "Vispa Word est maintenant proposé pour ouvrir les fichiers .docx de cet utilisateur.\n\n"
            f"Commande : {command}\n\n"
            "Sous Windows 10/11, confirmez éventuellement le choix dans Paramètres > Applications par défaut.",
        )

    def showEvent(self, event: QtGui.QShowEvent) -> None:
        super().showEvent(event)
        self._lock_toolbar_sizes()

    def closeEvent(self, event: QtGui.QCloseEvent) -> None:
        if self._confirm_discard():
            event.accept()
        else:
            event.ignore()
