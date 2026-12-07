import os
import sys
import time
from copy import deepcopy
from ctypes import windll
from fractions import Fraction
from pathlib import Path
from threading import Event

# The embeddable distribution's _pth excludes the script directory.
APP_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(APP_DIR))

from PySide6.QtCore import QPointF, QRectF, QSettings, QSignalBlocker, QSize, Qt, QThread, QTimer, Signal, Slot
from PySide6.QtGui import QColor, QIcon, QKeySequence, QPainter, QPainterPath, QPen, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel,
    QDialog, QDialogButtonBox, QFormLayout, QGridLayout, QMainWindow, QMessageBox, QProgressDialog,
    QPushButton, QSlider, QStyle, QToolButton, QVBoxLayout, QWidget,
)

from canvas import CompareCanvas
from audio import VideoAudio
from video import AnimationInfo, Decoder, MAX_PANES, PANE_NAMES, TIMED_INFO, VideoInfo
from view_anchor import ViewAnchor
from filters import FILTERS
from i18n import LANGUAGES, set_language, tr
from exporter import ExportPlan, ExportWorker


VERSION = "0.2.1"


STYLE = """
QWidget { background: #e4e8ec; color: #263039; font: 10pt "Microsoft YaHei UI"; }

QWidget#workspace {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #edf2f5, stop:1 #dce2eb);
}
QWidget#workspace QLabel { background: transparent; }
QLabel#name { font-weight: bold; }
QLabel#muted { color: #596671; }
QLabel#clock { font: 10pt "Consolas"; color: #344753; }
QFrame#card, QFrame#controls, QFrame#tools {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #f1f4f8, stop:1 #e4eaf0);
    border: 1px solid #c9d2dd; border-top-color: #fff;
    border-left-color: #f8fbfd; border-radius: 11px;
}
QFrame#screen {
    background: #c2cad3; border: 1px solid #aeb9c4; border-bottom-color: #f9fcff;
    border-right-color: #eef4f8; border-radius: 6px;
}
QFrame#card QLabel, QFrame#controls QLabel, QFrame#tools QLabel { background: transparent; }
QFrame#anchorTools {
    background: rgba(232, 240, 246, 232); border: 1px solid #aabfce; border-radius: 9px;
}
QFrame#anchorTools QLabel, QFrame#anchorTools QCheckBox { background: transparent; }
QFrame#anchorTools QPushButton { padding: 3px 6px; }
QFrame#paneTools { background: rgba(233, 240, 247, 210); border-radius: 6px; }
QFrame#paneTools QLabel, QFrame#paneTools QWidget#paneContent { background: transparent; }
QFrame#paneTools QToolButton { background: transparent; border: 0; padding: 2px; }
QFrame#paneTools QToolButton:hover, QFrame#paneTools QToolButton:checked { background: rgba(108, 152, 166, 84); }
QPushButton, QComboBox {
    background: qlineargradient(x1:0, y1:0, x2:0.4, y2:1, stop:0 #fff, stop:1 #dae2eb);
    border: 1px solid #bcc8d2; border-top-color: #fff; border-left-color: #f4f9fd;
    border-bottom: 2px solid #aebcc9; border-radius: 8px; padding: 6px 12px;
}
QPushButton:hover, QComboBox:hover { background: #fff; }
QPushButton#theme { padding: 0; min-width: 30px; min-height: 30px; }
QPushButton:focus, QComboBox:focus { border-color: #568c94; }
QPushButton:checked, QPushButton:pressed {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #c4dadb, stop:1 #e9f5f2);
    color: #164e52; border-color: #9dbabc;
    border-top: 2px solid #a8c2c4; border-bottom: 1px solid #f9fcff; border-right-color: #e7f3f3;
}
QPushButton#primary {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #347d80, stop:1 #286468);
    color: #fff; font-weight: bold; border-color: #245d60; border-top-color: #657583;
}
QPushButton#primary:hover { background: #397f82; }
QPushButton:disabled, QPushButton#primary:disabled, QComboBox:disabled {
    background: #e1e7ed; color: #657583; border-color: #d0d8df;
}
QComboBox { padding-right: 22px; }
QComboBox::drop-down {
    subcontrol-origin: padding; subcontrol-position: top right; width: 19px;
    border: 0; border-left: 1px solid #ccd4dc; border-top-right-radius: 7px;
    border-bottom-right-radius: 7px;
}
QComboBox QAbstractItemView {
    background: #f2f6f9; border: 1px solid #bdc9d4;
    selection-background-color: #347679; selection-color: #fff;
}
QSlider { background: transparent; }
QSlider::groove:horizontal { background: #c5cfd9; height: 6px; border-radius: 3px; }
QSlider::sub-page:horizontal { background: #657583; border-radius: 3px; }
QSlider::handle:horizontal {
    background: #2e7276; width: 14px; height: 14px; margin: -4px 0; border-radius: 7px;
}
QSlider::handle:horizontal:disabled { background: #a6b4bf; }
QFrame#card QLabel#sideA, QFrame#card QLabel#sideB {
    border-radius: 8px; font: bold 12pt "Segoe UI";
}
QFrame#card QLabel#sideA { background: #d5ece8; color: #255f5f; border: 1px solid #bbdcd6; }
QFrame#card QLabel#sideB { background: #e2e5f8; color: #4c5188; border: 1px solid #cdd3ee; }
"""


DARK_STYLE = """
QWidget { background: #242931; color: #e8eef5; }

QWidget#workspace {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #2d3540, stop:1 #21262e);
}
QLabel#muted { color: #aab7c5; }
QLabel#clock { color: #cfdee9; }
QFrame#card, QFrame#controls, QFrame#tools {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #343e4a, stop:1 #29313b);
    border-color: #191e26; border-top-color: #515e6d; border-left-color: #414e5c;
}
QFrame#screen {
    background: #1d2229; border-color: #171d23; border-bottom-color: #465460;
    border-right-color: #39434e;
}
QPushButton, QComboBox {
    background: qlineargradient(x1:0, y1:0, x2:0.35, y2:1, stop:0 #4b5868, stop:1 #303945);
    border-color: #202831; border-top-color: #647387; border-left-color: #536173;
    border-bottom-color: #151b23;
}
QPushButton:hover, QComboBox:hover { background: #4b5766; }
QPushButton:focus, QComboBox:focus { border-color: #8ebcbe; }
QPushButton:checked, QPushButton:pressed {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #1b2c34, stop:1 #31515a);
    color: #d9f4f1; border-color: #1b2c30;
    border-top-color: #141e24; border-bottom-color: #5b7d83; border-right-color: #456066;
}
QPushButton#primary {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #dae6ee, stop:1 #7fc1bc);
    color: #242931; border-color: #629f9b; border-top-color: #edf7f8;
}
QPushButton#primary:hover { background: #a3ded6; }
QPushButton:disabled, QPushButton#primary:disabled, QComboBox:disabled {
    background: #2d333d; color: #8997a5; border-color: #3a424f;
}
QComboBox::drop-down { border-left-color: #53606e; }
QComboBox QAbstractItemView {
    background: #2a313a; border-color: #4e5a68;
    selection-background-color: #3b7376; selection-color: #fff;
}
QSlider { background: transparent; }
QSlider::groove:horizontal { background: #171d23; }
QSlider::sub-page:horizontal { background: #568e91; }
QSlider::handle:horizontal { background: #a2ddd4; }
QSlider::handle:horizontal:disabled { background: #5b6977; }
QToolTip { background: #363f4a; color: #eef4f9; border: 1px solid #5b6977; }
QFrame#anchorTools {
    background: rgba(31, 42, 47, 232); border-color: #668b83;
}
QFrame#paneTools { background: rgba(32, 39, 49, 210); }

QFrame#card QLabel#sideA { background: #294147; color: #9fe4da; border-color: #436464; }
QFrame#card QLabel#sideB { background: #3a3d57; color: #c9ccfa; border-color: #555975; }
"""


