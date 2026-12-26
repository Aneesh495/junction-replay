"""Decode presentation order with exact PTS. Keep missing samples explicit."""
from fractions import Fraction
from io import BytesIO

import av
import cv2

from .errors import JunctionError, require

MAX_BYTES = 40_000_000
MAX_PIXELS = 2_073_600
MAX_FRAMES = 1200
MAX_TOTAL_PIXELS = 100_000_000
cv2.setNumThreads(1)


def encode(images):
    """Lossless fixture encoding. Each input timestamp is an integer millisecond."""
    output = BytesIO()
    with av.open(output, "w", format="matroska") as container:
        container.flags |= av.container.Flags.bitexact.value
        stream = container.add_stream("ffv1", rate=1000)
        stream.pix_fmt = "bgr0"
        stream.codec_context.thread_count = 1
        for index, (ms, image) in enumerate(images):
            if index == 0:
                stream.height, stream.width = image.shape[:2]
            frame = av.VideoFrame.from_ndarray(image, format="bgr24")
            frame.pts = ms
            frame.time_base = Fraction(1, 1000)
            container.mux(stream.encode(frame))
        container.mux(stream.encode())
    return output.getvalue()


def decode(data, size):
    require(0 < len(data) <= MAX_BYTES, "media_size", "Video exceeds byte limit or is empty")
    try:
        fmt = "matroska" if data.startswith(b"\x1a\x45\xdf\xa3") else "mov"
        with av.open(BytesIO(data), format=fmt,
                     options={"max_streams": "8"}) as container:
            require(len(container.streams.video) == 1, "video", "Expected exactly one video stream")
            stream = container.streams.video[0]
            stream.codec_context.thread_count = 1
            require([stream.width, stream.height] == size, "size", "Camera resolution mismatch")
            pixels = stream.width * stream.height
            require(0 < pixels <= MAX_PIXELS, "size", "Unsupported resolution")
            start, previous = None, None
            for index, frame in enumerate(container.decode(stream)):
                require(index < MAX_FRAMES and pixels * (index+1) <= MAX_TOTAL_PIXELS,
                        "budget", "Video exceeds frame budget")
                require([frame.width, frame.height] == size and not frame.is_corrupt,
                        "video", "Corrupt frame or changing resolution")
                require(frame.pts is not None and frame.time_base, "pts", "Missing presentation time")
                pts = frame.pts * frame.time_base
                require(previous is None or pts > previous, "pts", "Non-increasing presentation time")
                if start is None:
                    start = pts
                previous = pts
                require(pts-start <= 120, "budget", "Video exceeds two minutes")
                yield frame.pts, str(frame.time_base), float(pts-start), frame.to_ndarray(format="bgr24")
            require(previous is not None, "video", "Empty video")
    except (av.FFmpegError, EOFError, OverflowError) as exc:
        raise JunctionError("video", "Unreadable or incomplete video") from exc
