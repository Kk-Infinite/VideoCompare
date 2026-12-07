from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QCursor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient
from PySide6.QtWidgets import QWidget
from video import MAX_PANES, PANE_NAMES
from i18n import tr
from framing import image_bounds, panes_for, split_clip


VIDEO_ACCENTS = ("#85d8cf", "#b5baf7")
MIN_ZOOM = 0.001
ANCHOR_RADIUS = 13
ANCHOR_HOVER_RADIUS = 36
ANCHOR_DRAG_DISTANCE = 2
DIVIDER_HANDLE_WIDTH = 20
DIVIDER_HANDLE_HEIGHT = 18


class CompareCanvas(QWidget):
    files_dropped = Signal(object)
    open_requested = Signal(int)
    zoom_changed = Signal(float)
    solo_requested = Signal(int)
    play_requested = Signal()
    anchor_gesture_started = Signal()
    anchor_placed = Signal(int, object)
    panes_changed = Signal()

    def __init__(self):
        super().__init__()
        self.setMinimumSize(440, 240)
        self.setAcceptDrops(True)
        self.setMouseTracking(True)
        self.mode = 0
        self.solo = None
        self.count = 2
        self.columns = 0
        self.pictures = (None,) * MAX_PANES
        self.zoom = 1.0
        self.pan = QPointF()
        self.held_center = None
        self.independent_views = {}
        self.pure = False
        self.pan_side = None
        self.divider = 0.5
        self.drag = None
        self.last = QPointF()
        self.drop_side = None
        self.info_visible = True
        self.file_info = (None,) * MAX_PANES
        self.info_tiles = [None] * MAX_PANES
        self.anchor_side = None
        self.anchor_point = None
        self.anchor_locked = False
        self.anchor_editing = False
        self.anchor_drag = None
        self.anchor_press = None
        self.anchor_drag_cancelled = False
        self.anchor_always_visible = True
        self.anchor_hover = False
        self.anchor_panel = None
        self.anchor_cursor = self.make_anchor_cursor()
        self.anchor_whole = False
        self.anchor_flash_on = True
        self.anchor_flash = QTimer(self)
        self.anchor_flash.setInterval(360)
        self.anchor_flash.timeout.connect(self.flash_anchor)

    def flash_anchor(self):
        self.anchor_flash_on = not self.anchor_flash_on
        marker = self.anchor_marker()
        if marker is not None:
            self.update(self.marker_region(marker))

    def set_anchor_whole(self, enabled):
        if enabled == self.anchor_whole:
            return
        self.anchor_whole = enabled
        self.anchor_flash_on = True
        if enabled:
            self.anchor_flash.start()
        else:
            self.anchor_flash.stop()
        self.update()

    def set_view_anchor(self, side, point, locked):
        if (side, point, locked) == (self.anchor_side, self.anchor_point, self.anchor_locked):
            return
        self.anchor_side = side
        self.anchor_point = point
        self.anchor_locked = locked
        self.update_anchor_hover(self.mapFromGlobal(self.cursor().pos()))
        self.update()

    def keep_anchor_view(self):
        if not self.view_locked():
            return
        self.held_center = QPointF(self.current_anchor()[1])
        self.pan = QPointF()

    def pane_view(self, index):
        if index in self.independent_views:
            return self.independent_views[index]
        if self.view_locked():
            return self.zoom, QPointF(), self.current_anchor()[1]
        return self.zoom, self.pan, self.held_center

    def set_pane_synchronized(self, index, synchronized):
        if synchronized:
            self.independent_views.pop(index, None)
        elif index not in self.independent_views:
            zoom, pan, center = self.pane_view(index)
            self.independent_views[index] = (zoom, QPointF(pan), QPointF(center) if center is not None else None)
        self.update_anchor_hover(self.last)
        self.update()

    def set_pure(self, enabled):
        self.cancel_anchor_drag()
        self.pure = enabled
        self.update_anchor_hover(self.last)
        self.update()

    def set_anchor_editing(self, editing):
        self.anchor_editing = editing
        if not editing:
            self.cancel_anchor_drag()
        self.update_pointer()
        self.update()

    def set_anchor_always_visible(self, enabled):
        self.anchor_always_visible = enabled
        self.update_anchor_hover(self.mapFromGlobal(self.cursor().pos()))
        self.update()

    def update_pointer(self):
        if self.anchor_drag is not None or self.drag == "pan":
            cursor = Qt.CursorShape.ClosedHandCursor
        elif self.drag == "divider":
            cursor = Qt.CursorShape.SplitHCursor
        elif self.on_divider(self.last):
            cursor = Qt.CursorShape.SplitHCursor
        elif self.anchor_editing:
            cursor = self.anchor_cursor
        elif self.anchor_hover:
            cursor = Qt.CursorShape.OpenHandCursor
        else:
            cursor = Qt.CursorShape.ArrowCursor
        shape = cursor.shape() if isinstance(cursor, QCursor) else cursor
        if self.cursor().shape() != shape:
            self.setCursor(cursor)

    def anchor_visible(self):
        return (self.anchor_side is not None and self.anchor_side < self.count
                and self.solo in (None, self.anchor_side))

    def view_locked(self):
        return self.anchor_drag is not None or (self.anchor_locked and self.anchor_visible())

    def current_anchor(self):
        if self.anchor_drag is not None:
            side, rect = self.anchor_drag
            x = (self.last.x() - rect.left()) / rect.width()
            y = (self.last.y() - rect.top()) / rect.height()
            return side, QPointF(x, y)
        return self.anchor_side, self.anchor_point

    def cancel_anchor_drag(self):
        if self.anchor_drag is None and self.anchor_press is None:
            return
        self.anchor_drag = None
        self.anchor_press = None
        self.anchor_drag_cancelled = True
        self.update_pointer()
        self.update_anchor_hover(self.last)
        self.update()

    def image_rect(self, index):
        picture = self.pictures[index]
        if picture is None:
            return QRectF()
        return image_bounds(self.panes()[index], picture.aspect, *self.pane_view(index))

    def anchor_marker(self):
        if self.anchor_drag is None and not self.anchor_visible():
            return None
        side, point = self.current_anchor()
        if self.pure or side in self.independent_views:
            return None
        rect = self.image_rect(side)
        if rect.isEmpty():
            return None
        return rect.topLeft() + QPointF(rect.width() * point.x(), rect.height() * point.y())

    def update_anchor_hover(self, point):
        point = QPointF(point)
        marker = self.anchor_marker()
        hover = (marker is not None
                 and self.rect().contains(point.toPoint()) and (point - marker).manhattanLength() <= ANCHOR_HOVER_RADIUS)
        if hover != self.anchor_hover:
            self.anchor_hover = hover
            self.update_pointer()
            if not self.anchor_always_visible and marker is not None:
                self.update(self.marker_region(marker))

    @staticmethod
    def marker_region(point):
        radius = ANCHOR_RADIUS + 2
        return QRectF(point.x() - radius, point.y() - radius, radius * 2, radius * 2).toAlignedRect()

    def set_info_visible(self, visible):
        self.info_visible = visible
        self.update()

    def set_file_info(self, columns):
        self.file_info = columns
        self.info_tiles = [None] * MAX_PANES
        self.update()

    def set_mode(self, mode):
        self.cancel_anchor_drag()
        self.mode = mode
        self.update_pointer()
        self.update_anchor_hover(self.mapFromGlobal(self.cursor().pos()))
        self.panes_changed.emit()
        self.update()

    def set_solo(self, solo):
        self.cancel_anchor_drag()
        self.solo = solo
        self.drag = None
        self.update_pointer()
        self.update_anchor_hover(self.mapFromGlobal(self.cursor().pos()))
        self.panes_changed.emit()
        self.update()

    def reset_view(self):
        self.zoom = 1.0
        self.pan = QPointF()
        self.held_center = None
        for side in self.independent_views:
            self.independent_views[side] = (1.0, QPointF(), None)
        self.zoom_changed.emit(self.zoom)
        self.update()

    def panes(self):
        key = (self.width(), self.height(), self.count, self.columns, self.mode, self.solo)
        if getattr(self, "_pane_key", None) != key:
            self._pane_key = key
            self._panes = panes_for(QRectF(self.rect()), self.count, self.columns, self.mode == 1 or self.solo is not None)
        return self._panes

    def set_grid(self, count, columns):
        self.cancel_anchor_drag()
        self.count, self.columns = count, columns
        self.panes_changed.emit()
        self.update()

    def pane_clip(self, side):
        if self.mode != 1 or self.solo is not None:
            return self.panes()[side]
        return split_clip(QRectF(self.rect()), side, self.divider)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.cancel_anchor_drag()
        self.panes_changed.emit()

    def side(self, point):
        if self.solo is not None:
            return self.solo
        if self.mode == 1:
            return int(point.x() >= self.width() * self.divider)
        return next((i for i, pane in enumerate(self.panes()) if pane.contains(point)), None)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#16181c" if self.pure else "#343943"))
        split = self.mode == 1 and self.solo is None
        visible = range(self.count) if self.solo is None else (self.solo,)
        for index in visible:
            clip, picture = self.pane_clip(index), self.pictures[index]
            painter.save()
            painter.setClipRect(clip)
            painter.fillRect(clip, QColor("#16181c"))
            if picture is not None:
                painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, self.pane_view(index)[0] <= 1)
                painter.drawImage(self.image_rect(index), picture.image)
            elif not self.pure and clip.width() > 135:
                self.paint_empty(painter, clip, index)
            accent = QColor(VIDEO_ACCENTS[index % len(VIDEO_ACCENTS)])
            if not self.pure and self.drop_side == index:
                highlight = QColor(accent)
                highlight.setAlpha(36)
                painter.fillRect(clip, highlight)
                painter.setPen(QPen(accent, 2))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRect(clip.adjusted(1, 1, -1, -1))
            painter.restore()
        if self.pure:
            return
        if split:
            self.paint_divider(painter)
        if self.info_visible:
            for index in visible:
                values = self.file_info[index]
                if values is not None:
                    clip = self.pane_clip(index)
                    if clip.height() >= 150:
                        self.paint_file_info(painter, clip, index, values)
        if self.anchor_always_visible or self.anchor_drag is not None or self.anchor_hover:
            marker = self.anchor_marker()
            if marker is not None:
                self.paint_anchor(painter, marker, opacity=0.30 if self.anchor_flash_on else 0.12,
                                  red=self.anchor_whole)

    def divider_handle(self):
        center = QPointF(self.width() * self.divider, self.height() / 2)
        if self.view_locked():
            center.setY(center.y() - ANCHOR_RADIUS - DIVIDER_HANDLE_HEIGHT / 2 - 9)
        return QRectF(center.x() - DIVIDER_HANDLE_WIDTH / 2, center.y() - DIVIDER_HANDLE_HEIGHT / 2,
                      DIVIDER_HANDLE_WIDTH, DIVIDER_HANDLE_HEIGHT)

    def paint_divider(self, painter):
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        line = QColor("#a7d9d6")
        line.setAlphaF(0.30)
        boundary = self.width() * self.divider
        painter.setPen(QPen(line, 2))
        painter.drawLine(QPointF(boundary, 0), QPointF(boundary, self.height()))
        handle = self.divider_handle()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#a7d9d6"))
        painter.drawRoundedRect(handle, 5, 5)
        painter.setPen(QPen(QColor("#333333"), 1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        center = handle.center()
        for direction in (-1, 1):
            tip = center + QPointF(5 * direction, 0)
            painter.drawLine(center + QPointF(2 * direction, -3), tip)
            painter.drawLine(tip, center + QPointF(2 * direction, 3))
        painter.restore()

    @staticmethod
    def paint_anchor(painter, center, radius=ANCHOR_RADIUS, opacity=0.30, red=False):
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setOpacity(opacity)
        highlight = center - QPointF(radius * 0.3, radius * 0.38)
        gradient = QRadialGradient(center, radius, highlight)
        gradient.setColorAt(0, QColor("#ffe0d8" if red else "#d4ffd0"))
        gradient.setColorAt(0.46, QColor("#ff5044" if red else "#65ff74"))
        gradient.setColorAt(1, QColor("#920914" if red else "#087333"))
        painter.setBrush(gradient)
        painter.setPen(QPen(QColor("#ffc1b8" if red else "#b9ffae"), 1.2))
        painter.drawEllipse(center, radius, radius)
        painter.setOpacity(1.0)

    def make_anchor_cursor(self):
        pixmap = QPixmap(64, 64)
        pixmap.setDevicePixelRatio(2)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        for color, width in (("#16181c", 3.6), ("#ffffff", 1.5)):
            painter.setPen(QPen(QColor(color), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(QPointF(3, 11), QPointF(19, 11))
            painter.drawLine(QPointF(11, 3), QPointF(11, 19))
        self.paint_anchor(painter, QPointF(23, 22), radius=6, opacity=0.92)
        painter.end()
        return QCursor(pixmap, 11, 11)

    def paint_file_info(self, painter, clip, index, values):
        margin = 10
        width = min(190, int(clip.width() - 2 * margin))
        if width < 92:
            return
        stacked = width < 145
        row_height = 28 if stacked else 18
        media_type, fields = values
        height = 28 + row_height * len(fields)
        panel = QRectF(clip.left() + margin, clip.bottom() - height - margin, width, height)
        if self.anchor_panel is not None and self.anchor_panel.isVisible():
            tools = QRectF(self.anchor_panel.geometry())
            if panel.intersects(tools):
                panel.moveBottom(tools.top() - 6)
        pixel_ratio = self.devicePixelRatioF()
        key = (width, pixel_ratio)
        cached = self.info_tiles[index]
        if cached is None or cached[0] != key:
            tile = QPixmap(round(width * pixel_ratio), round(height * pixel_ratio))
            tile.setDevicePixelRatio(pixel_ratio)
            tile.fill(Qt.GlobalColor.transparent)
            with QPainter(tile) as overlay:
                self.paint_info_tile(overlay, index, media_type, fields, width, height, stacked, row_height)
            cached = self.info_tiles[index] = (key, tile)
        painter.save()
        painter.setClipRect(clip)
        painter.drawPixmap(panel.topLeft(), cached[1])
        painter.restore()

    @staticmethod
    def paint_info_tile(painter, index, media_type, fields, width, height, stacked, row_height):
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(QColor(0, 0, 0, 26))
        border = QColor(VIDEO_ACCENTS[index % len(VIDEO_ACCENTS)])
        border.setAlpha(95)
        painter.setPen(QPen(border, 1))
        painter.drawRoundedRect(QRectF(0.5, 0.5, width - 1, height - 1), 8, 8)
        title, text = CompareCanvas.file_info_paths(index, media_type, fields, width, stacked, row_height)
        outline = QPen(QColor(0, 0, 0, 225), 2)
        painter.strokePath(title, outline)
        painter.fillPath(title, QColor(VIDEO_ACCENTS[index % len(VIDEO_ACCENTS)]))
        painter.strokePath(text, outline)
        painter.fillPath(text, QColor("#fafafa"))

    @staticmethod
    def file_info_paths(index, media_type, fields, width, stacked, row_height):
        x, y = 10, 19
        title = QPainterPath()
        title.addText(x, y, QFont("Microsoft YaHei UI", 9, QFont.Weight.DemiBold),
                      f"{PANE_NAMES[index]}  {media_type}")
        font = QFont("Microsoft YaHei UI", 8)
        metrics = QFontMetricsF(font)
        text = QPainterPath()
        for row, (key, value) in enumerate(fields):
            baseline = y + 17 + row * row_height
            text.addText(x, baseline, font, key)
            value_x = x if stacked else x + 46
            value = metrics.elidedText(value, Qt.TextElideMode.ElideRight, width - 9 - value_x)
            text.addText(value_x, baseline + (12 if stacked else 0), font, value)
        return title, text

    def paint_empty(self, painter, clip, index):
        center = clip.center()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(VIDEO_ACCENTS[index % len(VIDEO_ACCENTS)]), 1.5))
        painter.drawRoundedRect(QRectF(center.x() - 15, center.y() - 50, 30, 24), 4, 4)
        painter.drawLine(QPointF(center.x() - 2, center.y() - 44), QPointF(center.x() + 5, center.y() - 38))
        painter.drawLine(QPointF(center.x() + 5, center.y() - 38), QPointF(center.x() - 2, center.y() - 32))
        painter.drawLine(QPointF(center.x() - 2, center.y() - 32), QPointF(center.x() - 2, center.y() - 44))
        painter.setPen(QColor("#ebebeb"))
        painter.setFont(QFont("Microsoft YaHei UI", 11, QFont.Weight.DemiBold))
        painter.drawText(QRectF(clip.x(), center.y() - 13, clip.width(), 26),
                         Qt.AlignmentFlag.AlignCenter, tr("打开图片或视频 {side}", side=PANE_NAMES[index]))
        painter.setPen(QColor("#b9b9b9"))
        painter.setFont(QFont("Microsoft YaHei UI", 9))
        painter.drawText(QRectF(clip.x(), center.y() + 17, clip.width(), 24),
                         Qt.AlignmentFlag.AlignCenter, tr("拖放文件，或双击选择"))

    def wheelEvent(self, event):
        if self.anchor_drag is not None:
            event.accept()
            return
        if not any(self.pictures):
            event.ignore()
            return
        delta = event.angleDelta().y()
        steps = delta / 120 if delta else event.pixelDelta().y() / 48
        side = self.side(event.position())
        if side is None:
            return
        independent = side in self.independent_views
        zoom, pan, center = self.pane_view(side)
        new_zoom = max(MIN_ZOOM, min(24.0, zoom * 1.2 ** steps))
        if new_zoom != zoom:
            if independent or not self.view_locked():
                pane = self.panes()[side]
                cursor = event.position() - pane.center()
                anchor = QPointF(cursor.x() / pane.width(), cursor.y() / pane.height())
                pan = anchor + (pan - anchor) * (new_zoom / zoom)
            if independent:
                self.independent_views[side] = (new_zoom, pan, center)
            else:
                self.zoom = new_zoom
                if not self.view_locked():
                    self.pan = pan
                self.zoom_changed.emit(self.zoom)
            self.update_anchor_hover(event.position())
            self.update()
        event.accept()

    def handle_right_press(self, event):
        if self.anchor_drag is not None or self.anchor_press is not None:
            self.cancel_anchor_drag()
        elif not self.anchor_drag_cancelled:
            self.play_requested.emit()
        event.accept()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.RightButton:
            self.handle_right_press(event)
            return
        if event.button() != Qt.MouseButton.LeftButton:
            return
        self.anchor_drag_cancelled = False
        self.last = event.position()
        marker = self.anchor_marker()
        on_marker = (marker is not None
                     and (self.last - marker).manhattanLength() <= ANCHOR_HOVER_RADIUS)
        if self.on_divider(self.last):
            self.drag = "divider"
            self.update_pointer()
        elif on_marker and not self.anchor_editing:
            self.anchor_press = self.last
        elif self.anchor_editing and self.anchor_side is None:
            side = self.side(self.last)
            if side is not None and self.anchor_side in (None, side):
                rect = self.image_rect(side)
                if not rect.isEmpty():
                    self.anchor_gesture_started.emit()
                    if self.anchor_editing:
                        self.anchor_drag = (side, rect)
                        self.setCursor(Qt.CursorShape.ClosedHandCursor)
                        self.update()
        else:
            side = self.side(self.last)
            if side is not None and self.pictures[side] is not None and (
                side in self.independent_views or not self.view_locked()
            ):
                self.pan_side = side
                self.drag = "pan"
                self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def on_divider(self, point):
        if self.pure or self.solo is not None or self.mode != 1 or not QRectF(self.rect()).contains(point):
            return False
        handle = self.divider_handle().adjusted(-3, -3, 3, 3)
        return handle.contains(point) or abs(point.x() - self.width() * self.divider) <= 5

    def mouseMoveEvent(self, event):
        point = event.position()
        self.last, previous = point, self.last
        if self.anchor_press is not None:
            if (point - self.anchor_press).manhattanLength() < ANCHOR_DRAG_DISTANCE:
                return
            press = self.anchor_press
            self.anchor_press = None
            self.anchor_gesture_started.emit()
            if self.anchor_side is not None and not self.anchor_drag_cancelled:
                marker = self.anchor_marker()
                rect = self.image_rect(self.anchor_side)
                self.anchor_drag = (self.anchor_side, rect.translated(press - marker))
                self.setCursor(Qt.CursorShape.ClosedHandCursor)
        if self.anchor_drag is not None:
            self.update()
        elif self.drag == "divider":
            self.divider = max(0.04, min(0.96, point.x() / self.width()))
            self.panes_changed.emit()
            self.update()
        elif self.drag == "pan":
            side = self.pan_side
            pane = self.panes()[side]
            movement = point - previous
            offset = QPointF(movement.x() / pane.width(), movement.y() / pane.height())
            if side in self.independent_views:
                zoom, pan, center = self.independent_views[side]
                self.independent_views[side] = (zoom, pan + offset, center)
            else:
                self.pan += offset
            self.update()
        self.update_anchor_hover(point)
        self.update_pointer()

    def leaveEvent(self, event):
        outside = QPointF(-100, -100)
        if self.anchor_drag is None and self.drag is None:
            self.last = outside
        self.update_anchor_hover(outside)
        self.update_pointer()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag = None
            self.anchor_press = None
            self.last = event.position()
            if self.anchor_drag_cancelled:
                self.anchor_drag_cancelled = False
                return
            if self.anchor_drag is not None:
                side, point = self.current_anchor()
                placing = self.anchor_editing
                self.anchor_drag = None
                self.anchor_placed.emit(side, point)
                if placing:
                    self.anchor_hover = False
                else:
                    self.update_anchor_hover(self.last)
                self.update_pointer()
                self.update()
                return
            self.update_anchor_hover(self.last)
            self.update_pointer()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.RightButton:
            # Qt delivers a rapid second press as a double-click event.
            self.handle_right_press(event)
            return
        if event.button() == Qt.MouseButton.LeftButton and not self.anchor_editing and not self.on_divider(event.position()):
            index = self.side(event.position())
            if index is None:
                return
            if self.solo is None and self.file_info[index] is None:
                self.open_requested.emit(index)
            else:
                self.solo_requested.emit(index)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls() and any(url.isLocalFile() for url in event.mimeData().urls()):
            self.dragMoveEvent(event)

    def dragMoveEvent(self, event):
        self.drop_side = self.side(event.position())
        event.acceptProposedAction()
        self.update()

    def dragLeaveEvent(self, event):
        self.drop_side = None
        self.update()

    def dropEvent(self, event):
        self.drop_side = None
        self.update()
        paths = [url.toLocalFile() for url in event.mimeData().urls() if url.isLocalFile()]
        side = self.side(event.position())
        if len(paths) > 1 or (paths and side is not None):
            self.files_dropped.emit(dict(enumerate(paths[:MAX_PANES])) if len(paths) >= 2 else {side: paths[0]})
            event.acceptProposedAction()
