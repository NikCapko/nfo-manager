from __future__ import annotations

from PyQt6.QtCore import QRectF, QSizeF, Qt
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtMultimediaWidgets import QGraphicsVideoItem
from PyQt6.QtWidgets import (
    QFrame,
    QGraphicsScene,
    QGraphicsTextItem,
    QGraphicsView,
)


class _SubtitleItem(QGraphicsTextItem):
    """Текст субтитров с полупрозрачной подложкой."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setDefaultTextColor(QColor("#ffffff"))
        self.setZValue(1)
        # отступ внутри подложки
        self.document().setDocumentMargin(8)
        option = self.document().defaultTextOption()
        option.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self.document().setDefaultTextOption(option)

    def paint(self, painter: QPainter, option, widget=None):
        rect = self.boundingRect()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 180))
        painter.drawRoundedRect(rect, 4, 4)
        super().paint(painter, option, widget)


class VideoView(QGraphicsView):
    """Видео с субтитрами, нарисованными в той же сцене.

    QVideoWidget выводит кадры в отдельное нативное окно, из-за чего
    обычный QLabel поверх него не виден. QGraphicsVideoItem рисуется
    внутри QGraphicsView, поэтому подпись субтитров можно положить
    поверх кадра.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet("background: #000000;")
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)

        self.video_item = QGraphicsVideoItem()
        self.video_item.setAspectRatioMode(Qt.AspectRatioMode.KeepAspectRatio)
        self._scene.addItem(self.video_item)
        self._native_size = QSizeF(16, 9)
        self.video_item.nativeSizeChanged.connect(self._on_native_size_changed)

        self._subtitle = _SubtitleItem()
        self._subtitle_font_size = 16
        self._subtitle_text = ""
        self._subtitle.hide()
        self._scene.addItem(self._subtitle)
        self._apply_subtitle_font()

    def set_subtitle(self, text: str):
        """Показывает текст субтитров или убирает его при пустой строке."""
        text = text or ""
        if text == self._subtitle_text:
            return
        self._subtitle_text = text
        if text:
            self._subtitle.setHtml(text)
            self._subtitle.show()
            self._layout_items()
        else:
            self._subtitle.hide()

    def set_subtitle_font_size(self, size: int):
        """Задаёт размер шрифта субтитров в пикселях."""
        if size == self._subtitle_font_size:
            return
        self._subtitle_font_size = size
        self._apply_subtitle_font()
        self._layout_items()

    def _apply_subtitle_font(self):
        font = self._subtitle.font()
        font.setPixelSize(self._subtitle_font_size)
        self._subtitle.setFont(font)

    def _on_native_size_changed(self, size: QSizeF):
        if size.width() > 0 and size.height() > 0:
            self._native_size = size
            self._layout_items()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._layout_items()

    def showEvent(self, event):
        super().showEvent(event)
        self._layout_items()

    def _layout_items(self):
        """Вписывает видео в виджет и ставит субтитры внизу кадра."""
        width = self.viewport().width()
        height = self.viewport().height()
        if width <= 0 or height <= 0:
            return

        # сцена в координатах виджета: субтитры не зависят от разрешения видео
        self.setSceneRect(QRectF(0, 0, width, height))

        native = self._native_size
        if native.width() <= 0 or native.height() <= 0:
            return
        scale = min(width / native.width(), height / native.height())
        video_w = native.width() * scale
        video_h = native.height() * scale
        video_x = (width - video_w) / 2
        video_y = (height - video_h) / 2

        self.video_item.setPos(video_x, video_y)
        self.video_item.setSize(QSizeF(video_w, video_h))

        if self._subtitle_text:
            self._subtitle.setTextWidth(max(120, video_w - 40))
            subtitle_h = self._subtitle.boundingRect().height()
            self._subtitle.setPos(
                video_x + 20,
                max(video_y, video_y + video_h - subtitle_h - 12),
            )
