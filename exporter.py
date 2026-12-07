import math
import os
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Event

import av
from PySide6.QtCore import QPointF, QRectF, QThread, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter

from filters import filtered_image
from framing import image_bounds, panes_for, split_clip
from video import Animation, Decoder, Video


@dataclass(frozen=True)
class ExportPlan:
    path: Path
    container: str
    codec: str
    rate: Fraction
    size: tuple
    duration: float
    sources: dict
    count: int = 1
    columns: int = 0
    split: bool = False
    divider: float = 0.5
    solo: int | None = None
    zoom: float = 1.0
    pan: QPointF = field(default_factory=QPointF)
    anchor: object = None
    held_center: QPointF | None = None
    independent_views: dict = field(default_factory=dict)
    filter_mode: int = 0
    audio_side: int | None = None


class ExportWorker(QThread):
    progress = Signal(int)
    result = Signal(str, str)

    def __init__(self, plan, parent=None):
        super().__init__(parent)
        self.plan = plan
        self.cancelled = Event()

    def run(self):
        plan = self.plan
        sources = {}
        temporary = None
        status, message = "ok", str(plan.path)
        try:
            for index, path in plan.sources.items():
                if self.cancelled.is_set():
                    return
                sources[index] = Decoder.open_media(path)
            if not any(isinstance(source, (Video, Animation)) for source in sources.values()):
                raise ValueError("No video stream in the selected scope.")
            with NamedTemporaryFile(dir=plan.path.parent, suffix=".part", delete=False) as handle:
                temporary = Path(handle.name)
            self.encode(sources, temporary)
            if not self.cancelled.is_set():
                os.replace(temporary, plan.path)
        except Exception as error:
            status, message = "error", str(error)
        finally:
            for source in sources.values():
                if isinstance(source, (Video, Animation)):
                    source.close()
            if temporary is not None:
                temporary.unlink(missing_ok=True)
            if self.cancelled.is_set():
                status, message = "cancelled", ""
            self.result.emit(status, message)

    def encode(self, sources, temporary):
        plan = self.plan
        width, height = plan.size
        area = QRectF(0, 0, width, height)
        panes = panes_for(area, plan.count, plan.columns, plan.split or plan.solo is not None)
        clips = {index: split_clip(area, index, plan.divider) if plan.split else panes[index] for index in sources}
        buffer = QImage(width, height, QImage.Format.Format_RGBA8888)
        if buffer.isNull():
            raise MemoryError("Could not allocate the output frame.")
        last_progress = -1
        cache = {}
        frames = max(1, math.ceil(plan.duration * plan.rate - 1e-8))
        with av.open(str(temporary), mode="w", format=plan.container) as output:
            stream = output.add_stream(plan.codec, rate=plan.rate)
            stream.width, stream.height, stream.pix_fmt = width, height, "yuv420p"
            stream.codec_context.thread_count = min(6, os.cpu_count() or 1)
            stream.codec_context.options = {"preset": "fast", "crf": "20"}
            if plan.codec == "libx265":
                stream.codec_context.options["x265-params"] = "log-level=error"
                stream.codec_context.codec_tag = "hvc1"
            if plan.container == "avi":
                stream.codec_context.max_b_frames = 0
            audio_video = sources.get(plan.audio_side)
            audio = None
            if audio_video and audio_video.info.has_audio:
                audio = output.add_stream("pcm_s16le" if plan.container == "avi" else "aac", rate=48000)
                audio.layout = "stereo"
            audio_frames = self.audio_frames(audio_video) if audio else iter(())
            audio_frame = next(audio_frames, None)
            for frame_index in range(frames):
                if self.cancelled.is_set():
                    return
                time = float(frame_index / plan.rate)
                pictures = {
                    index: (source.picture_at(time, plan.duration) if isinstance(source, Animation)
                            else source.picture(source.frame_at(time, jump=False)) if isinstance(source, Video)
                            else source.picture)
                    for index, source in sources.items()
                }
                anchor = plan.held_center
                pan = plan.pan
                if plan.anchor is not None:
                    picture = pictures.get(plan.anchor.side)
                    if picture is not None:
                        anchor = plan.anchor.point_at(picture.time if picture.time is not None else 0.0)
                        pan = QPointF()
                buffer.fill(QColor("#16181c"))
                with QPainter(buffer) as painter:
                    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
                    for index, picture in pictures.items():
                        if picture is None:
                            continue
                        previous = cache.get(index)
                        if previous is None or previous[0] is not picture:
                            previous = cache[index] = (picture, filtered_image(picture.image, plan.filter_mode))
                        painter.setClipRect(clips[index])
                        view = plan.independent_views.get(index, (plan.zoom, pan, anchor))
                        bounds = image_bounds(panes[index], picture.aspect, *view)
                        painter.drawImage(bounds, previous[1])
                frame = av.VideoFrame.from_bytes(bytes(buffer.constBits()), width, height, "rgba")
                frame.pts = frame_index
                frame.time_base = 1 / plan.rate
                for packet in stream.encode(frame):
                    output.mux(packet)
                while audio_frame is not None and audio_frame.pts / 48000 <= time + 1 / float(plan.rate):
                    for packet in audio.encode(audio_frame):
                        output.mux(packet)
                    audio_frame = next(audio_frames, None)
                progress = (frame_index + 1) * 99 // frames
                if progress != last_progress:
                    self.progress.emit(progress)
                    last_progress = progress
            for packet in stream.encode():
                output.mux(packet)
            if audio is not None:
                for packet in audio.encode():
                    output.mux(packet)

    def audio_frames(self, video):
        rate = 48000
        limit = round(self.plan.duration * rate)
        clock = 0
        resampler = av.AudioResampler(format="s16", layout="stereo", rate=rate)
        with av.open(video.info.path) as source:
            track = source.streams.audio[0]
            for original in self.decoded_audio(source, track):
                if self.cancelled.is_set():
                    return
                for frame in resampler.resample(original):
                    start = round((float(frame.pts * frame.time_base) - video.origin) * rate) if frame.pts is not None else clock
                    lower = max(clock, start, 0)
                    upper = min(start + frame.samples, limit)
                    if lower >= limit:
                        return
                    if upper <= lower:
                        continue
                    part = av.AudioFrame(format="s16", layout="stereo", samples=upper - lower)
                    part.planes[0].update(bytes(frame.planes[0])[(lower - start) * 4:(upper - start) * 4])
                    part.sample_rate = rate
                    part.time_base = Fraction(1, rate)
                    part.pts = lower
                    clock = upper
                    yield part

    @staticmethod
    def decoded_audio(source, track):
        yield from source.decode(track)
        yield None  # Flush samples still buffered in the resampler.
