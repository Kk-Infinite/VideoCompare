import math
import os
from bisect import bisect_right
from collections import deque
from concurrent.futures import ThreadPoolExecutor, wait
from dataclasses import dataclass, replace

import av
from PIL import Image
from PySide6.QtCore import QObject, Qt, Signal, Slot
from PySide6.QtGui import QImage, QImageReader, QTransform
from filters import filtered_image
from i18n import tr


EPSILON = 1e-8
MAX_PANES = 9
PANE_NAMES = "ABCDEFGHI"
PREVIEW_CACHE_BYTES = 96 * 1024 * 1024
SEEK_LINEAR_WINDOW = 3.0


@dataclass(frozen=True)
class VideoInfo:
    path: str
    width: int
    height: int
    fps: float
    duration: float
    size: int
    has_audio: bool
    audio_offset: float


@dataclass(frozen=True)
class ImageInfo:
    path: str
    width: int
    height: int
    size: int
    format: str
    has_audio = False


@dataclass(frozen=True)
class AnimationInfo(ImageInfo):
    duration: float
    fps: float


TIMED_INFO = (VideoInfo, AnimationInfo)


@dataclass(frozen=True)
class Picture:
    image: QImage
    time: float | None
    aspect: float


class PreviewCancelled(Exception):
    pass


class StillImage:
    def __init__(self, path, reader):
        image_format = bytes(reader.format()).decode("ascii").upper()
        reader.setAutoTransform(True)
        image = reader.read()
        if image.isNull():
            raise ValueError(tr("无法读取图片：{message}", message=reader.errorString()))
        self.info = ImageInfo(path, image.width(), image.height(), os.path.getsize(path), image_format)
        self.picture = Picture(image, None, image.width() / image.height())


class Animation:
    def __init__(self, path, image):
        self.image = image
        self.first = int(bool(image.info.get("default_image")))
        self.times = []
        elapsed_ms = 0.0
        for index in range(self.first, image.n_frames):
            image.seek(index)
            image.load()  # WebP exposes the delay when the frame is loaded.
            self.times.append(elapsed_ms / 1000)
            elapsed_ms += image.info.get("duration") or 100
        self.duration = elapsed_ms / 1000
        self.info = AnimationInfo(path, image.width, image.height, os.path.getsize(path),
                                  "APNG" if image.format == "PNG" else image.format,
                                  self.duration, len(self.times) / self.duration)
        self.cached_index = None
        self.cached_picture = None

    def close(self):
        self.image.close()

    def frame_index(self, time, interval):
        time = max(0.0, min(time, interval - 2 * EPSILON))
        cycle = math.floor((time + EPSILON) / self.duration)
        index = bisect_right(self.times, time - cycle * self.duration + EPSILON) - 1
        return cycle, max(0, index)

    def picture_at(self, time, interval):
        cycle, index = self.frame_index(time, interval)
        stamp = cycle * self.duration + self.times[index]
        if self.cached_index != index:
            self.image.seek(self.first + index)
            rgba = self.image.convert("RGBA")
            frame = QImage(rgba.tobytes(), rgba.width, rgba.height, rgba.width * 4,
                           QImage.Format.Format_RGBA8888).copy()
            self.cached_index = index
            self.cached_picture = Picture(frame, stamp, rgba.width / rgba.height)
        elif self.cached_picture.time != stamp:
            self.cached_picture = replace(self.cached_picture, time=stamp)
        return self.cached_picture

    def step_time(self, time, interval, direction):
        cycle, index = self.frame_index(time, interval)
        index = cycle * len(self.times) + index + direction
        if index < 0:
            return 0.0
        cycle, index = divmod(index, len(self.times))
        stamp = cycle * self.duration + self.times[index]
        return stamp if stamp < interval - EPSILON else time


