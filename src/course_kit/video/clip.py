"""Decode a muted MP4 forward on the Manim clock without retaining the whole movie."""

from contextlib import contextmanager


def _open(path):
    try:
        import av
    except ImportError as error:
        raise ValueError("Install the render extra to use MP4 layers.") from error
    return av.open(str(path), format="mov")


def check_clip(path, size):
    with _open(path) as container:
        if not container.streams.video:
            raise ValueError("Clip needs a video stream.")
        stream = container.streams.video[0]
        if [stream.width, stream.height] != size:
            raise ValueError("Clip dimensions differ from storyboard.")
        first = next(container.decode(video=0), None)
        if first is None or first.time is None:
            raise ValueError("Clip needs decodable frames with timestamps.")


@contextmanager
def clip_image(path, duration):
    from manim import ImageMobject

    with _open(path) as container:
        frames = container.decode(video=0)
        first = next(frames)
        image = ImageMobject(first.to_ndarray(format="rgba"))
        pending = next(frames, None)
        elapsed = 0.0

        def advance(mob, dt):
            nonlocal pending, elapsed
            elapsed += dt
            while pending is not None and pending.time - first.time <= min(elapsed, duration):
                mob.pixel_array[:] = pending.to_ndarray(format="rgba")
                pending = next(frames, None)

        image.add_updater(advance)
        try:
            yield image
        finally:
            image.remove_updater(advance)
