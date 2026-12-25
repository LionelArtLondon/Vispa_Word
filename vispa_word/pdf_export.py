"""Export the current document to PDF using Qt printing."""

from __future__ import annotations

from pathlib import Path

from PySide6 import QtCore, QtGui, QtPrintSupport

from vispa_word.document import WordDocument
from vispa_word.document_editor import DocumentEditor, emu_to_px


def export_pdf(editor, model: WordDocument, path: str | Path) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)

    printer = QtPrintSupport.QPrinter(QtPrintSupport.QPrinter.PrinterMode.HighResolution)
    printer.setOutputFormat(QtPrintSupport.QPrinter.OutputFormat.PdfFormat)
    printer.setOutputFileName(str(target))

    layout = model.layout
    page_size = QtGui.QPageSize(
        QtCore.QSizeF(layout.width_emu / 914400.0, layout.height_emu / 914400.0),
        QtGui.QPageSize.Unit.Inch,
    )
    printer.setPageSize(page_size)
    margins = QtCore.QMarginsF(
        layout.margin_left_emu / 914400.0,
        layout.margin_top_emu / 914400.0,
        layout.margin_right_emu / 914400.0,
        layout.margin_bottom_emu / 914400.0,
    )
    printer.setPageMargins(margins, QtGui.QPageLayout.Unit.Inch)

    if getattr(layout, "column_count", 1) > 1 and isinstance(editor, DocumentEditor):
        _print_columns(editor, printer)
        return target

    document = editor.document().clone()
    document.setPageSize(
        QtCore.QSizeF(
            printer.pageRect(QtPrintSupport.QPrinter.Unit.Point).size()
        )
    )
    document.print_(printer)
    return target


def _print_columns(editor: DocumentEditor, printer: QtPrintSupport.QPrinter) -> None:
    painter = QtGui.QPainter(printer)
    page_rect = printer.pageRect(QtPrintSupport.QPrinter.Unit.DevicePixel)
    scale_x = page_rect.width() / max(1.0, emu_to_px(editor._layout_model.width_emu))
    scale_y = page_rect.height() / max(1.0, emu_to_px(editor._layout_model.height_emu))
    for page in range(editor._pages):
        if page:
            printer.newPage()
        painter.save()
        origin = editor._page_origin(page)
        painter.translate(page_rect.x(), page_rect.y())
        painter.scale(scale_x, scale_y)
        painter.translate(-origin.x(), -origin.y())
        block = editor.document().begin()
        layouts = {}
        while block.isValid():
            layouts[block.blockNumber()] = editor._layout_block(block)
            block = block.next()
        painter.setPen(QtGui.QColor("#1a1a1a"))
        for line in editor._lines:
            if line.page != page:
                continue
            laid = layouts.get(line.block_number)
            if laid is None:
                continue
            local = line.start - editor.document().findBlockByNumber(line.block_number).position()
            text_line = laid.lineForTextPosition(local)
            if text_line.isValid():
                text_line.draw(painter, QtCore.QPointF(0, 0))
        painter.restore()
    painter.end()