class Video:
    def __init__(self, path):
        self.container = av.open(path)
        try:
            self.stream = next(iter(self.container.streams.video), None)
            if self.stream is None:
                raise ValueError(tr("文件没有视频轨"))
            self.stream.codec_context.thread_count = 2
            self.stream.thread_type = "AUTO"
            self.base = self.stream.time_base
            self.origin = (
                float(self.stream.start_time * self.base)
                if self.stream.start_time is not None else None
            )
            rate = self.stream.average_rate
            self.period = 1 / float(rate) if rate else 1 / 30
            self.frames = self.container.decode(self.stream)
            self.current = None
            self.picture_cache = None
            self.previews = deque()
            self.preview_bytes = 0
            self.preview_limit = PREVIEW_CACHE_BYTES
            self.preview_end = None
            self.preview_cursor = None
            self.next_frame = self.read_frame()
            if self.next_frame is None:
                raise ValueError(tr("没有可解码的带时间戳视频帧"))
            stream_duration = self.stream.duration
            if stream_duration:
                duration = float(stream_duration * self.base)
            elif self.container.duration:
                duration = self.container.duration / av.time_base
            else:
                duration = 0.0
            if duration <= 0 or not math.isfinite(duration):
                raise ValueError(tr("无法读取有效的视频时长"))
            frame = self.next_frame[1]
            width, height = frame.width, frame.height
            if frame.rotation % 180:
                width, height = height, width
            media_start = self.container.start_time
            audio_offset = self.origin - media_start / av.time_base if media_start is not None else 0.0
            self.info = VideoInfo(
                path, width, height, float(rate or 0), duration, os.path.getsize(path),
                bool(self.container.streams.audio), audio_offset,
            )
            self.duration = duration
        except Exception:
            self.close()
            raise

    def close(self):
        self.container.close()

    def read_frame(self):
        for frame in self.frames:
            if frame.pts is None or frame.time_base is None:
                continue
            absolute = float(frame.pts * frame.time_base)
            if self.origin is None:
                self.origin = absolute
            timestamp = absolute - self.origin
            if self.current is None or timestamp > self.current[0] + EPSILON:
                return timestamp, frame
        return None

    def reset(self, time):
        self.frames.close()
        try:
            self.container.seek(
                math.floor((self.origin + time) / self.base + EPSILON),
                stream=self.stream,
                backward=True,
            )
        except av.FFmpegError:
            # Some demuxers reject a stream-relative seek near the first frame.
            if time > EPSILON:
                raise
            self.container.seek(0, backward=True)
        self.frames = self.container.decode(self.stream)
        self.current = None
        self.next_frame = self.read_frame()

    def advance(self):
        self.current = self.next_frame
        self.next_frame = self.read_frame()

    def frame_at(self, time, strict=False, jump=True, preview=None, reuse_preview=False):
        if preview is not None and preview.is_set():
            raise PreviewCancelled()
        if (reuse_preview or preview is not None) and not strict and self.previews and (
            self.previews[0][0][0] <= time < self.preview_end
        ):
            return next(frame for frame, _ in reversed(self.previews) if frame[0] <= time + EPSILON)
        backwards = self.current is not None and (
            time < self.current[0] or (strict and time <= self.current[0] + EPSILON)
        )
        forward_jump = (
            jump and self.next_frame is not None and time - self.next_frame[0] > SEEK_LINEAR_WINDOW
        )
        if backwards or forward_jump:
            self.reset(max(0.0, time - (max(0.25, self.period * 4) if strict else 0)))

        def eligible(stamp):
            return stamp < time - EPSILON if strict else stamp <= time + EPSILON

        # A seek can land on a frame at or after the requested time if the
        # preceding frame lies before the demuxer's seek point.
        if time > EPSILON and self.current is None and (
            self.next_frame is None or not eligible(self.next_frame[0])
        ):
            backtrack = max(0.25, self.period * 4)
            while time > backtrack and (
                self.next_frame is None or not eligible(self.next_frame[0])
            ):
                self.reset(time - backtrack)
                backtrack *= 2
            if self.next_frame is None or not eligible(self.next_frame[0]):
                self.reset(0.0)
        if preview is not None:
            if self.current is not self.preview_cursor:
                self.previews.clear()
                self.preview_bytes = 0
                self.preview_end = None
            self.remember_preview()
        while self.next_frame is not None and eligible(self.next_frame[0]):
            if preview is not None and preview.is_set():
                raise PreviewCancelled()
            self.advance()
            if preview is not None:
                self.remember_preview()
        if self.current is not None:
            return self.current
        return self.next_frame if strict else None

    def remember_preview(self):
        if self.current is self.preview_cursor:
            return
        self.preview_cursor = self.current
        if self.current is None:
            return
        size = sum(plane.buffer_size for plane in self.current[1].planes)
        self.previews.append((self.current, size))
        self.preview_bytes += size
        self.trim_previews()
        self.preview_end = self.next_frame[0] if self.next_frame is not None else math.inf

    def trim_previews(self):
        while len(self.previews) > 1 and (self.preview_bytes > self.preview_limit or len(self.previews) > 180):
            _, removed = self.previews.popleft()
            self.preview_bytes -= removed

    def preview_at(self, time, cancelled):
        selected = self.frame_at(time, preview=cancelled)
        if cancelled.is_set():
            raise PreviewCancelled()
        return self.picture(selected)

    def picture(self, selected):
        if selected is None or selected[0] < -EPSILON:
            return None
        if self.picture_cache is not None and self.picture_cache.time == selected[0]:
            return self.picture_cache
        timestamp, frame = selected
        rgb = frame.reformat(format="rgb24")
        plane = rgb.planes[0]
        image = QImage(
            memoryview(plane), rgb.width, rgb.height, plane.line_size, QImage.Format.Format_RGB888
        ).copy()
        sar = float(self.stream.sample_aspect_ratio or 1)
        aspect = frame.width * sar / frame.height
        if frame.rotation:
            image = image.transformed(QTransform().rotate(-frame.rotation), Qt.TransformationMode.FastTransformation)
            if frame.rotation % 180:
                aspect = 1 / aspect
        picture = Picture(image, timestamp, aspect)
        self.picture_cache = picture
        return picture


