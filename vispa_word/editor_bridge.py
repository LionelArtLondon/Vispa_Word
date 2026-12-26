"""Convert between the Word document model and a Qt text document."""

from __future__ import annotations

from PySide6 import QtCore, QtGui

from vispa_word.document import (
    ALIGN_CENTER,
    ALIGN_JUSTIFY,
    ALIGN_LEFT,
    ALIGN_RIGHT,
    Paragraph,
    Table,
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

BORDER_TOP_PROPERTY = int(QtGui.QTextFormat.Property.UserProperty) + 1
BORDER_BOTTOM_PROPERTY = int(QtGui.QTextFormat.Property.UserProperty) + 2


def alignment_from_qt(alignment: QtCore.Qt.AlignmentFlag) -> str:
    horizontal = alignment & QtCore.Qt.AlignmentFlag.AlignHorizontal_Mask
    return _QT_TO_ALIGN.get(horizontal, ALIGN_LEFT)


def _apply_paragraph(cursor: QtGui.QTextCursor, paragraph: Paragraph) -> None:
    block_format = cursor.blockFormat()
    block_format.setAlignment(_ALIGN_TO_QT.get(paragraph.alignment, QtCore.Qt.AlignmentFlag.AlignLeft))
    block_format.setProperty(BORDER_TOP_PROPERTY, bool(paragraph.border_top))
    block_format.setProperty(BORDER_BOTTOM_PROPERTY, bool(paragraph.border_bottom))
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
        cursor.insertText((run.text or "").replace("\n", "\u2028"), fmt)


def _insert_table(cursor: QtGui.QTextCursor, table: Table) -> QtGui.QTextCursor:
    row_count = max(1, len(table.rows))
    column_count = max((len(row.cells) for row in table.rows), default=1)
    table_format = QtGui.QTextTableFormat()
    table_format.setBorder(0)
    table_format.setCellPadding(6)
    table_format.setCellSpacing(0)
    table_format.setBorderStyle(QtGui.QTextFrameFormat.BorderStyle.BorderStyle_None)
    widths = list(table.column_widths_emu or [])
    if len(widths) != column_count:
        widths = []
        for row in table.rows:
            if len(row.cells) == column_count and all(cell.width_emu for cell in row.cells):
                widths = [int(cell.width_emu or 0) for cell in row.cells]
                break
    if len(widths) == column_count and sum(widths) > 0:
        constraints = [
            QtGui.QTextLength(QtGui.QTextLength.Type.PercentageLength, 100.0 * width / sum(widths))
            for width in widths
        ]
        table_format.setColumnWidthConstraints(constraints)
    elif column_count == 2:
        table_format.setColumnWidthConstraints(
            [
                QtGui.QTextLength(QtGui.QTextLength.Type.PercentageLength, 28),
                QtGui.QTextLength(QtGui.QTextLength.Type.PercentageLength, 72),
            ]
        )
    cursor.movePosition(QtGui.QTextCursor.MoveOperation.End)
    qt_table = cursor.insertTable(row_count, column_count, table_format)
    for row_index, row in enumerate(table.rows):
        for column_index, cell in enumerate(row.cells):
            if column_index >= column_count:
                break
            cell_cursor = qt_table.cellAt(row_index, column_index).firstCursorPosition()
            paragraphs = cell.paragraphs or [Paragraph(runs=[TextRun(text="")])]
            for para_index, paragraph in enumerate(paragraphs):
                if para_index:
                    cell_cursor.insertBlock()
                _apply_paragraph(cell_cursor, paragraph)
    after = QtGui.QTextCursor(cursor.document())
    after.movePosition(QtGui.QTextCursor.MoveOperation.End)
    return after


def load_into_editor(editor, model: WordDocument) -> None:
    document = editor.document()
    document.clear()
    cursor = QtGui.QTextCursor(document)
    blocks = list(model.blocks) if model.blocks else list(model.paragraphs)
    if not blocks:
        blocks = [Paragraph(runs=[TextRun(text="")])]
    first = True
    reuse_trailing = False
    for block in blocks:
        if isinstance(block, Table):
            cursor = _insert_table(cursor, block)
            first = False
            reuse_trailing = True
            continue
        if reuse_trailing:
            cursor.movePosition(QtGui.QTextCursor.MoveOperation.End)
            reuse_trailing = False
        elif not first:
            cursor.insertBlock()
        first = False
        _apply_paragraph(cursor, block)
    editor.setTextCursor(QtGui.QTextCursor(document))
    if hasattr(editor, "document") and hasattr(editor.document(), "clearUndoRedoStacks"):
        editor.document().clearUndoRedoStacks()
    if hasattr(editor, "_relayout"):
        editor._relayout()


def _paragraph_from_block(block: QtGui.QTextBlock, index: int) -> Paragraph:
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
    block_format = block.blockFormat()
    return Paragraph(
        runs=runs,
        alignment=alignment_from_qt(block_format.alignment()),
        source_index=index,
        border_top=bool(block_format.property(BORDER_TOP_PROPERTY)),
        border_bottom=bool(block_format.property(BORDER_BOTTOM_PROPERTY)),
    )


def model_from_editor(editor, previous: WordDocument) -> WordDocument:
    document = editor.document()
    paragraphs: list[Paragraph] = []
    block = document.begin()
    index = 0
    while block.isValid():
        paragraphs.append(_paragraph_from_block(block, index))
        index += 1
        block = block.next()
    if not paragraphs:
        paragraphs = [Paragraph(runs=[TextRun(text="")])]
    previous.paragraphs = paragraphs
    return previous
