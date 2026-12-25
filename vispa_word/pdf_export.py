"""Export the current document to PDF using Qt printing."""

from __future__ import annotations

from pathlib import Path

from PySide6 import QtCore, QtGui, QtPrintSupport

from vispa_word.document import WordDocument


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

    document = editor.document().clone()
    document.setPageSize(
        QtCore.QSizeF(
            printer.pageRect(QtPrintSupport.QPrinter.Unit.Point).size()
        )
    )
    document.print_(printer)
    return target