def theme_icon(dark):
    pixmap = QPixmap(48, 48)
    pixmap.setDevicePixelRatio(2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    if dark:
        painter.setPen(QPen(QColor("#f1f1f1"), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawEllipse(QPointF(12, 12), 4, 4)
        for _ in range(8):
            painter.drawLine(QPointF(12, 4), QPointF(12, 6))
            painter.translate(12, 12)
            painter.rotate(45)
            painter.translate(-12, -12)
    else:
        moon = QPainterPath()
        moon.addEllipse(QPointF(12, 12.6), 7.5, 7.5)
        cutout = QPainterPath()
        cutout.addEllipse(QPointF(15.6, 9.1), 6.9, 6.9)
        painter.fillPath(moon.subtracted(cutout), QColor("#3a3a3a"))
    painter.end()
    return QIcon(pixmap)


def timestamp(seconds):
    milliseconds = max(0, round(seconds * 1000))
    seconds, milliseconds = divmod(milliseconds, 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02}.{milliseconds:03}"


def file_size(size):
    value = size
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if value < 1024 or unit == "TiB":
            return f"{size:,} B" if unit == "B" else f"{value:.2f} {unit}"
        value /= 1024


def label(value, style):
    widget = QLabel(tr(value))
    widget.setProperty("sourceText", value)
    widget.setObjectName(style)
    return widget


def button(value, action, tip=""):
    widget = QPushButton(tr(value))
    widget.setProperty("sourceText", value)
    widget.setProperty("sourceTip", tip)
    widget.setFocusPolicy(Qt.FocusPolicy.TabFocus)
    widget.clicked.connect(action)
    widget.setToolTip(tr(tip))
    return widget


class PanelShadow(QWidget):
    def __init__(self, panel):
        super().__init__()
        self.dark = True
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(5, 4, 6, 7)
        layout.addWidget(panel)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        bounds = QRectF(self.rect())
        face = bounds.adjusted(5, 4, -6, -7)
        for spread, alpha in ((4, 9), (3, 12), (2, 17), (1, 24)):
            shadow = face.translated(1, 2).adjusted(-spread, -spread, spread, spread)
            painter.setBrush(QColor(0, 0, 0, alpha if self.dark else alpha // 2))
            painter.drawRoundedRect(shadow, 11 + spread, 11 + spread)
        painter.setBrush(QColor(147, 168, 195, 25) if self.dark else QColor(255, 255, 255, 149))
        painter.drawRoundedRect(face.adjusted(-2, -2, 0, 0), 12, 12)


class Timeline(QSlider):
    edit_started = Signal()
    edit_finished = Signal()
    divisions = 1_000_000

    def __init__(self):
        super().__init__(Qt.Orientation.Horizontal)
        self.setRange(0, self.divisions)
        self.setFixedHeight(24)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAccessibleName("共享视频时间轴")
        self.keyframes = ()

    def set_keyframes(self, times, duration):
        marks = tuple(time / duration for time in times if 0 <= time <= duration) if duration else ()
        if marks != self.keyframes:
            self.keyframes = marks
            self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self.keyframes:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#60c47a"))
        for mark in self.keyframes:
            x = 7 + max(1, self.width() - 14) * mark
            diamond = QPainterPath()
            diamond.moveTo(x, 0)
            diamond.lineTo(x + 4, 3)
            diamond.lineTo(x, 6)
            diamond.lineTo(x - 4, 3)
            diamond.closeSubpath()
            painter.drawPath(diamond)

    def update_from_mouse(self, event):
        fraction = (event.position().x() - 7) / max(1, self.width() - 14)
        self.setValue(round(fraction * self.maximum()))

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.setSliderDown(True)
            self.edit_started.emit()
            self.update_from_mouse(event)

    def mouseMoveEvent(self, event):
        if self.isSliderDown():
            self.update_from_mouse(event)

    def mouseReleaseEvent(self, event):
        if self.isSliderDown() and event.button() == Qt.MouseButton.LeftButton:
            self.update_from_mouse(event)
            self.setSliderDown(False)
            self.edit_finished.emit()

    def wheelEvent(self, event):
        event.ignore()


class Window(QMainWindow):
    request = Signal(object)
    stop_decoder = Signal()

    def __init__(self):
        super().__init__()
        self.settings = QSettings("VideoCompare", "Desktop")
        self.language = self.settings.value("language", "zh-CN")
        if self.language not in LANGUAGES:
            self.language = "zh-CN"
        set_language(self.language)
        self.setWindowTitle(tr("图片与视频对比"))
        self.resize(1240, 780)
        self.setMinimumSize(820, 550)
        self.info = (None,) * MAX_PANES
        self.count = 2
        self.filter_mode = 0
        self.export_worker = None
        self.export_progress = None
        self.close_after_export = False
        self.position = 0.0
        self.duration = 0.0
        self.speed = 1.0
        self.playing = False
        self.anchor = 0.0
        self.anchor_clock = 0.0
        self.revision = 0
        self.busy = False
        self.active_kind = None
        self.pending = None
        self.opening = False
        self.scrubbing = False
        self.scrub_duration = 0.0
        self.scrub_cancel = None
        self.scrub_start_revision = 0
        self.resume_after_scrub = False
        self.image_view_position = None
        self.dark_theme = True
        self.closing = False
        self.audio = [VideoAudio(self) for _ in PANE_NAMES]
        self.shadows = []
        self.build()
        self.apply_theme()
        self.thread = QThread(self)
        self.decoder = Decoder()
        self.decoder.moveToThread(self.thread)
        self.request.connect(self.decoder.run)
        self.stop_decoder.connect(self.decoder.shutdown)
        self.decoder.ready.connect(self.receive)
        self.decoder.closed.connect(self.thread.quit)
        self.thread.finished.connect(self.decoder.deleteLater)
        self.thread.finished.connect(self.close)
        self.thread.start()
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.setInterval(8)
        self.timer.timeout.connect(self.dispatch)
        self.preview_timer = QTimer(self)
        self.preview_timer.setSingleShot(True)
        self.preview_timer.setInterval(32)
        self.preview_timer.timeout.connect(self.request_preview)
        self.refresh_controls()

    def build(self):
        central = QWidget(objectName="workspace")
        layout = QVBoxLayout(central)
        layout.setContentsMargins(15, 15, 15, 14)
        layout.setSpacing(4)
        self.setCentralWidget(central)
        header = QHBoxLayout()
        header.addStretch()
        self.modes = QButtonGroup(self)
        for index, name in enumerate(("并排", "分割")):
            choice = button(name, lambda checked, value=index: self.select_mode(value))
            choice.setCheckable(True)
            self.modes.addButton(choice, index)
            header.addWidget(choice)
        self.modes.button(0).setChecked(True)
        self.swap_button = button("⇄  互换", self.swap_files, "交换左右文件，A / B 窗口编号不变")
        header.addWidget(self.swap_button)
        header.addSpacing(8)
        header.addWidget(button("打开文件…", self.choose_pair, "Ctrl+O"))
        self.clear_button = button("清空文件", self.clear_files, "卸载所有图片和视频")
        header.addWidget(self.clear_button)
        self.export_button = button("导出", self.export_video)
        header.addWidget(self.export_button)
        header.addWidget(button("关于", self.show_about))
        self.grid_picker = QComboBox()
        self.grid_picker.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.grid_picker.setAccessibleName(tr("窗口数量"))
        for count in range(2, MAX_PANES + 1):
            self.grid_picker.addItem(tr("{count} 路", count=count), count)
        self.grid_picker.currentIndexChanged.connect(self.change_grid)
        header.addWidget(self.grid_picker)
        self.columns_picker = QComboBox()
        self.columns_picker.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.columns_picker.setAccessibleName(tr("网格列数"))
        for index, name in enumerate(("自动布局", "单列", "两列", "三列")):
            self.columns_picker.addItem(tr(name), index)
        self.columns_picker.currentIndexChanged.connect(self.change_grid)
        header.addWidget(self.columns_picker)
        self.language_picker = QComboBox()
        self.language_picker.setAccessibleName(tr("界面语言"))
        for code, name in LANGUAGES.items():
            self.language_picker.addItem(name, code)
        self.language_picker.setCurrentIndex(self.language_picker.findData(self.language))
        self.language_picker.currentIndexChanged.connect(self.change_language)
        header.addWidget(self.language_picker)
        self.theme_button = button("", self.toggle_theme)
        self.theme_button.setObjectName("theme")
        self.theme_button.setIconSize(QSize(20, 20))
        header.addWidget(self.theme_button)
        header.addStretch()
        layout.addLayout(header)

        screen = QFrame(objectName="screen")
        screen_layout = QVBoxLayout(screen)
        screen_layout.setContentsMargins(4, 4, 4, 4)
        self.canvas = CompareCanvas()
        self.canvas.files_dropped.connect(self.open_files)
        self.canvas.open_requested.connect(self.choose)
        self.canvas.solo_requested.connect(self.toggle_solo)
        self.canvas.play_requested.connect(self.toggle_play)
        self.canvas.anchor_gesture_started.connect(self.begin_anchor_gesture)
        self.canvas.anchor_placed.connect(self.place_anchor)
        self.view_anchor = ViewAnchor()
        self.build_pane_tools()
        self.canvas.panes_changed.connect(self.position_pane_tools)
        screen_layout.addWidget(self.canvas)
        layout.addWidget(self.with_shadow(screen), 1)

        tools = QFrame(objectName="tools")
        tools_row = QHBoxLayout(tools)
        tools_row.setContentsMargins(12, 4, 10, 4)
        tools_row.setSpacing(10)
        tools_row.addWidget(label("工具", "muted"))
        self.info_button = button("文件信息", self.canvas.set_info_visible, "显示或隐藏图片与视频的信息")
        self.info_button.setCheckable(True)
        self.info_button.setChecked(self.canvas.info_visible)
        tools_row.addWidget(self.info_button)
        self.pure_button = button("纯净模式", self.toggle_pure, "隐藏预览画面上的所有控件和标记")
        self.pure_button.setCheckable(True)
        tools_row.addWidget(self.pure_button)
        self.anchor_edit = button("添加锚点", self.edit_anchor, "在素材所在窗口点选锚点位置")
        self.anchor_edit.setCheckable(True)
        tools_row.addWidget(self.anchor_edit)
        self.filter_picker = QComboBox()
        self.filter_picker.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.filter_picker.setAccessibleName(tr("观察滤镜"))
        self.filter_picker.setToolTip(tr("两路及多路画面应用同一个滤镜"))
        for name in FILTERS:
            self.filter_picker.addItem(tr(name))
        self.filter_picker.currentIndexChanged.connect(self.change_filter)
        tools_row.addWidget(self.filter_picker)
        self.anchor_tools = QFrame(self.canvas, objectName="anchorTools")
        self.anchor_tools.hide()
        self.canvas.anchor_panel = self.anchor_tools
        self.canvas.panes_changed.connect(self.position_anchor_panel)
        panel_layout = QVBoxLayout(self.anchor_tools)
        panel_layout.setContentsMargins(8, 5, 8, 5)
        panel_layout.setSpacing(3)
        settings = QHBoxLayout()
        settings.setSpacing(7)
        self.anchor_status = label("", "muted")
        settings.addWidget(self.anchor_status)
        settings.addStretch()
        self.anchor_display = QCheckBox(tr("显示锚点"))
        self.anchor_display.setProperty("sourceText", "显示锚点")
        self.anchor_display.setChecked(True)
        self.anchor_display.setProperty("sourceTip", "勾选时始终显示绿圆。取消勾选后，鼠标靠近才显示")
        self.anchor_display.setToolTip(tr(self.anchor_display.property("sourceTip")))
        self.anchor_display.toggled.connect(self.canvas.set_anchor_always_visible)
        settings.addWidget(self.anchor_display)
        panel_layout.addLayout(settings)
        self.anchor_whole = QCheckBox(tr("锚点整段改变"))
        self.anchor_whole.setProperty("sourceText", "锚点整段改变")
        self.anchor_whole.setProperty("sourceTip", "在任意时刻拖动可平移所有关键帧")
        self.anchor_whole.setToolTip(tr(self.anchor_whole.property("sourceTip")))
        self.anchor_whole.toggled.connect(self.refresh_anchor_tools)
        panel_layout.addWidget(self.anchor_whole)
        anchor_row = QGridLayout()
        anchor_row.setSpacing(4)
        self.anchor_previous = button("‹", lambda: self.jump_anchor(-1), "上一个关键帧")
        self.anchor_next = button("›", lambda: self.jump_anchor(1), "下一个关键帧")
        self.anchor_previous.setAccessibleName(tr("上一个关键帧"))
        self.anchor_next.setAccessibleName(tr("下一个关键帧"))
        self.anchor_remove_key = button("删关键帧", self.remove_anchor_key)
        self.anchor_toggle = button("暂停锚定", self.toggle_anchor)
        self.anchor_delete = button("删除锚点", self.delete_anchor)
        anchor_row.addWidget(self.anchor_previous, 0, 0)
        anchor_row.addWidget(self.anchor_next, 0, 1)
        anchor_row.addWidget(self.anchor_remove_key, 0, 2, 1, 2)
        anchor_row.addWidget(self.anchor_toggle, 1, 0, 1, 2)
        anchor_row.addWidget(self.anchor_delete, 1, 2, 1, 2)
        panel_layout.addLayout(anchor_row)
        tools_row.addStretch()
        layout.addWidget(self.with_shadow(tools))

        controls = QFrame(objectName="controls")
        controls_layout = QVBoxLayout(controls)
        controls_layout.setContentsMargins(13, 8, 13, 11)
        controls_layout.setSpacing(5)
        self.timeline = Timeline()
        self.timeline.edit_started.connect(self.begin_scrub)
        self.timeline.valueChanged.connect(self.scrub_to)
        self.timeline.edit_finished.connect(self.end_scrub)
        controls_layout.addWidget(self.timeline)
        row = QHBoxLayout()
        row.addStretch()
        self.first_button = button("", lambda: self.seek(0.0), "跳转到第一帧")
        self.last_button = button("", self.jump_last, "跳转到最后一帧")
        for widget, icon in ((self.first_button, QStyle.StandardPixmap.SP_MediaSkipBackward),
                             (self.last_button, QStyle.StandardPixmap.SP_MediaSkipForward)):
            widget.setIcon(self.style().standardIcon(icon))
            widget.setAccessibleName(widget.toolTip())
            widget.setFixedWidth(44)
        self.play_button = button("播放", self.toggle_play, "空格")
        self.play_button.setObjectName("primary")
        self.play_button.setFixedWidth(82)
        self.previous_button = button("上一帧", lambda: self.step("previous"), "←")
        self.next_button = button("下一帧", lambda: self.step("next"), "→")
        self.previous_button.setFixedWidth(106)
        self.next_button.setFixedWidth(106)
        row.addWidget(self.first_button)
        row.addWidget(self.previous_button)
        row.addWidget(self.play_button)
        row.addWidget(self.next_button)
        row.addWidget(self.last_button)
        row.addStretch()
        controls_layout.addLayout(row)
        row = QHBoxLayout()
        self.clock = label("", "clock")
        row.addSpacing(6)
        row.addWidget(self.clock)
        row.addStretch()
        self.loop_button = button("循环开", self.toggle_loop, "到达对比终点后从头继续播放")
        self.loop_button.setCheckable(True)
        self.loop_button.setChecked(True)
        row.addWidget(self.loop_button)
        self.rate = QComboBox()
        for speed in (0.25, 0.5, 1.0, 1.5, 2.0):
            self.rate.addItem(f"{speed:g}×", speed)
        self.rate.setAccessibleName(tr("播放速度"))
        self.rate.setCurrentIndex(2)
        self.rate.currentIndexChanged.connect(self.change_speed)
        row.addWidget(self.rate)
        self.zoom_button = button(tr("适应 {value}%", value="100"), self.canvas.reset_view, "R · 重置缩放和平移")
        self.zoom_button.setProperty("sourceText", "")
        self.zoom_button.setMinimumWidth(111)
        self.canvas.zoom_changed.connect(self.update_zoom)
        row.addWidget(self.zoom_button)
        controls_layout.addLayout(row)
        layout.addWidget(self.with_shadow(controls))
        footer = QHBoxLayout()
        self.status = label("选择或拖入图片、视频开始", "muted")
        self.status.setSizePolicy(self.status.sizePolicy().Policy.Ignored, self.status.sizePolicy().Policy.Fixed)
        footer.addWidget(self.status, 1)
        footer.addWidget(label("滚轮缩放  ·  拖动平移  ·  双击切换单路  ·  右键播放/暂停", "muted"))
        layout.addLayout(footer)

        for key, action in (
            ("Ctrl+O", self.choose_pair), ("Space", self.toggle_play),
            ("Left", lambda: self.step("previous")), ("Right", lambda: self.step("next")),
            ("Home", lambda: self.seek(0.0)), ("End", self.jump_last),
            ("R", self.canvas.reset_view),
            ("Escape", lambda: self.edit_anchor(False)),
            ("[", lambda: self.jump_anchor(-1)), ("]", lambda: self.jump_anchor(1)),
        ):
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.activated.connect(action)
            if key == "Space":
                shortcut.setAutoRepeat(False)
        self.update_clock()

    def toggle_theme(self):
        self.dark_theme = not self.dark_theme
        self.apply_theme()

    def show_about(self):
        QMessageBox.about(self, tr("关于"), f"{tr('图片与视频对比')}\n\n"
                          f"{tr('版本')} {VERSION}\n{tr('作者')}：和鸣AIGC")

    def export_video(self):
        if self.export_worker is not None or self.opening or self.scrubbing:
            return
        videos = {index: info for index, info in enumerate(self.info[:self.count]) if isinstance(info, TIMED_INFO)}
        if not videos:
            return
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("导出视频"))
        form = QFormLayout(dialog)
        scope = QComboBox()
        if self.duration > 0:
            scope.addItem(tr("当前对比画面"), -1)
        for index, info in videos.items():
            scope.addItem(f"{PANE_NAMES[index]} · {Path(info.path).name}", index)
        scope.setMaximumWidth(440)
        form.addRow(tr("导出范围"), scope)
        container = QComboBox()
        container.addItems(["MP4", "MOV", "AVI"])
        form.addRow(tr("封装格式"), container)
        codec = QComboBox()
        form.addRow(tr("视频编码"), codec)

        def update_codecs():
            previous = codec.currentText()
            codec.clear()
            codec.addItems(["H.264"] if container.currentText() == "AVI" else ["H.264", "H.265"])
            if codec.findText(previous) >= 0:
                codec.setCurrentText(previous)
        update_codecs()
        container.currentIndexChanged.connect(update_codecs)
        sound = QComboBox()
        form.addRow(tr("导出音轨"), sound)

        def update_sound():
            sound.clear()
            sound.addItem(tr("无音轨"), -1)
            selected = scope.currentData()
            for index, info in videos.items():
                if info.has_audio and (selected == index or selected == -1 and self.canvas.solo in (None, index)):
                    sound.addItem(f"{PANE_NAMES[index]} · {Path(info.path).name}", index)
            if selected != -1 and sound.count() > 1:
                sound.setCurrentIndex(1)
        update_sound()
        scope.currentIndexChanged.connect(update_sound)
        note = QLabel(tr("当前画面导出包含布局、缩放、锚定和滤镜。单路导出使用原画构图并应用滤镜。"))
        note.setWordWrap(True)
        form.addRow(note)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText(tr("导出"))
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(tr("取消"))
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        if not dialog.exec():
            return
        extension = container.currentText().lower()
        path, _ = QFileDialog.getSaveFileName(self, tr("导出视频"), f"comparison.{extension}",
                                             f"{extension.upper()} (*.{extension})")
        if not path:
            return
        destination = Path(path).with_suffix(f".{extension}")
        if any(info and destination.resolve() == Path(info.path).resolve() for info in self.info):
            QMessageBox.warning(self, tr("导出视频"), tr("输出文件不能覆盖已加载的素材。"))
            return
        if destination.exists() and Path(path) != destination:
            if QMessageBox.question(self, tr("导出视频"), tr("覆盖现有输出文件？")) != QMessageBox.StandardButton.Yes:
                return
        self.pause()
        self.resume_after_scrub = False
        index = scope.currentData()
        comparison = index == -1
        audio_side = sound.currentData()
        if comparison:
            sources = {i: info.path for i, info in enumerate(self.info[:self.count])
                       if info and self.canvas.solo in (None, i)}
            rate = max((videos[i].fps for i in sources if i in videos), default=30)
            duration = self.duration
            size = (self.canvas.width(), self.canvas.height())
        else:
            info = videos[index]
            sources = {0: info.path}
            rate, duration = info.fps, info.duration
            size = (info.width, info.height)
            audio_side = 0 if audio_side == index else -1
        size = tuple(max(2, dimension + dimension % 2) for dimension in size)
        plan = ExportPlan(
            destination, extension, "libx264" if codec.currentText() == "H.264" else "libx265",
            Fraction(rate or 30).limit_denominator(1001), size, duration, sources,
            count=self.count if comparison else 1,
            columns=self.canvas.columns if comparison else 0,
            split=comparison and self.canvas.mode == 1 and self.canvas.solo is None,
            divider=self.canvas.divider, solo=self.canvas.solo if comparison else None,
            zoom=self.canvas.zoom if comparison else 1,
            pan=QPointF(self.canvas.pan) if comparison else QPointF(),
            anchor=deepcopy(self.view_anchor) if comparison and self.canvas.view_locked() else None,
            held_center=self.canvas.held_center if comparison else None,
            independent_views=deepcopy(self.canvas.independent_views) if comparison else {},
            filter_mode=self.filter_mode, audio_side=audio_side,
        )
        progress = self.export_progress = QProgressDialog(tr("正在导出视频…"), tr("取消"), 0, 100, self)
        progress.setWindowTitle(tr("导出视频"))
        progress.setWindowModality(Qt.WindowModality.WindowModal)
        progress.setAutoClose(False)
        progress.setMinimumDuration(0)
        progress.setValue(0)
        worker = self.export_worker = ExportWorker(plan, self)
        progress.canceled.connect(worker.cancelled.set)
        worker.progress.connect(progress.setValue)
        worker.result.connect(self.finish_export)
        worker.finished.connect(worker.deleteLater)
        worker.start()
        self.refresh_controls()

    @Slot(str, str)
    def finish_export(self, status, detail):
        self.export_progress.reset()
        self.export_progress.deleteLater()
        self.export_progress = None
        self.export_worker = None
        if self.close_after_export:
            self.close()
            return
        self.refresh_controls()
        if status == "ok":
            QMessageBox.information(self, tr("导出完成"), detail)
        elif status == "error":
            QMessageBox.warning(self, tr("导出失败"), detail)

    def build_pane_tools(self):
        self.cards = []
        self.audio_controls = []
        self.pane_tools = []
        self.pane_sync = []
        self.pane_clear = []
        for index, side in enumerate(PANE_NAMES):
            panel = QFrame(self.canvas, objectName="paneTools")
            row = QHBoxLayout(panel)
            row.setContentsMargins(4, 2, 4, 2)
            row.setSpacing(4)
            expand = QToolButton()
            expand.setText(side)
            expand.setCheckable(True)
            expand.setProperty("sourceTip", "展开或收起窗口控件")
            expand.setToolTip(tr(expand.property("sourceTip")))
            row.addWidget(expand)
            content = QWidget(objectName="paneContent")
            inner = QHBoxLayout(content)
            inner.setContentsMargins(0, 0, 0, 0)
            inner.setSpacing(4)
            name = label("未选择文件", "name")
            name.setSizePolicy(name.sizePolicy().Policy.Ignored, name.sizePolicy().Policy.Fixed)
            inner.addWidget(name, 1)
            sound = QToolButton()
            sound.setCheckable(True)
            sound.clicked.connect(lambda checked, value=index: self.toggle_audio(value, checked))
            inner.addWidget(sound)
            volume = QSlider(Qt.Orientation.Horizontal)
            volume.setRange(0, 100)
            volume.setValue(70)
            volume.setFixedWidth(45)
            volume.valueChanged.connect(
                lambda level, slider=volume, value=index: self.set_volume(self.audio[value], slider, level)
            )
            inner.addWidget(volume)
            choose = QToolButton()
            choose.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_DialogOpenButton))
            choose.setProperty("sourceTip", "选择文件")
            choose.setToolTip(tr("选择文件"))
            choose.clicked.connect(lambda checked, value=index: self.choose(value))
            inner.addWidget(choose)
            sync = QToolButton()
            sync.setCheckable(True)
            sync.setChecked(True)
            sync.clicked.connect(lambda checked, value=index: self.set_pane_synchronized(value, checked))
            inner.addWidget(sync)
            clear = QToolButton()
            clear.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_DialogCloseButton))
            clear.setProperty("sourceTip", "清除此窗口的素材")
            clear.setToolTip(tr("清除此窗口的素材"))
            clear.setAccessibleName(clear.toolTip())
            clear.clicked.connect(lambda checked, value=index: self.clear_pane(value))
            inner.addWidget(clear)
            row.addWidget(content, 1)
            content.hide()
            expand.toggled.connect(self.position_pane_tools)
            audio = self.audio[index]
            audio.failed.connect(lambda message, source=audio: self.audio_failed(self.audio.index(source), message))
            self.cards.append(name)
            self.audio_controls.append((sound, volume))
            self.pane_tools.append((panel, expand, content))
            self.pane_sync.append(sync)
            self.pane_clear.append(clear)
            self.update_pane_sync(index)
            self.update_sound_control(index)
            self.set_volume(audio, volume, 70)

    def position_pane_tools(self):
        for index, (panel, expand, content) in enumerate(self.pane_tools):
            visible = not self.canvas.pure and index < self.canvas.count and self.canvas.solo in (None, index)
            if visible:
                clip = self.canvas.pane_clip(index)
                visible = clip.width() >= 32
                if visible:
                    content.setVisible(expand.isChecked() and clip.width() >= 165)
                    width = min(380, int(clip.width()) - 8) if not content.isHidden() else 31
                    panel.setGeometry(round(clip.left()) + 4, round(clip.top()) + 4, width, 30)
            panel.setVisible(visible)
        self.position_anchor_panel()

    def toggle_pure(self, enabled):
        if enabled:
            self.edit_anchor(False)
        self.canvas.set_pure(enabled)
        self.position_pane_tools()
        self.refresh_anchor_tools()

    def set_pane_synchronized(self, index, synchronized):
        self.canvas.set_pane_synchronized(index, synchronized)
        self.update_pane_sync(index)

    def update_pane_sync(self, index):
        sync = self.pane_sync[index]
        synchronized = index not in self.canvas.independent_views
        sync.setChecked(synchronized)
        sync.setText("🔒" if synchronized else "🔓")
        sync.setToolTip(tr("解锁此窗口的缩放和平移" if synchronized else "恢复此窗口的同步缩放和平移"))
        sync.setAccessibleName(sync.toolTip())

    def change_grid(self, index):
        if self.opening or self.scrubbing:
            return
        self.set_grid(self.grid_picker.currentData())

    def set_grid(self, count, refresh=True):
        resume = self.playing or self.resume_after_scrub
        self.pause()
        self.count = count
        if count != 2:
            self.modes.button(0).setChecked(True)
            self.canvas.set_mode(0)
        target = self.position
        if self.canvas.solo is not None and self.canvas.solo >= count:
            if self.image_view_position is not None:
                target, self.image_view_position = self.image_view_position, None
            self.canvas.set_solo(None)
        with QSignalBlocker(self.grid_picker):
            self.grid_picker.setCurrentIndex(self.grid_picker.findData(count))
        self.canvas.set_grid(count, self.columns_picker.currentData())
        if refresh:
            self.resume_after_scrub = resume
            self.queue("seek", target)
            self.refresh_controls()

    def change_filter(self, mode):
        self.filter_mode = mode
        if not self.playing and not self.opening and not self.scrubbing and any(self.info):
            self.resume_after_scrub = False
            self.queue("filter", self.position)

    def change_language(self, index):
        self.language = self.language_picker.itemData(index)
        set_language(self.language)
        self.settings.setValue("language", self.language)
        self.setWindowTitle(tr("图片与视频对比"))
        for widget in self.findChildren(QWidget):
            source = widget.property("sourceText")
            if source:
                widget.setText(tr(source))
            tip = widget.property("sourceTip")
            if tip:
                widget.setToolTip(tr(tip))
        for index in range(self.grid_picker.count()):
            self.grid_picker.setItemText(index, tr("{count} 路", count=self.grid_picker.itemData(index)))
        for index, name in enumerate(("自动布局", "单列", "两列", "三列")):
            self.columns_picker.setItemText(index, tr(name))
        for index, name in enumerate(FILTERS):
            self.filter_picker.setItemText(index, tr(name))
        self.filter_picker.setAccessibleName(tr("观察滤镜"))
        self.filter_picker.setToolTip(tr("两路及多路画面应用同一个滤镜"))
        self.language_picker.setAccessibleName(tr("界面语言"))
        self.grid_picker.setAccessibleName(tr("窗口数量"))
        self.columns_picker.setAccessibleName(tr("网格列数"))
        self.rate.setAccessibleName(tr("播放速度"))
        self.timeline.setAccessibleName(tr("共享视频时间轴"))
        self.first_button.setAccessibleName(self.first_button.toolTip())
        self.last_button.setAccessibleName(self.last_button.toolTip())
        self.anchor_previous.setAccessibleName(self.anchor_previous.toolTip())
        self.anchor_next.setAccessibleName(self.anchor_next.toolTip())
        self.update_theme_button()
        self.toggle_loop(self.loop_button.isChecked())
        self.update_zoom(self.canvas.zoom)
        for index, (_, volume) in enumerate(self.audio_controls):
            self.set_volume(self.audio[index], volume, volume.value())
            self.update_sound_control(index)
            self.update_pane_sync(index)
            self.pane_clear[index].setAccessibleName(self.pane_clear[index].toolTip())
        self.update_cards()
        self.update_status()
        self.refresh_controls()
        self.centralWidget().layout().activate()

    def with_shadow(self, panel):
        shadow = PanelShadow(panel)
        self.shadows.append(shadow)
        return shadow

    def apply_theme(self):
        QApplication.instance().setStyleSheet(STYLE + (DARK_STYLE if self.dark_theme else ""))
        for shadow in self.shadows:
            shadow.dark = self.dark_theme
            shadow.update()
        self.update_theme_button()

    def update_zoom(self, zoom):
        value = f"{zoom * 100:.1f}".removesuffix(".0")
        self.zoom_button.setText(tr("适应 {value}%", value=value))

    def edit_anchor(self, enabled):
        if enabled:
            if self.opening or self.scrubbing or self.view_anchor.side is not None or not any(self.canvas.pictures):
                self.anchor_edit.setChecked(False)
                return
            self.pause()
            self.resume_after_scrub = False
        self.anchor_edit.setChecked(enabled)
        self.canvas.set_anchor_editing(enabled)
        self.refresh_anchor_tools()

    def begin_anchor_gesture(self):
        if self.opening or self.scrubbing or self.active_kind not in (None, "play"):
            self.edit_anchor(False)
            self.canvas.anchor_drag_cancelled = True
            return
        self.pause()
        self.resume_after_scrub = False

    def anchor_time(self, side):
        if side is None or side >= self.canvas.count or self.canvas.solo not in (None, side):
            return None
        picture = self.canvas.pictures[side]
        if picture is None:
            return None
        return picture.time if picture.time is not None else 0.0

    def place_anchor(self, side, point):
        time = self.anchor_time(side)
        if time is None or self.opening or self.scrubbing:
            return
        if self.anchor_whole.isChecked() and self.view_anchor.side == side:
            self.view_anchor.translate(time, point)
        else:
            self.view_anchor.set_point(side, time, point)
        self.update_view_anchor()
        self.edit_anchor(False)

    def update_view_anchor(self):
        anchor = self.view_anchor
        time = self.anchor_time(anchor.side)
        if time is None and self.canvas.anchor_side is not None:
            self.canvas.set_view_anchor(None, None, False)
        elif time is not None:
            self.canvas.set_view_anchor(anchor.side, anchor.point_at(time), anchor.active)

    def refresh_anchor_tools(self):
        anchor = self.view_anchor
        exists = anchor.side is not None
        time = self.anchor_time(anchor.side)
        self.canvas.set_anchor_whole(exists and self.anchor_whole.isChecked() and time is not None)
        self.anchor_edit.setEnabled(not self.canvas.pure and not exists and any(self.canvas.pictures) and not self.opening)
        if exists:
            is_video = isinstance(self.info[anchor.side], TIMED_INFO)
            self.anchor_previous.setVisible(is_video)
            self.anchor_next.setVisible(is_video)
            self.anchor_remove_key.setVisible(is_video)
            self.anchor_whole.setVisible(is_video)
            self.anchor_whole.setEnabled(not self.opening and not self.scrubbing)
            self.anchor_previous.setEnabled(time is not None and anchor.times[0] < time)
            self.anchor_next.setEnabled(time is not None and anchor.times[-1] > time)
            self.anchor_remove_key.setEnabled(time in anchor.times)
            self.anchor_toggle.setText(tr("暂停锚定" if anchor.active else "恢复锚定"))
            self.anchor_status.setText(tr("{side} · {count} 个关键帧", side=PANE_NAMES[anchor.side], count=len(anchor.times))
                                       if is_video else tr("{side} · 图片锚点", side=PANE_NAMES[anchor.side]))
        self.position_anchor_panel()
        visible = exists and anchor.side < self.count and self.canvas.solo in (None, anchor.side)
        self.timeline.set_keyframes(anchor.times if visible else (), self.duration)

    def position_anchor_panel(self):
        side = self.view_anchor.side
        visible = not self.canvas.pure and side is not None and side < self.canvas.count and self.canvas.solo in (None, side)
        if visible:
            clip = self.canvas.pane_clip(side)
            self.anchor_tools.adjustSize()
            x = round(clip.center().x() - self.anchor_tools.width() / 2)
            x = max(4, min(x, self.canvas.width() - self.anchor_tools.width() - 4))
            self.anchor_tools.move(x, self.canvas.height() - self.anchor_tools.height() - 10)
        if self.anchor_tools.isHidden() == visible:
            self.anchor_tools.setVisible(visible)
            self.canvas.update()

    def toggle_anchor(self):
        if self.view_anchor.side is not None:
            if self.view_anchor.active:
                self.canvas.keep_anchor_view()
            self.view_anchor.active = not self.view_anchor.active
            if not self.view_anchor.active:
                self.edit_anchor(False)
            self.update_view_anchor()
            self.refresh_anchor_tools()

    def jump_anchor(self, direction):
        anchor = self.view_anchor
        time = self.anchor_time(anchor.side)
        if time is None:
            return
        times = anchor.times if direction > 0 else reversed(anchor.times)
        target = next((value for value in times if (value - time) * direction > 0), None)
        if target is not None:
            self.seek(target)

    def remove_anchor_key(self):
        time = self.anchor_time(self.view_anchor.side)
        if time not in self.view_anchor.times:
            return
        self.view_anchor.remove(time)
        if not self.view_anchor.times:
            self.delete_anchor()
        else:
            self.update_view_anchor()
            self.refresh_anchor_tools()

    def delete_anchor(self):
        self.canvas.keep_anchor_view()
        self.view_anchor = ViewAnchor()
        self.anchor_whole.setChecked(False)
        self.edit_anchor(False)
        self.update_view_anchor()

    def swap_files(self):
        if not any(self.info[:2]) or self.opening or self.scrubbing or self.closing or self.count != 2:
            return
        self.resume_after_scrub = self.playing or self.resume_after_scrub
        self.pause()
        self.canvas.cancel_anchor_drag()
        if self.canvas.solo is not None:
            self.canvas.set_solo(1 - self.canvas.solo)
        self.opening = True
        self.queue("swap", self.position)
        self.refresh_controls()

    def select_mode(self, mode):
        self.canvas.set_mode(mode)
        if self.canvas.solo is not None:
            self.toggle_solo(self.canvas.solo)

    def toggle_solo(self, index):
        if self.opening or self.scrubbing or self.closing:
            return
        resume = self.playing or self.resume_after_scrub
        self.pause()
        target = self.position
        if self.canvas.solo is None:
            if not isinstance(self.info[index], TIMED_INFO):
                self.image_view_position = target
            self.canvas.set_solo(index)
        else:
            if self.image_view_position is not None:
                target = self.image_view_position
                self.image_view_position = None
            self.canvas.set_solo(None)
        self.resume_after_scrub = resume
        self.queue("seek", target)

    def toggle_loop(self, enabled):
        self.loop_button.setText(tr("循环开" if enabled else "循环关"))

    @staticmethod
    def set_volume(audio, slider, level):
        audio.output.setVolume(level / 100)
        slider.setToolTip(tr("音量 {level}%", level=level))

    def toggle_audio(self, index, enabled):
        audio = self.audio[index]
        audio.enabled = enabled
        self.update_sound_control(index)
        if enabled and self.playing and index < self.count and self.canvas.solo in (None, index):
            audio.play(self.playback_time(), self.speed)
        elif not enabled:
            audio.pause()

    def update_sound_control(self, index):
        sound, volume = self.audio_controls[index]
        info = self.info[index]
        enabled = self.audio[index].enabled
        has_audio = bool(info and info.has_audio)
        icon = QStyle.StandardPixmap.SP_MediaVolume if enabled else QStyle.StandardPixmap.SP_MediaVolumeMuted
        sound.setIcon(self.style().standardIcon(icon))
        tip = tr(("关闭声音" if enabled else "开启声音") if has_audio else "没有可播放的音轨")
        sound.setToolTip(tip)
        sound.setAccessibleName(f"{PANE_NAMES[index]} · {tip}")
        volume.setAccessibleName(tr("{side} 音量", side=PANE_NAMES[index]))
        sound.setEnabled(has_audio and not self.opening)
        volume.setEnabled(has_audio and not self.opening)

    def audio_failed(self, index, message):
        if self.closing:
            return
        sound, _ = self.audio_controls[index]
        if sound.isChecked():
            sound.setChecked(False)
            self.toggle_audio(index, False)
        sound.setToolTip(tr("无法播放音轨：{message}", message=message))

    def update_theme_button(self):
        target = tr("切换到亮色主题" if self.dark_theme else "切换到暗色主题")
        self.theme_button.setIcon(theme_icon(self.dark_theme))
        self.theme_button.setToolTip(target)
        self.theme_button.setAccessibleName(target)

    def choose(self, index):
        if self.opening:
            return
        self.pause()
        path, _ = QFileDialog.getOpenFileName(self, tr("打开图片或视频 {side}", side=PANE_NAMES[index]), filter=self.file_filter())
        if path:
            self.open_files({index: path})

    def choose_pair(self):
        if self.opening:
            return
        self.pause()
        paths, _ = QFileDialog.getOpenFileNames(self, tr("打开文件…"), filter=self.file_filter())
        if len(paths) > MAX_PANES:
            QMessageBox.information(self, tr("选择文件"), tr("请一次选择最多九个文件。"))
        elif paths:
            self.open_files(dict(enumerate(paths)))

    @staticmethod
    def file_filter():
        images = "*.png *.apng *.jpg *.jpeg *.bmp *.webp *.gif *.tif *.tiff *.ico *.jfif"
        videos = "*.mp4 *.mkv *.mov *.webm *.avi *.m4v *.wmv *.mpg *.mpeg *.ts *.m2ts *.flv *.mxf"
        return f"{tr('图片与视频')} ({images} {videos});;{tr('图片')} ({images});;{tr('视频')} ({videos});;{tr('所有文件')} (*)"

    def open_files(self, paths):
        if self.opening or self.scrubbing or self.closing:
            return
        self.pause()
        self.resume_after_scrub = False
        required = max(paths, default=0) + 1
        if required > self.count:
            self.set_grid(required, refresh=False)
        if len(paths) > 1:
            self.canvas.set_solo(None)
            self.image_view_position = None
        self.opening = True
        self.status.setText(tr("正在打开文件…"))
        self.queue("open", (paths, self.position))
        self.refresh_controls()

    def clear_files(self):
        if not any(self.info) or self.opening or self.closing:
            return
        self.pause()
        self.resume_after_scrub = False
        self.image_view_position = None
        self.preview_timer.stop()
        if self.scrubbing:
            self.scrub_cancel.set()
            self.scrubbing = False
            self.timeline.setSliderDown(False)
        for index, audio in enumerate(self.audio):
            self.audio_controls[index][0].setChecked(False)
            self.toggle_audio(index, False)
            audio.set_source(None, 0.0)
        self.canvas.set_solo(None)
        self.delete_anchor()
        self.canvas.independent_views.clear()
        for index in range(MAX_PANES):
            self.update_pane_sync(index)
        self.canvas.reset_view()
        self.opening = True
        self.queue("clear", 0.0)
        self.refresh_controls()

    def clear_pane(self, index):
        if not self.info[index] or self.opening or self.scrubbing or self.closing:
            return
        resume = self.playing or self.resume_after_scrub
        self.pause()
        self.resume_after_scrub = resume
        if self.view_anchor.side == index:
            self.delete_anchor()
        self.set_pane_synchronized(index, True)
        self.audio_controls[index][0].setChecked(False)
        self.toggle_audio(index, False)
        self.audio[index].set_source(None, 0.0)
        target = self.position
        if self.canvas.solo == index:
            self.canvas.set_solo(None)
            if self.image_view_position is not None:
                target = self.image_view_position
            self.image_view_position = None
        self.opening = True
        self.queue("clear_pane", (index, target))
        self.refresh_controls()

    def refresh_controls(self):
        available = self.duration > 0 and not self.opening
        for widget in (self.play_button, self.first_button, self.last_button, self.previous_button, self.next_button,
                       self.timeline, self.rate, self.loop_button):
            widget.setEnabled(available)
        self.play_button.setText(tr("暂停" if self.playing else "播放"))
        self.swap_button.setEnabled(self.count == 2 and any(self.info[:2]) and not self.opening and not self.scrubbing)
        self.modes.button(1).setEnabled(self.count == 2)
        self.grid_picker.setEnabled(not self.opening and not self.scrubbing)
        self.columns_picker.setEnabled(not self.opening and not self.scrubbing)
        self.clear_button.setEnabled(any(self.info) and not self.opening)
        self.export_button.setEnabled(self.export_worker is None and not self.opening and
                                      any(isinstance(info, TIMED_INFO) for info in self.info[:self.count]))
        for index, (sound, volume) in enumerate(self.audio_controls):
            self.pane_clear[index].setEnabled(bool(self.info[index]) and not self.opening and not self.scrubbing)
            self.pane_sync[index].setEnabled(bool(self.info[index]) and not self.opening)
            available_audio = bool(self.info[index] and self.info[index].has_audio and not self.opening)
            if sound.isEnabled() != available_audio:
                self.update_sound_control(index)
        self.refresh_anchor_tools()

    def update_clock(self, displayed=None):
        value = self.position if displayed is None else displayed
        self.clock.setText(f"{timestamp(value)}  /  {timestamp(self.duration)}")
        if not self.scrubbing:
            with QSignalBlocker(self.timeline):
                self.timeline.setValue(round(self.timeline.divisions * value / self.duration) if self.duration else 0)

    def queue(self, kind, payload):
        self.revision += 1
        self.pending = (kind, payload, self.revision)
        self.dispatch()

    def dispatch(self):
        if self.busy or self.closing:
            return
        if self.pending is not None:
            job = self.pending
            self.pending = None
        elif self.playing:
            target = self.playback_time()
            if target <= self.position:
                return
            job = ("play", target, self.revision)
        else:
            return
        self.busy = True
        self.active_kind = job[0]
        self.request.emit((*job, self.canvas.solo, self.count, self.filter_mode))

    def receive(self, result):
        self.busy = False
        self.active_kind = None
        if self.closing:
            return
        kind, revision, position, duration, pictures, info, errors = result
        if kind == "preview":
            if self.scrubbing and revision > self.scrub_start_revision and pictures is not None:
                self.canvas.pictures = pictures
                self.update_view_anchor()
                self.refresh_anchor_tools()
                self.canvas.update()
                self.update_status()
            self.dispatch()
            return
        if revision != self.revision:
            self.dispatch()
            return
        self.duration = duration
        if kind == "open":
            self.opening = False
            side = self.view_anchor.side
            if side is not None and (type(info[side]) is not type(self.info[side])
                                     or info[side].path != self.info[side].path):
                self.delete_anchor()
            if duration > 0:
                self.image_view_position = None
            for index, (old, new) in enumerate(zip(self.info, info)):
                if new and (not old or old.path != new.path or type(old) is not type(new)):
                    self.audio_controls[index][0].setChecked(False)
                    self.toggle_audio(index, False)
                    if new.has_audio:
                        self.audio[index].set_source(new.path, new.audio_offset)
                    else:
                        self.audio[index].set_source(None, 0.0)
        elif kind in ("clear", "clear_pane"):
            self.opening = False
        elif kind == "swap":
            self.opening = False
            if self.view_anchor.side is not None:
                self.view_anchor.side = 1 - self.view_anchor.side
            self.audio[0], self.audio[1] = self.audio[1], self.audio[0]
            for index, (sound, volume) in enumerate(self.audio_controls):
                audio = self.audio[index]
                sound.setChecked(audio.enabled)
                level = round(audio.output.volume() * 100)
                with QSignalBlocker(volume):
                    volume.setValue(level)
                volume.setToolTip(tr("音量 {level}%", level=level))
                self.toggle_audio(index, audio.enabled)
        if info != self.info:
            self.info = info
            self.update_cards()
        if pictures is not None:
            self.position = position
            if any(new is not old for new, old in zip(pictures, self.canvas.pictures)):
                self.canvas.pictures = pictures
                self.canvas.update()
                self.update_view_anchor()
            self.update_clock(self.slider_time() if self.scrubbing else None)
            self.update_status()
        if errors:
            self.pause()
            self.resume_after_scrub = False
            QMessageBox.warning(self, tr("打开或读取文件"), "\n\n".join(errors))
        if self.playing and self.position >= self.duration:
            self.pause()
            if self.loop_button.isChecked():
                self.resume_after_scrub = True
                self.queue("seek", 0.0)
        elif self.playing:
            for audio in self.audio:
                audio.sync(self.playback_time())
        if kind in ("seek", "swap", "clear_pane") and self.resume_after_scrub and not self.scrubbing:
            self.resume_after_scrub = False
            if self.position < self.duration:
                self.play()
        if kind != "play" or errors:
            self.refresh_controls()
        if self.pending:
            self.dispatch()

    def update_cards(self):
        columns = []
        for name, info in zip(self.cards, self.info):
            if info is None:
                name.setText(tr("未选择文件"))
                name.setToolTip("")
                columns.append(None)
                continue
            name.setText(os.path.basename(info.path))
            name.setToolTip(info.path)
            size = (tr("大小"), file_size(info.size))
            resolution = (tr("分辨率"), f"{info.width} × {info.height}")
            if isinstance(info, VideoInfo):
                rate = f"{info.fps:.3f}".rstrip("0").rstrip(".") + " fps" if info.fps else tr("未知")
                columns.append((tr("视频信息"), ((tr("时长"), timestamp(info.duration)), resolution, (tr("帧率"), rate), size)))
            elif isinstance(info, AnimationInfo):
                columns.append((tr("动图信息"), ((tr("时长"), timestamp(info.duration)), resolution, (tr("格式"), info.format), size)))
            else:
                columns.append((tr("图片信息"), (resolution, (tr("格式"), info.format), size)))
        self.canvas.set_file_info(columns)

    def update_status(self):
        visible = [
            (side, picture) for side, picture in zip(PANE_NAMES, self.canvas.pictures) if picture is not None
        ]
        frames = [
            tr("{side} 帧 {time}", side=side, time=timestamp(picture.time))
            if picture.time is not None else tr("{side} 图片", side=side)
            for side, picture in visible
        ]
        if len(visible) == 2 and all(picture.time is not None for _, picture in visible):
            difference = (visible[1][1].time - visible[0][1].time) * 1000
            frames.append(f"{visible[1][0]} − {visible[0][0]} {difference:+.1f} ms")
        self.status.setText("    ·    ".join(frames) if frames else tr("选择或拖入图片、视频开始"))
        self.status.setToolTip(self.status.text())

    def play(self):
        self.anchor = self.position
        self.anchor_clock = time.perf_counter()
        self.playing = True
        self.start_audio()
        self.timer.start()
        self.refresh_controls()

    def pause(self):
        if self.playing:
            self.playing = False
            self.revision += 1
            self.timer.stop()
            for audio in self.audio:
                audio.pause()
            self.refresh_controls()

    def playback_time(self):
        elapsed = (time.perf_counter() - self.anchor_clock) * self.speed
        return min(self.duration, self.anchor + elapsed)

    def start_audio(self):
        for index, audio in enumerate(self.audio):
            if index < self.count and self.canvas.solo in (None, index):
                audio.play(self.position, self.speed)

    def toggle_play(self):
        if not self.duration or self.scrubbing:
            return
        if self.playing:
            self.pause()
        elif self.resume_after_scrub:
            self.resume_after_scrub = False
        elif self.opening:
            return
        elif self.pending or self.active_kind not in (None, "play"):
            return
        elif self.position >= self.duration:
            self.resume_after_scrub = True
            self.queue("seek", 0.0)
        else:
            self.play()

    def seek(self, position):
        if not self.duration or self.opening or self.scrubbing:
            return
        self.pause()
        self.resume_after_scrub = False
        self.queue("seek", position)

    def step(self, direction):
        if not self.duration or self.opening or self.scrubbing:
            return
        if self.busy and not self.playing:
            return
        self.pause()
        self.resume_after_scrub = False
        reference = self.canvas.solo
        if reference is None:
            reference = next((index for index, info in enumerate(self.info[:self.count])
                              if isinstance(info, VideoInfo)), None)
            if reference is None:
                reference = next((index for index, info in enumerate(self.info[:self.count])
                                  if isinstance(info, AnimationInfo)), None)
        if reference is None:
            return
        picture = self.canvas.pictures[reference]
        target = picture.time if direction == "previous" and picture is not None else self.position
        self.queue(direction, target)

    def jump_last(self):
        if self.duration and not self.opening and not self.scrubbing:
            self.pause()
            self.resume_after_scrub = False
            self.queue("last", self.duration)

    def change_speed(self, index):
        self.speed = self.rate.itemData(index)
        if self.playing:
            self.revision += 1
            self.anchor = self.position
            self.anchor_clock = time.perf_counter()
            self.start_audio()

    def slider_time(self):
        return self.scrub_duration * self.timeline.value() / self.timeline.divisions

    def begin_scrub(self):
        self.canvas.cancel_anchor_drag()
        self.resume_after_scrub = self.playing or self.resume_after_scrub
        self.pause()
        self.scrub_duration = self.duration
        self.scrub_cancel = Event()
        self.scrub_start_revision = self.revision
        self.scrubbing = True
        self.refresh_controls()

    def scrub_to(self, value):
        if self.scrubbing:
            target = self.slider_time()
            self.update_clock(target)
            if not self.preview_timer.isActive():
                self.preview_timer.start()

    def request_preview(self):
        if self.scrubbing:
            self.queue("preview", (self.slider_time(), self.scrub_cancel))

    def end_scrub(self):
        target = self.slider_time()
        self.scrubbing = False
        self.preview_timer.stop()
        self.scrub_cancel.set()
        self.queue("seek", target)

    def closeEvent(self, event):
        if self.export_worker is not None:
            self.close_after_export = True
            self.export_worker.cancelled.set()
            event.ignore()
            return
        if not self.thread.isRunning():
            event.accept()
            return
        if not self.closing:
            self.closing = True
            self.timer.stop()
            self.preview_timer.stop()
            for audio in self.audio:
                audio.pause()
            if self.scrub_cancel is not None:
                self.scrub_cancel.set()
            self.setEnabled(False)
            self.stop_decoder.emit()
        event.ignore()


if __name__ == "__main__":
    windll.shell32.SetCurrentProcessExplicitAppUserModelID("VideoCompare.Desktop")
    app = QApplication(sys.argv[:1])
    app.setWindowIcon(QIcon(str(APP_DIR / "app-icon.png")))
    app.setStyle("Fusion")
    window = Window()
    window.show()
    if len(sys.argv) > 1:
        window.open_files(dict(enumerate(sys.argv[1:MAX_PANES + 1])))
    sys.exit(app.exec())