def comparison_duration(media):
    media = tuple(media)
    videos = [item.duration for item in media if isinstance(item, Video)]
    return min(videos) if videos else max((item.duration for item in media if isinstance(item, Animation)), default=0.0)


class Decoder(QObject):
    ready = Signal(object)
    closed = Signal()

    def __init__(self):
        super().__init__()
        self.media = [None] * MAX_PANES
        self.filter_cache = [None] * MAX_PANES
        self.pool = ThreadPoolExecutor(max_workers=min(4, os.cpu_count() or 1), thread_name_prefix="compare")

    def render(self, index, media, time, kind, cancelled, mode, interval):
        if isinstance(media, Animation):
            if cancelled is not None and cancelled.is_set():
                raise PreviewCancelled()
            picture = media.picture_at(time, interval)
        elif not isinstance(media, Video):
            picture = media.picture if media else None
        elif cancelled is not None:
            picture = media.preview_at(time, cancelled)
        else:
            selected = media.frame_at(time, jump=kind != "play", reuse_preview=kind == "seek")
            if selected and media.current is selected and media.next_frame is None:
                frame = selected[1]
                end = selected[0] + (float(frame.duration * frame.time_base) if frame.duration else media.period)
                if end > 0:
                    media.duration = end
            elif media.next_frame is not None and media.next_frame[0] >= media.duration:
                media.duration = media.next_frame[0] + media.period
            picture = media.picture(selected)
        return self.apply_filter(index, picture, mode)

    def apply_filter(self, index, picture, mode):
        if picture is None or not mode:
            self.filter_cache[index] = None
            return picture
        cached = self.filter_cache[index]
        if cached and cached[0] is picture and cached[1] == mode:
            return cached[2]
        result = replace(picture, image=filtered_image(picture.image, mode))
        self.filter_cache[index] = (picture, mode, result)
        return result

    @staticmethod
    def open_media(path):
        reader = QImageReader(path)
        reader.setDecideFormatFromContent(True)
        if reader.canRead():
            if bytes(reader.format()) in (b"gif", b"png", b"webp"):
                image = Image.open(path, formats=("GIF", "PNG", "WEBP"))
                try:
                    if getattr(image, "is_animated", False):
                        return Animation(path, image)
                except Exception:
                    image.close()
                    raise
                image.close()
            return StillImage(path, reader)
        video = Video(path)
        try:
            video.picture(video.next_frame)
        except Exception:
            video.close()
            raise
        return video

    @Slot(object)
    def run(self, job):
        kind, payload, revision, solo, count, filter_mode = job
        errors = []
        time = 0.0
        pictures = None
        cancelled = None
        try:
            if kind == "open":
                paths, time = payload
                for index, path in paths.items():
                    try:
                        candidate = self.open_media(path)
                    except Exception as error:
                        errors.append(f"{PANE_NAMES[index]} · {path}\n{error}")
                        continue
                    old = self.media[index]
                    self.media[index] = candidate
                    if isinstance(candidate, (Video, Animation)):
                        time = 0.0
                    if isinstance(old, (Video, Animation)):
                        old.close()
            elif kind == "clear_pane":
                index, time = payload
                self.unload_pane(index)
            elif kind == "preview":
                time, cancelled = payload
            else:
                time = payload
                if kind == "swap":
                    self.media[0], self.media[1] = self.media[1], self.media[0]
                elif kind == "clear":
                    self.unload()

            visible = [
                media if index < count and solo in (None, index) else None
                for index, media in enumerate(self.media)
            ]
            videos = [media for media in visible if isinstance(media, Video)]
            if kind in ("open", "seek", "clear", "clear_pane", "swap"):
                loaded = [media for media in self.media if isinstance(media, Video)]
                for video in loaded:
                    video.preview_limit = PREVIEW_CACHE_BYTES // max(1, len(loaded))
                    video.trim_previews()
            reference = videos[0] if videos else None
            duration = comparison_duration(visible)
            if kind == "next" and reference is not None:
                reference.frame_at(time, jump=False)
                if reference.next_frame is not None:
                    time = reference.next_frame[0]
            elif kind == "previous" and reference is not None:
                selected = reference.frame_at(time, strict=True)
                if selected is not None:
                    time = selected[0]
            elif kind in ("next", "previous"):
                animation = next((item for item in visible if isinstance(item, Animation)), None)
                if animation is not None:
                    time = animation.step_time(time, duration, 1 if kind == "next" else -1)
            if kind == "last":
                time = max(0.0, duration - 2 * EPSILON)
            if time >= duration and kind in ("next", "previous"):
                time = payload
            time = max(0.0, min(time, duration))
            jobs = [(index, media, time, kind, cancelled, filter_mode, duration) for index, media in enumerate(visible)]
            if len(videos) >= 3 and kind in ("play", "preview"):
                futures = [self.pool.submit(self.render, *job) for job in jobs]
                wait(futures)
                pictures = [future.result() for future in futures]
            else:
                pictures = [self.render(*job) for job in jobs]
            duration = comparison_duration(visible)
            if time > duration:
                time = duration
                for index, media in enumerate(visible):
                    if isinstance(media, (Video, Animation)):
                        pictures[index] = self.render(index, media, time, "play", None, filter_mode, duration)
            if kind == "last":
                # Select the final presentation frame in the shared interval.
                time = max((p.time for p in pictures if p and p.time is not None), default=0.0)
        except PreviewCancelled:
            pictures = None
        except Exception as error:
            errors.append(f"{tr('读取文件失败')}\n{error}")
            duration = comparison_duration(media for index, media in enumerate(self.media)
                                           if index < count and solo in (None, index))
            pictures = None
        info = tuple(
            replace(media.info, duration=media.duration) if isinstance(media, Video) else media.info if media else None
            for media in self.media
        )
        self.ready.emit((kind, revision, time, duration, pictures, info, errors))

    def unload(self):
        for index in range(MAX_PANES):
            self.unload_pane(index)

    def unload_pane(self, index):
        media = self.media[index]
        if isinstance(media, (Video, Animation)):
            media.close()
        self.media[index] = self.filter_cache[index] = None

    @Slot()
    def shutdown(self):
        self.pool.shutdown()
        self.unload()
        self.closed.emit()
