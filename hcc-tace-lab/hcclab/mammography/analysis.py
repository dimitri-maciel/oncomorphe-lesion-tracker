"""Transparent image-only baseline for mass proposals and temporal matching."""
from dataclasses import dataclass

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

from .references import projected_size

METHOD = "multiscale-contrast-v1"
MAX_PROPOSALS = 5


@dataclass(frozen=True)
class Mammogram:
    pixels: np.ndarray
    tissue: np.ndarray
    bounds: tuple

    def position(self, box):
        """Express a region center in the breast tissue bounding rectangle."""
        height, width = self.pixels.shape
        left, top, right, bottom = self.bounds
        x = ((box[0] + box[2]) / 2 * width - left) / (right - left)
        y = ((box[1] + box[3]) / 2 * height - top) / (bottom - top)
        return np.array([x, y])

    def patch(self, box):
        height, width = self.pixels.shape
        x1, y1, x2, y2 = box
        patch = self.pixels[int(y1 * height):int(np.ceil(y2 * height)),
                            int(x1 * width):int(np.ceil(x2 * width))]
        image = Image.fromarray(patch)
        return np.asarray(image.resize((24, 24), Image.Resampling.BILINEAR), dtype=float)


def prepare(pixels):
    image = Image.fromarray(pixels)
    image.thumbnail((768, 768), Image.Resampling.LANCZOS)
    gray = np.asarray(image)
    limit = max(7, float(np.percentile(gray, 30)) * .30)
    binary = ndi.binary_opening(gray > limit, iterations=3)
    labels, count = ndi.label(binary)
    if not count:
        raise ValueError("No breast field could be isolated.")
    sizes = np.bincount(labels.ravel())[1:]
    tissue = ndi.binary_fill_holes(labels == (int(sizes.argmax()) + 1))
    y, x = np.nonzero(tissue)
    if len(x) < .08 * gray.size or x.max() - x.min() < 60 or y.max() - y.min() < 60:
        raise ValueError("The breast field is too small for analysis.")
    return Mammogram(gray, tissue, (x.min(), y.min(), x.max() + 1, y.max() + 1))


def propose(work, frame, limit=MAX_PROPOSALS):
    """Rank bright, approximately compact structures at several spatial scales."""
    image = work.pixels.astype(np.float32) / 255
    interior = ndi.distance_transform_edt(work.tissue)
    gy, gx = np.gradient(ndi.gaussian_filter(image, 2))
    ranked = []
    for scale in (5, 8, 12, 18, 26):
        valid = interior > 2 * scale
        valid[:scale, :] = valid[-scale:, :] = False
        valid[:, :scale] = valid[:, -scale:] = False
        if np.count_nonzero(valid) < 100:
            continue
        response = ndi.gaussian_filter(image, scale) - ndi.gaussian_filter(image, scale * 2)
        values = response[valid]
        med = np.median(values)
        mad = max(float(np.median(np.abs(values - med))) * 1.4826, .008)
        maxima = response == ndi.maximum_filter(response, size=2 * scale + 1)
        y, x = np.nonzero(maxima & valid & (response > med + 2.2 * mad))
        sampled = sorted(zip(y, x), key=lambda p: float(response[p]), reverse=True)[:18]
        for row, col in sampled:
            sl = np.s_[row-scale:row+scale+1, col-scale:col+scale+1]
            covariance = np.array([[np.mean(gx[sl] ** 2), np.mean(gx[sl] * gy[sl])],
                                   [np.mean(gx[sl] * gy[sl]), np.mean(gy[sl] ** 2)]])
            low, high = np.linalg.eigvalsh(covariance)
            roundness = (low + 1e-8) / (high + 1e-8)
            score = float((response[row, col] - med) / mad * (.55 + .45 * roundness))
            ranked.append((score, row, col, scale))
    chosen = []
    height, width = image.shape
    for score, row, col, scale in sorted(ranked, reverse=True):
        if any(np.hypot(row - r, col - c) < max(scale, s) * 1.55 for r, c, s in chosen):
            continue
        # Segment a local half-height region rather than trusting the filter scale.
        radius = int(np.ceil(2.2 * scale))
        top, bottom = max(0, row - radius), min(height, row + radius + 1)
        left, right = max(0, col - radius), min(width, col + radius + 1)
        dy, dx = np.ogrid[top-row:bottom-row, left-col:right-col]
        distance_squared = dy ** 2 + dx ** 2
        selected = distance_squared <= (2.2 * scale) ** 2
        smooth = ndi.gaussian_filter(image[top:bottom, left:right], max(1.0, scale / 4))
        surround = selected & (distance_squared >= (1.8 * scale) ** 2)
        floor = float(np.median(smooth[surround]))
        center = float(smooth[row-top, col-left])
        if center <= floor + .008 or score < 2.0:
            continue
        labels, _ = ndi.label(selected & (smooth >= floor + .5 * (center - floor)))
        ys, xs = np.nonzero(labels == labels[row-top, col-left])
        ys, xs = ys + top, xs + left
        if len(xs) < 16:
            continue
        box = [float(xs.min() / width), float(ys.min() / height),
               float((xs.max() + 1) / width), float((ys.max() + 1) / height)]
        if min(box[2] - box[0], box[3] - box[1]) < .006:
            continue
        chosen.append((row, col, scale))
        yield {"box": box, "score": round(score, 3), "size_mm": projected_size(box, frame)}
        if len(chosen) == limit:
            break


def match(current_image, prior_image, current, prior):
    """Pair candidate regions without assigning weak or competing matches."""
    if not current:
        return {"status": "no_current_proposal", "pairs": []}
    if not prior:
        return {"status": "no_prior_match", "pairs": []}
    distances = np.full((len(current), len(prior)), np.inf)
    correlations = {}
    for i, region in enumerate(current):
        a = current_image.patch(region["box"])
        if a.std() < 1:
            continue
        for j, other in enumerate(prior):
            distance = np.linalg.norm(current_image.position(region["box"]) - prior_image.position(other["box"]))
            if distance > .12:
                continue
            b = prior_image.patch(other["box"])
            if b.std() < 1:
                continue
            corr = float(np.corrcoef(a.ravel(), b.ravel())[0, 1])
            if corr >= .45:
                distances[i, j] = float(distance + .20 * (1 - corr))
                correlations[i, j] = corr
    pairs = []
    for i, row in enumerate(distances):
        j = int(np.argmin(row))
        if not np.isfinite(row[j]) or np.argmin(distances[:, j]) != i:
            continue
        options = np.sort(np.concatenate((np.delete(row, j), np.delete(distances[:, j], i))))
        if options.size and options[0] - row[j] < .035:
            continue
        earlier, later = prior[j]["size_mm"], current[i]["size_mm"]
        delta = [round(b - a, 1) for a, b in zip(earlier, later)] if earlier and later else None
        pairs.append({"current": i, "prior": j, "appearance_correlation": round(correlations[i, j], 3),
                      "projected_change_mm": delta})
    return {"status": "candidate_match" if pairs else "no_prior_match", "pairs": pairs}
