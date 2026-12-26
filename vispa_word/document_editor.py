"""Éditeur de page avec règles, colonnes et poignées."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtCore import Qt

from vispa_word.editor_bridge import BORDER_BOTTOM_PROPERTY, BORDER_TOP_PROPERTY

EMU_PER_INCH = 914400
PX_PER_INCH = 96.0
RULER = 22
HANDLE = 8
MIN_COLUMN_PX = 72
PAGE_BG = QtGui.QColor("#f1f3f6")
PAGE_BORDER = QtGui.QColor("#c3cad3")
RULER_BG = QtGui.QColor("#e4e8ee")
RULER_FG = QtGui.QColor("#4b5563")
HANDLE_COLOR = QtGui.QColor("#1f8f84")
COLUMN_GUIDE = QtGui.QColor("#c5ced8")
TEXT_COLOR = QtGui.QColor("#1a1a1a")


def emu_to_px(value: int) -> float:
    return value * PX_PER_INCH / EMU_PER_INCH


def px_to_emu(value: float) -> int:
    return int(round(value * EMU_PER_INCH / PX_PER_INCH))


@dataclass
class ColumnBox:
    left: float
    right: float

    @property
    def width(self) -> float:
        return max(MIN_COLUMN_PX, self.right - self.left)


@dataclass
class LaidLine:
    block_number: int
    start: int
    length: int
    rect: QtCore.QRectF
    column: int
    page: int
    layout_width: float = 0


@dataclass
class RuleLine:
    page: int
    x1: float
    x2: float
    y: float


class DocumentEditor(QtWidgets.QWidget):
    """Surface d'édition compatible avec les appels QTextEdit déjà utilisés."""

    textChanged = QtCore.Signal()
    cursorPositionChanged = QtCore.Signal()
    currentCharFormatChanged = QtCore.Signal(QtGui.QTextCharFormat)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("PageEditor")
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self._document = QtGui.QTextDocument(self)
        self._document.setDefaultFont(QtGui.QFont("Calibri", 11))
        self._cursor = QtGui.QTextCursor(self._document)
        self._layout_model = None
        self._lines: list[LaidLine] = []
        self._rules: list[RuleLine] = []
        self._pages = 1
        self._drag_handle: tuple[int, str] | None = None
        self._selecting = False
        self._caret_on = True
        self._caret_timer = QtCore.QTimer(self)
        self._caret_timer.timeout.connect(self._blink)
        self._caret_timer.start(530)
        self._document.contentsChanged.connect(self._on_contents_changed)
        self.setMinimumWidth(760)
        self.setMinimumHeight(980)

    def document(self) -> QtGui.QTextDocument:
        return self._document

    def textCursor(self) -> QtGui.QTextCursor:
        return QtGui.QTextCursor(self._cursor)

    def setTextCursor(self, cursor: QtGui.QTextCursor) -> None:
        self._cursor = QtGui.QTextCursor(cursor)
        self._cursor.setPosition(cursor.position())
        if cursor.hasSelection():
            self._cursor.setPosition(cursor.anchor())
            self._cursor.setPosition(cursor.position(), QtGui.QTextCursor.MoveMode.KeepAnchor)
        self.cursorPositionChanged.emit()
        self.currentCharFormatChanged.emit(self.currentCharFormat())
        self.update()

    def toPlainText(self) -> str:
        return self._document.toPlainText()

    def undo(self) -> None:
        self._document.undo()

    def redo(self) -> None:
        self._document.redo()

    def alignment(self) -> QtCore.Qt.AlignmentFlag:
        return self._cursor.blockFormat().alignment()

    def setAlignment(self, alignment: QtCore.Qt.AlignmentFlag) -> None:
        fmt = self._cursor.blockFormat()
        fmt.setAlignment(alignment)
        self._cursor.mergeBlockFormat(fmt)
        self.cursorPositionChanged.emit()
        self.update()

    def currentCharFormat(self) -> QtGui.QTextCharFormat:
        return self._cursor.charFormat()

    def mergeCurrentCharFormat(self, fmt: QtGui.QTextCharFormat) -> None:
        self._cursor.mergeCharFormat(fmt)
        self.currentCharFormatChanged.emit(self.currentCharFormat())
        self.update()

    def fontWeight(self) -> int:
        return int(self._cursor.charFormat().fontWeight())

    def fontItalic(self) -> bool:
        return self._cursor.charFormat().fontItalic()

    def fontUnderline(self) -> bool:
        return self._cursor.charFormat().fontUnderline()

    def set_layout_model(self, layout) -> None:
        self._layout_model = layout
        self._relayout()
        self.updateGeometry()
        self.update()

    def column_boxes(self) -> list[ColumnBox]:
        layout = self._layout_model
        page_w = emu_to_px(layout.width_emu) if layout else 794
        margin_l = emu_to_px(layout.margin_left_emu) if layout else 96
        margin_r = emu_to_px(layout.margin_right_emu) if layout else 96
        content_left = margin_l
        content_right = page_w - margin_r
        count = max(1, getattr(layout, "column_count", 1) if layout else 1)
        widths = list(getattr(layout, "column_widths_emu", []) or [])
        gap = emu_to_px(getattr(layout, "column_gap_emu", 457200) if layout else 457200)
        boxes: list[ColumnBox] = []
        if count == 1 or len(widths) != count:
            usable = content_right - content_left - gap * (count - 1)
            width = usable / count
            x = content_left
            for _ in range(count):
                boxes.append(ColumnBox(x, x + width))
                x += width + gap
            return boxes
        x = content_left
        for width_emu in widths:
            width = max(MIN_COLUMN_PX, emu_to_px(width_emu))
            boxes.append(ColumnBox(x, x + width))
            x += width + gap
        return boxes

    def sizeHint(self) -> QtCore.QSize:
        layout = self._layout_model
        page_w = int(emu_to_px(layout.width_emu) if layout else 794)
        page_h = int(emu_to_px(layout.height_emu) if layout else 1123)
        return QtCore.QSize(page_w + RULER + 24, RULER + self._pages * (page_h + 18) + 24)

    def minimumSizeHint(self) -> QtCore.QSize:
        return self.sizeHint()

    def _page_size(self) -> tuple[float, float]:
        layout = self._layout_model
        return (
            emu_to_px(layout.width_emu) if layout else 794.0,
            emu_to_px(layout.height_emu) if layout else 1123.0,
        )

    def _page_origin(self, page: int) -> QtCore.QPointF:
        _, page_h = self._page_size()
        return QtCore.QPointF(RULER + 8, RULER + 8 + page * (page_h + 18))

    def _on_contents_changed(self) -> None:
        self._relayout()
        self.textChanged.emit()
        self.updateGeometry()
        self.update()

    def _blink(self) -> None:
        if self.hasFocus():
            self._caret_on = not self._caret_on
            self.update()

    def _table_of(self, block: QtGui.QTextBlock):
        if not block.isValid():
            return None
        return QtGui.QTextCursor(block).currentTable()

    def _make_layout(self, block: QtGui.QTextBlock) -> QtGui.QTextLayout:
        text = block.text()
        block_fmt = block.blockFormat()
        char_fmt = block.charFormat()
        iterator = block.begin()
        if not iterator.atEnd() and iterator.fragment().isValid():
            char_fmt = iterator.fragment().charFormat()
        font = char_fmt.font()
        if font.pointSizeF() <= 0:
            font.setPointSizeF(11)
        option = QtGui.QTextOption()
        option.setAlignment(block_fmt.alignment())
        option.setWrapMode(QtGui.QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        laid = QtGui.QTextLayout(text, font)
        laid.setTextOption(option)
        formats = []
        iterator = block.begin()
        while not iterator.atEnd():
            fragment = iterator.fragment()
            if fragment.isValid():
                rng = QtGui.QTextLayout.FormatRange()
                rng.start = fragment.position() - block.position()
                rng.length = fragment.length()
                rng.format = fragment.charFormat()
                formats.append(rng)
            iterator += 1
        if formats:
            laid.setFormats(formats)
        return laid

    def _layout_paragraph(
        self,
        block: QtGui.QTextBlock,
        left: float,
        width: float,
        page: int,
        column: int,
        y: float,
        page_h: float,
        margin_t: float,
        margin_b: float,
        allow_page_break: bool,
    ) -> tuple[float, int, int]:
        laid = self._make_layout(block)
        laid.beginLayout()
        block_top = y
        while True:
            line = laid.createLine()
            if not line.isValid():
                break
            line.setLineWidth(width)
            line_h = line.height()
            if allow_page_break and y + line_h > page_h - margin_b:
                column += 1
                boxes = self.column_boxes()
                if column >= len(boxes):
                    page += 1
                    column = 0
                y = margin_t
                line.setLineWidth(width)
            origin = self._page_origin(page)
            align_x = line.x()
            line.setPosition(QtCore.QPointF(origin.x() + left, origin.y() + y))
            self._lines.append(
                LaidLine(
                    block_number=block.blockNumber(),
                    start=block.position() + line.textStart(),
                    length=line.textLength(),
                    rect=QtCore.QRectF(
                        origin.x() + left + align_x,
                        origin.y() + y,
                        max(line.naturalTextWidth(), 1),
                        line_h,
                    ),
                    column=column,
                    page=page,
                    layout_width=width,
                )
            )
            y += line_h
        laid.endLayout()
        origin = self._page_origin(page)
        block_fmt = block.blockFormat()
        if block_fmt.property(BORDER_TOP_PROPERTY):
            self._rules.append(RuleLine(page, origin.x() + left, origin.x() + left + width, origin.y() + block_top - 2))
        y += 8
        if block_fmt.property(BORDER_BOTTOM_PROPERTY):
            self._rules.append(RuleLine(page, origin.x() + left, origin.x() + left + width, origin.y() + y - 4))
            y += 6
        return y, page, column

    def _column_widths_for_table(self, table, total_width: float) -> list[float]:
        count = max(1, table.columns())
        constraints = table.format().columnWidthConstraints()
        widths: list[float] = []
        if constraints and len(constraints) == count:
            raw = []
            for item in constraints:
                if item.type() == QtGui.QTextLength.Type.PercentageLength:
                    raw.append(total_width * float(item.rawValue()) / 100.0)
                elif item.rawValue() > 0:
                    raw.append(float(item.rawValue()))
                else:
                    raw.append(0)
            if sum(raw) > 0:
                scale = total_width / sum(raw)
                widths = [max(48.0, value * scale) for value in raw]
                extra = sum(widths) - total_width
                if extra > 0 and widths:
                    widths[-1] = max(48.0, widths[-1] - extra)
        if len(widths) != count:
            widths = [total_width / count] * count
        return widths

    def _layout_table(
        self,
        table,
        left: float,
        width: float,
        page: int,
        column: int,
        y: float,
        page_h: float,
        margin_t: float,
        margin_b: float,
    ) -> tuple[float, int, int, QtGui.QTextBlock]:
        widths = self._column_widths_for_table(table, width)
        last_block = QtGui.QTextCursor(self._document).block()
        for row in range(table.rows()):
            row_height = 12.0
            cell_blocks: list[list[QtGui.QTextBlock]] = []
            for col in range(table.columns()):
                cell = table.cellAt(row, col)
                blocks = []
                block = cell.firstCursorPosition().block()
                last = cell.lastCursorPosition().block()
                while block.isValid():
                    blocks.append(block)
                    last_block = block
                    if block == last:
                        break
                    block = block.next()
                cell_blocks.append(blocks)
                height = 0.0
                for block in blocks:
                    laid = self._make_layout(block)
                    laid.beginLayout()
                    while True:
                        line = laid.createLine()
                        if not line.isValid():
                            break
                        line.setLineWidth(max(24.0, widths[col] - 8))
                        height += line.height()
                    laid.endLayout()
                    height += 4
                row_height = max(row_height, height + 8)
            if y + row_height > page_h - margin_b:
                column += 1
                boxes = self.column_boxes()
                if column >= len(boxes):
                    page += 1
                    column = 0
                y = margin_t
            x = left
            for col, blocks in enumerate(cell_blocks):
                cell_y = y + 2
                for block in blocks:
                    cell_y, _, _ = self._layout_paragraph(
                        block,
                        x + 4,
                        max(24.0, widths[col] - 8),
                        page,
                        column,
                        cell_y,
                        page_h,
                        margin_t,
                        margin_b,
                        False,
                    )
                x += widths[col]
            y += row_height
        y += 8
        next_block = last_block.next()
        return y, page, column, next_block

    def _relayout(self) -> None:
        self._lines = []
        self._rules = []
        layout = self._layout_model
        page_w, page_h = self._page_size()
        margin_t = emu_to_px(layout.margin_top_emu) if layout else 96
        margin_b = emu_to_px(layout.margin_bottom_emu) if layout else 96
        boxes = self.column_boxes()
        page = 0
        column = 0
        y = margin_t
        block = self._document.begin()
        seen_tables: set[int] = set()
        while block.isValid():
            table = self._table_of(block)
            if table is not None:
                table_id = table.firstPosition()
                if table_id not in seen_tables:
                    seen_tables.add(table_id)
                    box = boxes[column]
                    y, page, column, block = self._layout_table(
                        table,
                        box.left,
                        box.width,
                        page,
                        column,
                        y,
                        page_h,
                        margin_t,
                        margin_b,
                    )
                    continue
            box = boxes[column]
            y, page, column = self._layout_paragraph(
                block,
                box.left,
                box.width,
                page,
                column,
                y,
                page_h,
                margin_t,
                margin_b,
                True,
            )
            block = block.next()
        self._pages = page + 1
        hint = self.sizeHint()
        self.setMinimumSize(hint)

    def paintEvent(self, event) -> None:
        painter = QtGui.QPainter(self)
        try:
            painter.fillRect(self.rect(), QtGui.QColor("#d3dae3"))
            page_w, page_h = self._page_size()
            self._paint_rulers(painter, page_w)
            painter.setBrush(QtGui.QBrush(PAGE_BG))
            painter.setPen(QtGui.QPen(PAGE_BORDER))
            for page in range(self._pages):
                origin = self._page_origin(page)
                page_rect = QtCore.QRectF(origin.x(), origin.y(), page_w, page_h)
                painter.setBrush(QtGui.QBrush(PAGE_BG))
                painter.setPen(QtGui.QPen(PAGE_BORDER))
                painter.drawRect(page_rect)
                self._paint_columns(painter, page, origin, page_h)
            self._paint_rules(painter)
            self._paint_text(painter)
            self._paint_selection(painter)
            self._paint_caret(painter)
        finally:
            painter.end()

    def _paint_rulers(self, painter: QtGui.QPainter, page_w: float) -> None:
        painter.fillRect(QtCore.QRectF(0, 0, self.width(), RULER), RULER_BG)
        painter.fillRect(QtCore.QRectF(0, 0, RULER, self.height()), RULER_BG)
        painter.setPen(QtGui.QColor("#c3cad3"))
        painter.drawLine(0, RULER, self.width(), RULER)
        painter.drawLine(RULER, 0, RULER, self.height())
        origin = self._page_origin(0)
        _, page_h = self._page_size()
        painter.setPen(RULER_FG)
        font = painter.font()
        font.setPointSize(8)
        painter.setFont(font)
        cm = PX_PER_INCH / 2.54
        x = origin.x()
        n = 0
        while x <= origin.x() + page_w:
            painter.drawLine(QtCore.QPointF(x, RULER - 6), QtCore.QPointF(x, RULER))
            if n % 1 == 0:
                painter.drawText(QtCore.QPointF(x + 2, 12), str(n))
            x += cm
            n += 1
        y = origin.y()
        n = 0
        while y <= origin.y() + page_h * self._pages:
            painter.drawLine(QtCore.QPointF(RULER - 6, y), QtCore.QPointF(RULER, y))
            painter.drawText(QtCore.QRectF(1, y + 1, RULER - 4, 12), str(n))
            y += cm
            n += 1
        boxes = self.column_boxes()
        for box in boxes:
            self._draw_handle(painter, origin.x() + box.left, True)
            self._draw_handle(painter, origin.x() + box.right, False)

    def _draw_handle(self, painter: QtGui.QPainter, x: float, left: bool) -> None:
        painter.setBrush(HANDLE_COLOR)
        painter.setPen(QtCore.Qt.PenStyle.NoPen)
        if left:
            points = [
                QtCore.QPointF(x, RULER - 2),
                QtCore.QPointF(x - HANDLE, RULER - 2 - HANDLE),
                QtCore.QPointF(x + HANDLE, RULER - 2 - HANDLE),
            ]
        else:
            points = [
                QtCore.QPointF(x, RULER - 2),
                QtCore.QPointF(x - HANDLE, 4),
                QtCore.QPointF(x + HANDLE, 4),
            ]
        painter.drawPolygon(QtGui.QPolygonF(points))

    def _paint_columns(self, painter, page: int, origin: QtCore.QPointF, page_h: float) -> None:
        boxes = self.column_boxes()
        painter.setPen(QtGui.QPen(COLUMN_GUIDE, 1, QtCore.Qt.PenStyle.DashLine))
        for box in boxes:
            painter.drawLine(
                QtCore.QPointF(origin.x() + box.left, origin.y() + 8),
                QtCore.QPointF(origin.x() + box.left, origin.y() + page_h - 8),
            )
            painter.drawLine(
                QtCore.QPointF(origin.x() + box.right, origin.y() + 8),
                QtCore.QPointF(origin.x() + box.right, origin.y() + page_h - 8),
            )
            # poignées gauche / droite sur la page
            painter.setBrush(HANDLE_COLOR)
            painter.setPen(QtCore.Qt.PenStyle.NoPen)
            painter.drawRect(QtCore.QRectF(origin.x() + box.left - 3, origin.y() + 10, 6, 14))
            painter.drawRect(QtCore.QRectF(origin.x() + box.right - 3, origin.y() + 10, 6, 14))
            painter.setPen(QtGui.QPen(COLUMN_GUIDE, 1, QtCore.Qt.PenStyle.DashLine))

    def _paint_rules(self, painter: QtGui.QPainter) -> None:
        painter.setPen(QtGui.QPen(QtGui.QColor("#1a1a1a"), 1.4))
        for rule in self._rules:
            painter.drawLine(QtCore.QPointF(rule.x1, rule.y), QtCore.QPointF(rule.x2, rule.y))

    def _paint_text(self, painter: QtGui.QPainter) -> None:
        block = self._document.begin()
        layouts: dict[int, QtGui.QTextLayout] = {}
        while block.isValid():
            layouts[block.blockNumber()] = self._layout_block(block)
            block = block.next()
        painter.setPen(TEXT_COLOR)
        for line in self._lines:
            laid = layouts.get(line.block_number)
            if laid is None:
                continue
            text_line = laid.lineForTextPosition(line.start - self._document.findBlockByNumber(line.block_number).position())
            if text_line.isValid():
                text_line.draw(painter, QtCore.QPointF(0, 0))

    def _layout_block(self, block: QtGui.QTextBlock) -> QtGui.QTextLayout:
        # Rebuild a layout matching paint positions from stored lines.
        text = block.text()
        char_fmt = block.charFormat()
        iterator = block.begin()
        if not iterator.atEnd() and iterator.fragment().isValid():
            char_fmt = iterator.fragment().charFormat()
        font = char_fmt.font()
        if font.pointSizeF() <= 0:
            font.setPointSizeF(11)
        option = QtGui.QTextOption()
        option.setAlignment(block.blockFormat().alignment())
        option.setWrapMode(QtGui.QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        laid = QtGui.QTextLayout(text, font)
        laid.setTextOption(option)
        formats = []
        iterator = block.begin()
        while not iterator.atEnd():
            fragment = iterator.fragment()
            if fragment.isValid():
                rng = QtGui.QTextLayout.FormatRange()
                rng.start = fragment.position() - block.position()
                rng.length = fragment.length()
                rng.format = fragment.charFormat()
                formats.append(rng)
            iterator += 1
        if formats:
            laid.setFormats(formats)
        boxes = self.column_boxes()
        laid.beginLayout()
        stored = [line for line in self._lines if line.block_number == block.blockNumber()]
        for item in stored:
            text_line = laid.createLine()
            if not text_line.isValid():
                break
            box = boxes[item.column]
            text_line.setLineWidth(item.layout_width or box.width)
            origin = self._page_origin(item.page)
            text_line.setPosition(QtCore.QPointF(item.rect.x(), item.rect.y()))
        laid.endLayout()
        return laid

    def _paint_selection(self, painter: QtGui.QPainter) -> None:
        if not self._cursor.hasSelection():
            return
        start = min(self._cursor.anchor(), self._cursor.position())
        end = max(self._cursor.anchor(), self._cursor.position())
        painter.setBrush(QtGui.QColor("#c5d8f0"))
        painter.setPen(QtCore.Qt.PenStyle.NoPen)
        for line in self._lines:
            line_end = line.start + line.length
            if line_end <= start or line.start >= end:
                continue
            painter.drawRect(line.rect.adjusted(0, 0, 2, 0))

    def _paint_caret(self, painter: QtGui.QPainter) -> None:
        if not self.hasFocus() or not self._caret_on:
            return
        pos = self._cursor.position()
        for line in self._lines:
            if line.start <= pos <= line.start + line.length:
                ratio = 0 if line.length == 0 else (pos - line.start) / max(1, line.length)
                x = line.rect.x() + ratio * max(line.rect.width(), 1)
                painter.setPen(QtGui.QPen(TEXT_COLOR, 1))
                painter.drawLine(QtCore.QPointF(x, line.rect.top()), QtCore.QPointF(x, line.rect.bottom()))
                return
        if self._lines:
            line = self._lines[-1]
            painter.setPen(QtGui.QPen(TEXT_COLOR, 1))
            painter.drawLine(
                QtCore.QPointF(line.rect.right() + 1, line.rect.top()),
                QtCore.QPointF(line.rect.right() + 1, line.rect.bottom()),
            )

    def mousePressEvent(self, event: QtGui.QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return
        handle = self._handle_at(event.position())
        if handle:
            self._drag_handle = handle
            return
        self.setFocus()
        self._place_cursor(event.position(), keep_anchor=False)
        self._selecting = True

    def mouseMoveEvent(self, event: QtGui.QMouseEvent) -> None:
        if self._drag_handle:
            self._drag_column(event.position().x())
            return
        if self._selecting:
            self._place_cursor(event.position(), keep_anchor=True)
            return
        if self._handle_at(event.position()):
            self.setCursor(Qt.CursorShape.SizeHorCursor)
        else:
            self.setCursor(Qt.CursorShape.IBeamCursor)

    def mouseReleaseEvent(self, event: QtGui.QMouseEvent) -> None:
        self._drag_handle = None
        self._selecting = False

    def keyPressEvent(self, event: QtGui.QKeyEvent) -> None:
        key = event.key()
        mods = event.modifiers()
        cursor = self._cursor
        if mods & Qt.KeyboardModifier.ControlModifier:
            if key == Qt.Key.Key_A:
                cursor.select(QtGui.QTextCursor.SelectionType.Document)
            elif key == Qt.Key.Key_C:
                QtWidgets.QApplication.clipboard().setText(cursor.selectedText().replace("\u2029", "\n"))
                return
            elif key == Qt.Key.Key_X:
                QtWidgets.QApplication.clipboard().setText(cursor.selectedText().replace("\u2029", "\n"))
                cursor.removeSelectedText()
            elif key == Qt.Key.Key_V:
                cursor.insertText(QtWidgets.QApplication.clipboard().text())
            elif key == Qt.Key.Key_Z:
                self.undo()
                return
            elif key == Qt.Key.Key_Y:
                self.redo()
                return
            else:
                super().keyPressEvent(event)
                return
        elif key == Qt.Key.Key_Backspace:
            cursor.deletePreviousChar()
        elif key == Qt.Key.Key_Delete:
            cursor.deleteChar()
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            cursor.insertBlock()
        elif key == Qt.Key.Key_Left:
            cursor.movePosition(
                QtGui.QTextCursor.MoveOperation.Left,
                QtGui.QTextCursor.MoveMode.KeepAnchor
                if mods & Qt.KeyboardModifier.ShiftModifier
                else QtGui.QTextCursor.MoveMode.MoveAnchor,
            )
        elif key == Qt.Key.Key_Right:
            cursor.movePosition(
                QtGui.QTextCursor.MoveOperation.Right,
                QtGui.QTextCursor.MoveMode.KeepAnchor
                if mods & Qt.KeyboardModifier.ShiftModifier
                else QtGui.QTextCursor.MoveMode.MoveAnchor,
            )
        elif key == Qt.Key.Key_Up:
            cursor.movePosition(QtGui.QTextCursor.MoveOperation.Up)
        elif key == Qt.Key.Key_Down:
            cursor.movePosition(QtGui.QTextCursor.MoveOperation.Down)
        elif key == Qt.Key.Key_Home:
            cursor.movePosition(QtGui.QTextCursor.MoveOperation.StartOfLine)
        elif key == Qt.Key.Key_End:
            cursor.movePosition(QtGui.QTextCursor.MoveOperation.EndOfLine)
        elif event.text():
            cursor.insertText(event.text())
        else:
            super().keyPressEvent(event)
            return
        self._cursor = cursor
        self.cursorPositionChanged.emit()
        self.currentCharFormatChanged.emit(self.currentCharFormat())
        self.update()

    def _handle_at(self, pos: QtCore.QPointF) -> tuple[int, str] | None:
        origin = self._page_origin(0)
        boxes = self.column_boxes()
        for index, box in enumerate(boxes):
            left_x = origin.x() + box.left
            right_x = origin.x() + box.right
            if abs(pos.x() - left_x) <= 8 and (pos.y() <= RULER + 28):
                return index, "left"
            if abs(pos.x() - right_x) <= 8 and (pos.y() <= RULER + 28):
                return index, "right"
        return None

    def _drag_column(self, x: float) -> None:
        if not self._drag_handle or self._layout_model is None:
            return
        index, side = self._drag_handle
        origin = self._page_origin(0)
        boxes = self.column_boxes()
        box = boxes[index]
        local = x - origin.x()
        if side == "left":
            box.left = min(local, box.right - MIN_COLUMN_PX)
        else:
            box.right = max(local, box.left + MIN_COLUMN_PX)
        boxes[index] = box
        self._layout_model.column_widths_emu = [px_to_emu(item.width) for item in boxes]
        self._layout_model.column_count = len(boxes)
        self._relayout()
        self.textChanged.emit()
        self.update()

    def _place_cursor(self, pos: QtCore.QPointF, keep_anchor: bool) -> None:
        best = None
        best_dist = 1e9
        for line in self._lines:
            dy = 0
            if pos.y() < line.rect.top():
                dy = line.rect.top() - pos.y()
            elif pos.y() > line.rect.bottom():
                dy = pos.y() - line.rect.bottom()
            dx = 0
            if pos.x() < line.rect.left():
                dx = line.rect.left() - pos.x()
            elif pos.x() > line.rect.right():
                dx = pos.x() - line.rect.right()
            dist = dy * 4 + dx
            if dist < best_dist:
                best_dist = dist
                best = line
        if best is None:
            return
        ratio = 0 if best.rect.width() <= 1 else (pos.x() - best.rect.x()) / best.rect.width()
        ratio = min(1.0, max(0.0, ratio))
        offset = int(round(ratio * best.length))
        position = best.start + offset
        if keep_anchor:
            self._cursor.setPosition(position, QtGui.QTextCursor.MoveMode.KeepAnchor)
        else:
            self._cursor.setPosition(position)
        self.cursorPositionChanged.emit()
        self.currentCharFormatChanged.emit(self.currentCharFormat())
        self.update()
