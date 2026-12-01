"""Decode single-frame mammograms. Coordinates always refer to the native grid."""
from functools import lru_cache
from io import BytesIO
import math
from pathlib import Path

import numpy as np
from PIL import Image
from pydicom import dcmread
from pydicom.pixels import apply_voi_lut


def spacing(ds):
    raw = ds.get("PixelSpacing")
    if raw is not None:
        values = tuple(float(x) for x in raw)
        if len(values) == 2 and all(math.isfinite(x) and x > 0 for x in values):
            return values
    return None


def source_header(path: Path):
    ds = dcmread(path, stop_before_pixels=True)
    if ds.get("Modality") != "MG" or int(ds.get("NumberOfFrames", 1)) != 1:
        raise ValueError("Only single-frame digital mammography is supported.")
    if ds.get("SamplesPerPixel", 1) != 1 or ds.get("PhotometricInterpretation") not in ("MONOCHROME1", "MONOCHROME2"):
        raise ValueError("This mammogram is not a supported grayscale image.")
    if int(ds.Rows) * int(ds.Columns) > 32_000_000:
        raise ValueError("Mammogram exceeds the supported pixel matrix.")
    return ds


def display_pixels(path: Path):
    source_header(path)
    ds = dcmread(path)
    return display_dataset(ds)


def display_dataset(ds):
    """Apply the same display transform after source-specific header validation."""
    raw = ds.pixel_array
    padding = np.zeros(raw.shape, dtype=bool)
    if "PixelPaddingValue" in ds:
        low, high = sorted((ds.PixelPaddingValue, ds.get("PixelPaddingRangeLimit", ds.PixelPaddingValue)))
        padding = (raw >= low) & (raw <= high)
    values = np.asarray(apply_voi_lut(raw, ds), dtype=np.float32)
    if (ds.PhotometricInterpretation == "MONOCHROME1") or ds.get("PresentationLUTShape") == "INVERSE":
        values = -values
    sampled = values[::4, ::4][~padding[::4, ::4]]
    if not sampled.size:
        raise ValueError("The mammogram contains no displayable pixels.")
    floor, ceiling = np.percentile(sampled, (1, 99.8))
    if ceiling <= floor:
        raise ValueError("The mammogram has no grayscale range.")
    values -= floor
    values *= 255.0 / (ceiling - floor)
    np.clip(values, 0, 255, out=values)
    values[padding] = 0
    return values.astype(np.uint8)


def fingerprint(path):
    stat = path.stat()
    return stat.st_size, stat.st_mtime_ns


@lru_cache(maxsize=10)
def _preview(path, fingerprint_key, limit):
    image = Image.fromarray(display_pixels(path))
    image.thumbnail((limit, limit), Image.Resampling.LANCZOS)
    buffer = BytesIO()
    image.save(buffer, format="PNG", compress_level=2)
    return buffer.getvalue()


def preview(path, limit=1600):
    return _preview(path, fingerprint(path), limit)
