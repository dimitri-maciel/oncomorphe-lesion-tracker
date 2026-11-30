"""Extract published outlines from resized, color-annotated JPEGs."""
import numpy as np
from PIL import Image
from scipy import ndimage as ndi


def normalized_box(xs, ys, width, height):
    return [xs.min() / width, ys.min() / height, (xs.max() + 1) / width, (ys.max() + 1) / height]


def projected_size(box, frame):
    if frame["spacing"] is None:
        return None
    row, col = frame["spacing"]
    return [round((box[2] - box[0]) * frame["columns"] * col, 2),
            round((box[3] - box[1]) * frame["rows"] * row, 2)]


def annotations(frame, pixels):
    path = frame["reference"]
    if path is None:
        return {"status": "unavailable", "regions": []}
    with Image.open(path) as img:
        jpeg = img.convert("RGB")
    width, height = jpeg.size
    native_ratio = frame["columns"] / frame["rows"]
    if abs(width / height / native_ratio - 1) > .04:
        return {"status": "incompatible", "regions": []}
    # Color JPEGs are resized copies. Reject likely crops, flips and unrelated images.
    size = (144, 144)
    original = np.asarray(Image.fromarray(pixels).resize(size, Image.Resampling.BILINEAR), dtype=float)
    gray = np.asarray(jpeg.convert("L").resize(size, Image.Resampling.BILINEAR), dtype=float)
    tissue = (original > 12) | (gray > 12)
    if (np.count_nonzero(tissue) < 100 or np.std(original[tissue]) < 1 or np.std(gray[tissue]) < 1
            or np.corrcoef(original[tissue], gray[tissue])[0, 1] < .85):
        return {"status": "incompatible", "regions": []}

    rgb = np.asarray(jpeg, dtype=np.int16)
    r, g, b = np.moveaxis(rgb, -1, 0)
    regions = []
    for color, primary, secondary, tertiary in (("blue", b, r, g), ("red", r, g, b), ("green", g, r, b)):
        marked = (primary > secondary + 38) & (primary > tertiary + 38)
        connected = ndi.binary_closing(marked, iterations=2)
        labels, count = ndi.label(connected, structure=np.ones((3, 3)))
        for index, bounds in enumerate(ndi.find_objects(labels, count), start=1):
            if bounds is None:
                continue
            subset = labels[bounds] == index
            dy, dx = subset.shape
            # Burned-in color rules and image borders can survive the JPEG threshold.
            if (min(dx, dy) < 7 or np.count_nonzero(subset) < 25
                    or min(dx, dy) / max(dx, dy) < .24):
                continue
            ys, xs = np.nonzero(subset)
            box = normalized_box(xs + bounds[1].start, ys + bounds[0].start, width, height)
            # An open stroke or an identification box can only be used as a box.
            regions.append({"box": box, "color": color, "size_mm": projected_size(box, frame)})
    return {"status": "available", "regions": regions}


def iou(a, b):
    def area(box):
        return max(0, box[2] - box[0]) * max(0, box[3] - box[1])
    intersection = area([max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])])
    union = area(a) + area(b) - intersection
    return intersection / union if union > 0 else 0
