"""Convert between the Word document model and a Qt text document."""

from __future__ import annotations

from PySide6 import QtCore, QtGui

from vispa_word.document import (
    ALIGN_CENTER,
    ALIGN_JUSTIFY,
    ALIGN_LEFT,
    ALIGN_RIGHT,
    Paragraph,
    TextRun,
    WordDocument,
)


_ALIGN_TO_QT = {
    ALIGN_LEFT: QtCore.Qt.AlignmentFlag.AlignLeft,
    ALIGN_CENTER: QtCore.Qt.AlignmentFlag.AlignHCenter,
    ALIGN_RIGHT: QtCore.Qt.AlignmentFlag.AlignRight,
    ALIGN_JUSTIFY: QtCore.Qt.AlignmentFlag.AlignJustify,
}

_QT_TO_ALIGN = {
    QtCore.Qt.AlignmentFlag.AlignLeft: ALIGN_LEFT,
    QtCore.Qt.AlignmentFlag.AlignLeading: ALIGN_LEFT,
    QtCore.Qt.AlignmentFlag.AlignHCenter: ALIGN_CENTER,
    QtCore.Qt.AlignmentFlag.AlignCenter: ALIGN_CENTER,
    QtCore.Qt.AlignmentFlag.AlignRight: ALIGN_RIGHT,
    QtCore.Qt.AlignmentFlag.AlignTrailing: ALIGN_RIGHT,
    QtCore.Qt.AlignmentFlag.AlignJustify: ALIGN_JUSTIFY,
}


def alignment_from_qt(alignment: QtCore.Qt.AlignmentFlag) -> str:
    horizontal = alignment & QtCore.Qt.AlignmentFlag.AlignHorizontal_Mask
    return _QT_TO_ALIGN.get(horizontal, ALIGN_LEFT)


def load_into_editor(editor, model: WordDocument) -> None:
    document = editor.document()
    document.clear()
    cursor = QtGui.QTextCursor(document)
    first = True
    for paragraph in model.paragraphs:
        if not first:
            cursor.insertBlock()
        first = False
        block_format = cursor.blockFormat()
        block_format.setAlignment(_ALIGN_TO_QT.get(paragraph.alignment, QtCore.Qt.AlignmentFlag.AlignLeft))
        cursor.setBlockFormat(block_format)
        runs = paragraph.runs or [TextRun(text="")]
        for run in runs:
            fmt = QtGui.QTextCharFormat()
            font = QtGui.QFont(run.font_name or "Calibri")
            font.setPointSizeF(float(run.font_size_pt or 11.0))
            font.setBold(run.bold)
            font.setItalic(run.italic)
            font.setUnderline(run.underline)
            fmt.setFont(font)
            # Keep a Word line break inside the same editor paragraph.
            cursor.insertText((run.text or "").replace("\n", "\u2028"), fmt)
    editor.setTextCursor(QtGui.QTextCursor(document))
    if hasattr(editor, "document") and hasattr(editor.document(), "clearUndoRedoStacks"):
        editor.document().clearUndoRedoStacks()
    if hasattr(editor, "_relayout"):
        editor._relayout()


def model_from_editor(editor, previous: WordDocument) -> WordDocument:
    document = editor.document()
    paragraphs: list[Paragraph] = []
    block = document.begin()
    index = 0
    while block.isValid():
        runs: list[TextRun] = []
        iterator = block.begin()
        while not iterator.atEnd():
            fragment = iterator.fragment()
            if fragment.isValid():
                fmt = fragment.charFormat()
                font = fmt.font()
                runs.append(
                    TextRun(
                        text=fragment.text().replace("\u2028", "\n").replace("\u2029", "\n"),
                        bold=font.bold(),
                        italic=font.italic(),
                        underline=font.underline(),
                        font_name=font.family() or "Calibri",
                        font_size_pt=float(font.pointSizeF() if font.pointSizeF() > 0 else 11.0),
                    )
                )
            iterator += 1
        if not runs:
            runs = [TextRun(text="")]
        paragraphs.append(
            Paragraph(
                runs=runs,
                alignment=alignment_from_qt(block.blockFormat().alignment()),
                source_index=index,
            )
        )
        index += 1
        block = block.next()
    if not paragraphs:
        paragraphs = [Paragraph(runs=[TextRun(text="")])]
    previous.paragraphs = paragraphs
    return previous
