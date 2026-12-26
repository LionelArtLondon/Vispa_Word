"""Barre de titre VISPA : 30 px, boutons réduire, agrandir, fermer."""

from __future__ import annotations

import sys

from PySide6.QtCore import QPoint, QRectF, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QAbstractButton,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QWidget,
)

TITLEBAR_MINIMIZE = "─"
TITLEBAR_MAXIMIZE = "⛶"
TITLEBAR_RESTORE = "❐"
TITLEBAR_CLOSE = "X"


class TitlebarCloseButton(QPushButton):
    """Survol rouge arrondi, comme la barre VISPA."""

    def paintEvent(self, event):
        if self.underMouse():
            painter = QPainter(self)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#ae3643"))
            inset = self.width() * 0.075
            painter.drawRoundedRect(
                QRectF(inset, 0, self.width() - 2 * inset, self.height()).adjusted(0.5, 0.5, -0.5, -0.5),
                6,
                6,
            )
            painter.end()
        super().paintEvent(event)


class TitleBar(QFrame):
    def __init__(self, window):
        super().__init__(window)
        self.owner = window
        self.setObjectName("titlebar")
        self.setFixedHeight(30)
        row = QHBoxLayout(self)
        row.setContentsMargins(10, 0, 0, 0)
        row.setSpacing(8)
        row.addStretch(1)
        self.brand = QLabel("Vispa Word", self)
        self.brand.setObjectName("caption")
        self.brand.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.brand.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.caption = "Vispa Word"
        self.controls = QWidget(self)
        self.controls.setObjectName("captionControls")
        controls = QHBoxLayout(self.controls)
        controls.setContentsMargins(0, 0, 0, 0)
        controls.setSpacing(0)
        row.addWidget(self.controls)
        for label, tip, callback in (
            (TITLEBAR_MINIMIZE, "Réduire", window.showMinimized),
            (TITLEBAR_MAXIMIZE, "Agrandir", self.toggle_maximize),
            (TITLEBAR_CLOSE, "Fermer", window.close),
        ):
            button = TitlebarCloseButton() if label == TITLEBAR_CLOSE else QPushButton()
            button.setText(label)
            button.setToolTip(tip)
            button.setAccessibleName(tip)
            button.setProperty("chrome", True)
            button.setFixedSize(40 if label == TITLEBAR_CLOSE else 34, 30)
            button.setAutoDefault(False)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.clicked.connect(callback)
            controls.addWidget(button)
            if label == TITLEBAR_MINIMIZE:
                self.min_button = button
            if label == TITLEBAR_MAXIMIZE:
                self.max_button = button
            if label == TITLEBAR_CLOSE:
                self.close_button = button
                button.setObjectName("closeButton")
        self.sync_window_state()

    def sync_window_state(self):
        restore = self.owner.isMaximized() or self.owner.isFullScreen()
        self.max_button.setText(TITLEBAR_RESTORE if restore else TITLEBAR_MAXIMIZE)
        tip = "Restaurer" if restore else "Agrandir"
        self.max_button.setToolTip(tip)
        self.max_button.setAccessibleName(tip)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.layout().activate()
        self.layout_caption()

    def set_caption(self, text):
        self.caption = text
        self.brand.setToolTip(text)
        self.layout_caption()

    def layout_caption(self):
        width = min(
            self.brand.fontMetrics().horizontalAdvance(self.caption) + 20,
            max(0, self.width() - 240),
        )
        self.brand.setText(
            self.brand.fontMetrics().elidedText(
                self.caption, Qt.TextElideMode.ElideRight, max(0, width - 16)
            )
        )
        self.brand.setGeometry((self.width() - width) // 2, 0, width, self.height())
        self.brand.setVisible(width >= 20)
        self.brand.raise_()

    def draggable(self, point):
        if not self.rect().contains(point):
            return False
        child = self.childAt(point)
        while child and child is not self:
            if isinstance(child, QAbstractButton):
                return False
            child = child.parentWidget()
        return True

    def toggle_maximize(self):
        if self.owner.isMaximized() or self.owner.isFullScreen():
            self.owner.showNormal()
        else:
            self.owner.showMaximized()
        self.sync_window_state()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.draggable(event.position().toPoint()):
            handle = self.owner.windowHandle()
            if handle:
                handle.startSystemMove()
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.draggable(event.position().toPoint()):
            self.toggle_maximize()
        super().mouseDoubleClickEvent(event)


class WindowChromeMixin:
    """Fenêtre sans cadre système, avec la barre VISPA."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.titlebar = None
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        self._resize_edge = None
        self._resize_origin = QPoint()
        self._resize_geom = None

    def install_titlebar(self) -> TitleBar:
        self.titlebar = TitleBar(self)
        return self.titlebar

    def changeEvent(self, event):
        super().changeEvent(event)
        if self.titlebar:
            self.titlebar.sync_window_state()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and not self.isMaximized():
            edge = self._edge_at(event.position().toPoint())
            if edge:
                self._resize_edge = edge
                self._resize_origin = event.globalPosition().toPoint()
                self._resize_geom = self.geometry()
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._resize_edge and self._resize_geom is not None:
            self._apply_resize(event.globalPosition().toPoint())
            event.accept()
            return
        if not self.isMaximized():
            self._update_cursor(event.position().toPoint())
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._resize_edge = None
        self._resize_geom = None
        super().mouseReleaseEvent(event)

    def _edge_at(self, point) -> str | None:
        margin = 6
        x, y = point.x(), point.y()
        left = x <= margin
        right = x >= self.width() - margin
        top = y <= margin
        bottom = y >= self.height() - margin
        if top and left:
            return "tl"
        if top and right:
            return "tr"
        if bottom and left:
            return "bl"
        if bottom and right:
            return "br"
        if left:
            return "l"
        if right:
            return "r"
        if top:
            return "t"
        if bottom:
            return "b"
        return None

    def _update_cursor(self, point) -> None:
        edge = self._edge_at(point)
        mapping = {
            "l": Qt.CursorShape.SizeHorCursor,
            "r": Qt.CursorShape.SizeHorCursor,
            "t": Qt.CursorShape.SizeVerCursor,
            "b": Qt.CursorShape.SizeVerCursor,
            "tl": Qt.CursorShape.SizeFDiagCursor,
            "br": Qt.CursorShape.SizeFDiagCursor,
            "tr": Qt.CursorShape.SizeBDiagCursor,
            "bl": Qt.CursorShape.SizeBDiagCursor,
        }
        if edge:
            self.setCursor(mapping[edge])
        else:
            self.unsetCursor()

    def _apply_resize(self, global_pos) -> None:
        delta = global_pos - self._resize_origin
        geom = self._resize_geom
        x, y, w, h = geom.x(), geom.y(), geom.width(), geom.height()
        min_w, min_h = max(self.minimumWidth(), 640), max(self.minimumHeight(), 420)
        edge = self._resize_edge
        if "l" in edge:
            new_w = max(min_w, w - delta.x())
            x = x + (w - new_w)
            w = new_w
        if "r" in edge:
            w = max(min_w, w + delta.x())
        if "t" in edge:
            new_h = max(min_h, h - delta.y())
            y = y + (h - new_h)
            h = new_h
        if "b" in edge:
            h = max(min_h, h + delta.y())
        self.setGeometry(x, y, w, h)


def apply_windows_frame(window) -> None:
    if sys.platform != "win32":
        return
    window.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
