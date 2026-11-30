"""Single-view breast crop and coordinate transforms for the mass detector."""
from dataclasses import dataclass

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

from .references import iou

INPUT_SIZE = 512
OUTPUT_STRIDE = 4
METHOD = "mass-center-cnn-v1"


@dataclass(frozen=True)
class Projection:
    """Map canvas coordinates back to the uncropped image."""
    source: tuple
    canvas: tuple
    mirrored: bool

    def map(self, box, inverse=False):
        tx1, ty1, tx2, ty2 = self.canvas
        sx1, sy1, sx2, sy2 = self.source
        x1, y1, x2, y2 = box

        def affine(a, start, end, left, right):
            return left + (a - start) / (end - start) * (right - left)

        if inverse:
            u1 = affine(x1, tx1, tx2, sx1, sx2)
            u2 = affine(x2, tx1, tx2, sx1, sx2)
            if self.mirrored:
                u1, u2 = 1 - u2, 1 - u1
            return [u1, affine(y1, ty1, ty2, sy1, sy2), u2, affine(y2, ty1, ty2, sy1, sy2)]
        if self.mirrored:
            x1, x2 = 1 - x2, 1 - x1
        return [affine(x1, sx1, sx2, tx1, tx2), affine(y1, sy1, sy2, ty1, ty2),
                affine(x2, sx1, sx2, tx1, tx2), affine(y2, sy1, sy2, ty1, ty2)]


def detector_input(pixels, side):
    """Crop without resizing the aspect ratio or using annotation geometry."""
    height, width = pixels.shape
    flipped = side == "R"
    if flipped:
        pixels = np.fliplr(pixels)
    down = Image.fromarray(pixels)
    down.thumbnail((256, 256), Image.Resampling.BILINEAR)
    small = np.asarray(down)
    labels, count = ndi.label(ndi.binary_opening(small > 12, iterations=2))
    if not count:
        raise ValueError("Could not isolate the breast region.")
    tissue = ndi.binary_fill_holes(labels == (np.argmax(np.bincount(labels.ravel())[1:]) + 1))
    y, x = np.where(tissue)
    if x.max() - x.min() < 25 or y.max() - y.min() < 50:
        raise ValueError("Breast region is too small.")
    low, high = np.percentile(small[tissue], (3, 99.7))
    if high - low < 10:
        raise ValueError("Breast region has too little dynamic range.")
    h, w = small.shape
    xx1, yy1 = int(max(0, x.min() - 7) * width / w), int(max(0, y.min() - 7) * height / h)
    xx2 = int(np.ceil(min(w, x.max() + 8) * width / w))
    yy2 = int(np.ceil(min(h, y.max() + 8) * height / h))
    content = Image.fromarray(pixels[yy1:yy2, xx1:xx2])
    content.thumbnail((INPUT_SIZE - 16, INPUT_SIZE - 16), Image.Resampling.LANCZOS)
    tissue_image = Image.fromarray(ndi.binary_dilation(tissue, iterations=3))
    tissue_region = tissue_image.resize(content.size, Image.Resampling.NEAREST,
                                       box=(xx1 * w / width, yy1 * h / height, xx2 * w / width, yy2 * h / height))
    a = np.asarray(content, dtype=np.float32)
    # Suppress scanner markings outside the field of tissue.
    a = np.clip((a - (low - 7)) * 255 / (high - low + 7), 0, 255)
    a[~np.asarray(tissue_region, dtype=bool)] = 0
    tw, th = content.size
    left, top = (INPUT_SIZE - tw) // 2, (INPUT_SIZE - th) // 2
    canvas = np.zeros((INPUT_SIZE, INPUT_SIZE), dtype=np.uint8)
    canvas[top:top + th, left:left + tw] = a.astype(np.uint8)
    source = (xx1 / width, yy1 / height, xx2 / width, yy2 / height)
    displayed = tuple(v / INPUT_SIZE for v in (left, top, left + tw, top + th))
    return canvas, Projection(source, displayed, flipped)


def sigmoid(a):
    return 1 / (1 + np.exp(-np.clip(a, -30, 30)))


def decode(maps, canvas, projection, limit=5):
    confidence = sigmoid(maps[0])
    n = confidence.shape[0]
    yy, xx = np.where(confidence == ndi.maximum_filter(confidence, size=5))
    included = canvas[np.minimum((yy + .5) * INPUT_SIZE / n, INPUT_SIZE - 1).astype(int),
                      np.minimum((xx + .5) * INPUT_SIZE / n, INPUT_SIZE - 1).astype(int)] > 0
    order = np.argsort(-confidence[yy, xx], kind="stable")
    found = []
    for index in order:
        if not included[index]:
            continue
        y, x = yy[index], xx[index]
        w, h = np.exp(np.clip(maps[1:3, y, x], 0, np.log(n * .65))) / n
        dx, dy = sigmoid(maps[3:, y, x])
        cx, cy = (x + dx) / n, (y + dy) / n
        box = np.clip(projection.map((cx - w/2, cy - h/2, cx + w/2, cy + h/2), inverse=True), 0, 1).tolist()
        if any(iou(box, p["box"]) > .35 for p in found):
            continue
        found.append({"box": box, "score": float(confidence[y, x])})
        if len(found) == limit:
            break
    return found
