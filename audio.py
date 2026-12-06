from pathlib import Path

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer


class VideoAudio(QObject):
    failed = Signal(str)

    def __init__(self, parent):
        super().__init__(parent)
        self.player = QMediaPlayer(self)
        self.output = QAudioOutput(self)
        self.output.setVolume(0.7)
        self.player.setAudioOutput(self.output)
        self.player.mediaStatusChanged.connect(self.media_changed)
        self.player.seekableChanged.connect(self.on_seekable_changed)
        self.player.errorOccurred.connect(lambda error, message: self.failed.emit(message))
        self.enabled = False
        self.path = None
        self.offset = 0.0
        self.target = None
        self.next_sync = 0.0

    def set_source(self, path, offset):
        path = str(Path(path).resolve()) if path else None
        if path == self.path:
            return
        self.pause()
        self.player.setSource(QUrl())
        self.path = path
        self.offset = offset

    def play(self, time, speed):
        if not self.enabled or not self.path:
            return
        self.target = time
        self.player.setPlaybackRate(speed)
        source = QUrl.fromLocalFile(self.path)
        if source != self.player.source():
            self.player.setSource(source)
        else:
            self.start_loaded()

    def media_changed(self, status):
        if status == QMediaPlayer.MediaStatus.LoadedMedia:
            self.player.setActiveVideoTrack(-1)
            self.start_loaded()

    def on_seekable_changed(self, seekable):
        if seekable and self.player.mediaStatus() == QMediaPlayer.MediaStatus.LoadedMedia:
            self.start_loaded()

    def start_loaded(self):
        if self.target is None or not self.player.isSeekable() or self.player.mediaStatus() in (
            QMediaPlayer.MediaStatus.NoMedia, QMediaPlayer.MediaStatus.LoadingMedia,
            QMediaPlayer.MediaStatus.InvalidMedia,
        ):
            return
        target = self.target
        self.target = None
        self.player.setPosition(self.media_position(target))
        self.next_sync = target + 0.45
        self.player.play()

    def pause(self):
        self.target = None
        self.player.pause()

    def media_position(self, time):
        return max(0, round((time + self.offset) * 1000))

    def sync(self, time):
        if self.target is not None:
            self.target = time
            return
        if time < self.next_sync or self.player.playbackState() != QMediaPlayer.PlaybackState.PlayingState:
            return
        self.next_sync = time + 0.45
        expected = self.media_position(time)
        if abs(self.player.position() - expected) > 160:
            self.player.setPosition(expected)
