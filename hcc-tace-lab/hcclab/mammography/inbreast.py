"""Read native INbreast images and expert OsiriX contours with explicit provenance."""
import csv
from hashlib import sha256
from pathlib import Path
import plistlib
import re

import numpy as np
from pydicom import dcmread

from .pixels import display_dataset, spacing

NAME = re.compile(r"(?P<image>\d+)_(?P<patient>[0-9a-f]{16})_MG_(?P<side>[LR])_(?P<view>CC|ML|FB)_ANON\.dcm")
POINT = re.compile(r"\(\s*([-+\d.eE]+)\s*,\s*([-+\d.eE]+)\s*\)")


def identity(filename, row):
    match = NAME.fullmatch(filename)
    if match is None:
        raise ValueError("Unrecognized INbreast filename.")
    fields = match.groupdict()
    view = "MLO" if fields["view"] == "ML" else fields["view"]
    if (fields["image"] != row["File Name"] or fields["side"] != row["Laterality"]
            or view != row["View"]):
        raise ValueError("Filename and source CSV disagree on image, side or projection.")
    # README.txt explicitly identifies filename token 2 as the anonymized patient ID.
    patient = sha256(("inbreast/" + fields["patient"]).encode()).hexdigest()[:16]
    return fields["image"], patient, fields["side"], view


def validate_header(ds):
    # The public de-identification export uses OT and removes mammography tags.
    # This exception is isolated to the audited INbreast source, never the app index.
    if ds.get("Modality") not in {"OT", "MG"}:
        raise ValueError("Unexpected INbreast source modality.")
    if int(ds.get("NumberOfFrames", 1)) != 1 or int(ds.get("SamplesPerPixel", 1)) != 1:
        raise ValueError("Expected one grayscale INbreast frame.")
    if ds.get("PhotometricInterpretation") not in {"MONOCHROME1", "MONOCHROME2"}:
        raise ValueError("Unsupported INbreast pixel representation.")
    if not 0 < int(ds.Rows) * int(ds.Columns) <= 32_000_000:
        raise ValueError("Unsupported INbreast image matrix.")
    if not ds.get("SOPInstanceUID"):
        raise ValueError("Missing INbreast source instance identity.")


def mass_contours(path, rows, columns):
    if path is None or not path.is_file():
        return None, {"status": "missing_xml"}
    if path.stat().st_size > 16 * 1024 * 1024:
        raise ValueError("Unexpectedly large annotation file.")
    images = plistlib.loads(path.read_bytes())["Images"]
    if len(images) != 1 or images[0]["ImageIndex"] != 0:
        raise ValueError("Annotation is not associated with one native frame.")
    regions = images[0]["ROIs"]
    if images[0]["NumberOfROIs"] != len(regions):
        raise ValueError("Annotation ROI count is inconsistent.")
    targets, categories = [], {}
    for index, region in enumerate(regions):
        name = region["Name"].strip()
        categories[name] = categories.get(name, 0) + 1
        if name.casefold() != "mass":
            continue
        if region.get("Type") != 15:
            raise ValueError("Mass annotation is not an OsiriX closed polygon.")
        points = []
        for value in region["Point_px"]:
            match = POINT.fullmatch(value)
            if match is None:
                raise ValueError("Invalid native polygon coordinate.")
            points.append(tuple(float(v) for v in match.groups()))
        if len(points) < 3 or len(points) != region["NumberOfPoints"]:
            raise ValueError("Mass contour is incomplete.")
        coordinates = np.asarray(points, dtype=float)
        if (not np.isfinite(coordinates).all() or (coordinates < 0).any()
                or (coordinates[:, 0] > columns).any() or (coordinates[:, 1] > rows).any()):
            raise ValueError("Mass contour lies outside the native image.")
        low, high = coordinates.min(axis=0), coordinates.max(axis=0)
        if (high <= low).any():
            raise ValueError("Mass contour has no two-dimensional extent.")
        targets.append({"box": [float(low[0] / columns), float(low[1] / rows),
                                float(high[0] / columns), float(high[1] / rows)],
                        "source_roi_index": index, "source_label": name, "polygon_xy": points})
    return targets, {"status": "available", "categories": categories, "source_rois": len(regions)}


def read_index(root):
    root = Path(root)
    with (root / "INbreast.csv").open(encoding="utf-8-sig", newline="") as source:
        metadata = list(csv.DictReader(source, delimiter=";"))
    rows = {}
    for row in metadata:
        key = row["File Name"].strip()
        if not key.isdecimal() or key in rows:
            raise ValueError("Source CSV contains invalid or duplicate image identifiers.")
        row["File Name"] = key
        rows[key] = row
    images, issues, identifiers = [], [], set()
    for path in sorted((root / "AllDICOMs").glob("*.dcm")):
        key = path.name.split("_")[0]
        if key not in rows:
            raise ValueError("An original DICOM has no CSV metadata.")
        row = rows[key]
        image_id, patient, side, view = identity(path.name, row)
        if image_id in identifiers:
            raise ValueError("Duplicate source image identifier.")
        identifiers.add(image_id)
        ds = dcmread(path, stop_before_pixels=True)
        validate_header(ds)
        if ds.get("ImageLaterality") and str(ds.ImageLaterality) != side:
            raise ValueError("DICOM and documented source laterality disagree.")
        if ds.get("ViewPosition") and str(ds.ViewPosition) != view:
            raise ValueError("DICOM and documented source projection disagree.")
        xml = root / "AllXML" / (image_id + ".xml")
        try:
            targets, annotation = mass_contours(xml, int(ds.Rows), int(ds.Columns))
        except (ValueError, KeyError, TypeError, OSError, plistlib.InvalidFileException) as error:
            targets, annotation = None, {"status": "invalid_xml", "reason": type(error).__name__, "detail": str(error)}
        if annotation["status"] != "available":
            issues.append({"image": image_id, **annotation})
        eligible = view in {"CC", "MLO"}
        if not eligible:
            issues.append({"image": image_id, "status": "unsupported_projection", "view": view})
        images.append({"id": image_id, "patient": patient,
                       "eligible_projection": eligible,
                       "acquisition_semester": row["Acquisition date"],
                       "frame": {"path": path, "rows": int(ds.Rows), "columns": int(ds.Columns),
                                 "side": side, "view": view, "spacing": spacing(ds),
                                 "reference": None, "uid": str(ds.SOPInstanceUID)},
                       "targets": targets, "annotation": annotation, "xml_path": xml if xml.exists() else None,
                       "source_modality": str(ds.Modality), "birads": row["Bi-Rads"],
                       "metadata_provenance": "Patient from filename per README; side/view independently matched to source CSV."})
    if identifiers != set(rows):
        raise ValueError("The CSV and original image inventory do not cover the same images.")
    return images, issues


def decode(path):
    ds = dcmread(path)
    validate_header(ds)
    pixels = display_dataset(ds)
    if pixels.shape != (int(ds.Rows), int(ds.Columns)):
        raise ValueError("Decoded matrix differs from source dimensions.")
    return pixels
