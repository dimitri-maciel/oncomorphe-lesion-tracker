"""Freeze source/overlap audits before evaluating deployed detectors on INbreast."""
import argparse
from collections import Counter
from hashlib import file_digest, sha256
import json
from pathlib import Path
import platform
import sys
from time import perf_counter
import importlib.metadata

import numpy as np
from PIL import Image

from . import inbreast
from .benchmark import THRESHOLDS, load_detector, matched_references, paired_change
from .catalog import Catalog, CYPRUS
from .pixels import display_pixels
from .server import analyze


def checksum(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def pixel_checksum(pixels):
    digest = sha256(str(pixels.shape).encode())
    digest.update(pixels.tobytes())
    return digest.hexdigest()


def signature(pixels):
    image = Image.fromarray(pixels).resize((64, 64), Image.Resampling.BILINEAR)
    values = np.asarray(image, dtype=np.float32)
    values -= values.mean()
    norm = float(np.linalg.norm(values))
    if norm < 1:
        raise ValueError("Cannot audit a blank image.")
    return values / norm


def code_hashes():
    return {p.name: checksum(p) for p in Path(__file__).parent.glob("*.py")}


def source_matches_checksum(path, expected):
    """Accept LF/CRLF checkout equivalents of the frozen detector source only."""
    content = path.read_bytes().replace(b"\r\n", b"\n")
    return expected in {sha256(content).hexdigest(),
                        sha256(content.replace(b"\n", b"\r\n")).hexdigest()}


def verify_model(models, protocol):
    model = Path(models) / "models" / "digital-eye-yolo11s-v2.onnx"
    if checksum(model) != protocol["onnx_sha256"]:
        raise ValueError("Deployed ONNX differs from the frozen protocol.")
    for name in ("analysis.py", "digital_eye.py"):
        if not source_matches_checksum(Path(__file__).parent / name, protocol["code_sha256"][name]):
            raise ValueError("A detector changed after the external protocol was frozen.")


def audit(cohort, development, models, protocol_path, output):
    protocol = json.loads(protocol_path.read_text())
    verify_model(models, protocol)
    images, issues = inbreast.read_index(cohort)
    if len(images) != 410:
        raise ValueError("The complete 410-image source distribution is required.")
    output.mkdir(parents=True, exist_ok=True)
    cache = output / "display-cache"
    cache.mkdir(exist_ok=True)
    catalog = Catalog(development)
    catalog.refresh()
    if catalog.issues:
        raise ValueError("Development source audit has unresolved index issues.")
    development_frames = []
    for case in catalog.cases.values():
        if case["source"] != CYPRUS:
            continue
        for view, frames in case["views"].items():
            for stage, frame in frames.items():
                development_frames.append((case["id"], view, stage, frame))
    if len(development_frames) != 400:
        raise ValueError("Overlap audit requires all 400 Cyprus images.")
    dev_pixels, dev_uids, vectors, dev_ids = {}, {}, [], []
    for number, (case, view, stage, frame) in enumerate(development_frames, 1):
        pixels = display_pixels(frame["path"])
        key = f"{case}/{view}/{stage}"
        dev_pixels[pixel_checksum(pixels)] = key
        dev_uids[sha256(frame["uid"].encode()).hexdigest()] = key
        vectors.append(signature(pixels).ravel())
        dev_ids.append(key)
        if number % 20 == 0:
            print(f"Overlap audit: decoded {number}/400 development images", file=sys.stderr, flush=True)
    matrix = np.asarray(vectors)
    collisions, near, records, local_pixels = [], [], [], {}
    max_similarity = -1.
    for number, image in enumerate(images, 1):
        frame = image["frame"]
        pixels = inbreast.decode(frame["path"])
        digest = pixel_checksum(pixels)
        uid_digest = sha256(frame["uid"].encode()).hexdigest()
        if digest in dev_pixels or uid_digest in dev_uids:
            collisions.append({"image": image["id"], "development_pixel_match": dev_pixels.get(digest),
                               "development_sop_match": dev_uids.get(uid_digest)})
        if digest in local_pixels:
            collisions.append({"image": image["id"], "internal_pixel_match": local_pixels[digest]})
        local_pixels[digest] = image["id"]
        small = signature(pixels)
        similarities = np.maximum(matrix @ small.ravel(), matrix @ np.fliplr(small).ravel())
        best = int(similarities.argmax())
        value = float(similarities[best])
        max_similarity = max(max_similarity, value)
        if value >= .995:
            near.append({"image": image["id"], "development_image": dev_ids[best], "correlation": value})
        np.save(cache / (image["id"] + ".npy"), pixels, allow_pickle=False)
        xml = image["xml_path"]
        records.append({"image": image["id"], "patient": image["patient"],
                        "acquisition_semester": image["acquisition_semester"],
                        "filename": frame["path"].name, "source_sha256": checksum(frame["path"]),
                        "sop_sha256": uid_digest, "display_sha256": digest,
                        "rows": frame["rows"], "columns": frame["columns"], "spacing": frame["spacing"],
                        "side": frame["side"], "view": frame["view"], "birads": image["birads"],
                        "source_modality": image["source_modality"],
                        "eligible_projection": image["eligible_projection"],
                        "annotation": image["annotation"], "targets": image["targets"],
                        "xml_sha256": checksum(xml) if xml else None,
                        "nearest_development_image": dev_ids[best], "nearest_image_correlation": value})
        if number % 20 == 0:
            print(f"Source audit: cached {number}/410 external images", file=sys.stderr, flush=True)
    extraction = json.loads((cohort.parent / "extraction.json").read_text())
    result = {"cohort": "INbreast Release 1.0, public distribution v1", "protocol": protocol,
              "source_archive_sha256": extraction["archive_sha256"],
              "source_csv_sha256": checksum(cohort / "INbreast.csv"),
              "source_readme_sha256": checksum(cohort / "README.txt"),
              "images": records, "issues": issues,
              "patients": len({r["patient"] for r in records}),
              "patient_semesters": len({(r["patient"], r["acquisition_semester"]) for r in records}),
              "overlap_audit": {"development_images": 400, "exact_collisions": collisions,
                                "near_duplicate_candidates": near, "near_duplicate_threshold": .995,
                                "max_thumbnail_correlation": max_similarity,
                                "scope": "Exact display/SOP matches and 64x64 full-frame or horizontal-mirror correlation screen; not an audit of private KETEM membership."},
              "independent_source_audit_passed": not collisions and not near,
              "metadata_scope": "OT export kept unchanged; patient key per source README, side/view per CSV and filename. Missing pixel spacing stays missing.",
              "code_sha256": code_hashes()}
    path = output / "audit.json"
    path.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    (output / "audit.sha256").write_text(checksum(path) + "\n")
    print(json.dumps({"images": len(records), "patients": result["patients"],
                      "exact_collisions": len(collisions), "near_candidates": len(near)}, indent=2))
    return result


def blank_counts():
    counts = Counter(images=0, targets=0, images_without_mass_targets=0)
    for key, _ in THRESHOLDS:
        counts["hits_iou_" + key] = 0
        counts["unmatched_proposals_iou_" + key] = 0
    return counts


def run(cohort, models, output):
    audit_path = output / "audit.json"
    if checksum(audit_path) != (output / "audit.sha256").read_text().strip():
        raise ValueError("Source audit lock changed.")
    source = json.loads(audit_path.read_text())
    if not source["independent_source_audit_passed"]:
        raise ValueError("Resolve source-overlap candidates before running independent evaluation.")
    if source["code_sha256"] != code_hashes():
        raise ValueError("Code changed after the pre-inference audit lock.")
    verify_model(models, source["protocol"])
    if checksum(cohort / "INbreast.csv") != source["source_csv_sha256"]:
        raise ValueError("Source CSV changed.")
    names = ("classical", "digital_eye")
    loaded = {name: load_detector(models, name) for name in names}
    reports = {name: {"configuration": loaded[name][1], "summary": blank_counts(),
                      "by_projection": {p: blank_counts() for p in ("CC", "MLO")},
                      "analysis_seconds": 0., "images": [], "errors": []} for name in names}
    matched = {name: {key: set() for key, _ in THRESHOLDS} for name in names}
    reference_counts = Counter()
    eligible = [r for r in source["images"] if r["eligible_projection"] and r["annotation"]["status"] == "available"]
    for number, record in enumerate(eligible, 1):
        original = cohort / "AllDICOMs" / record["filename"]
        if checksum(original) != record["source_sha256"]:
            raise ValueError("A source DICOM changed after audit.")
        xml = cohort / "AllXML" / (record["image"] + ".xml")
        if checksum(xml) != record["xml_sha256"]:
            raise ValueError("An expert annotation changed after audit.")
        pixels = np.load(output / "display-cache" / (record["image"] + ".npy"), allow_pickle=False)
        pixels.setflags(write=False)
        if pixels.dtype != np.uint8 or pixels.shape != (record["rows"], record["columns"]) or pixel_checksum(pixels) != record["display_sha256"]:
            raise ValueError("Decoded image cache changed after audit.")
        frame = {k: record[k] for k in ("rows", "columns", "spacing", "side", "view")}
        frame.update(path=original, reference=None)
        targets = record["targets"]
        reference_counts[record["patient"]] += len(targets)
        for name in names:
            report = reports[name]
            start = perf_counter()
            error_type = None
            try:
                result = analyze({"current": frame}, decoded_pixels={original: pixels}, **loaded[name][0])
                proposals = result["current"]
            except (ValueError, OSError, RuntimeError) as error:
                error_type = type(error).__name__
                report["errors"].append({"image": record["image"], "error_type": error_type})
                proposals = []
            elapsed = perf_counter() - start
            report["analysis_seconds"] += elapsed
            counts = {"image": record["image"], "patient": record["patient"], "view": record["view"],
                      "side": record["side"], "acquisition_semester": record["acquisition_semester"],
                      "reference_label": "Mass", "reference_regions": len(targets),
                      "candidates": proposals, "analysis_seconds": elapsed,
                      "status": "analysis_error" if error_type else "completed", "error_type": error_type}
            for summary in (report["summary"], report["by_projection"][record["view"]]):
                summary["images"] += 1
                summary["targets"] += len(targets)
                summary["images_without_mass_targets"] += not targets
            for key, threshold in THRESHOLDS:
                found = matched_references(proposals, targets, threshold)
                matched[name][key].update((record["patient"], record["image"], index) for index in found)
                counts["matched_reference_indices_iou_" + key] = sorted(found)
                for summary in (report["summary"], report["by_projection"][record["view"]]):
                    summary["hits_iou_" + key] += len(found)
                    summary["unmatched_proposals_iou_" + key] += len(proposals) - len(found)
            report["images"].append(counts)
        if number % 10 == 0:
            print(f"Evaluated {number}/{len(eligible)} eligible external images", file=sys.stderr, flush=True)
    changes = {"iou_" + key: paired_change(matched[names[0]][key], matched[names[1]][key], reference_counts)
               for key, _ in THRESHOLDS}
    result = {"scope": "Frozen external INbreast localization evaluation; not a prospective clinical validation or longitudinal identity test.",
              "reference": "Native expert OsiriX closed polygons named Mass, converted to vertex-envelope rectangles; no clipping or warping.",
              "source_audit_sha256": checksum(audit_path), "source_archive_sha256": source["source_archive_sha256"],
              "source_images": len(source["images"]), "evaluated_images": len(eligible),
              "evaluated_patients": len(reference_counts), "source_patients": source["patients"],
              "valid_comparison": bool(eligible) and sum(reference_counts.values()) > 0 and not any(reports[n]["errors"] for n in names),
              "error_policy": "All eligible images remain in the denominator; failed analyses count as missed references and invalidate the comparison.",
              "exclusions": source["issues"], "detectors": reports, "paired_changes": changes,
              "code_sha256": code_hashes(), "python": platform.python_version(), "platform": platform.platform(),
              "versions": {p: importlib.metadata.version(p) for p in ("numpy", "scipy", "pydicom", "Pillow", "onnxruntime")},
              "independence_limit": "Different published institutional source and source-overlap audit against Cyprus. Individual membership of the private KETEM training set cannot be independently inspected.",
              "unmatched_scope": "Unmatched mass proposals under the available reference policy, not verified false-positive cancer diagnoses."}
    (output / "results.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({name: reports[name]["summary"] for name in names}, indent=2))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("audit", "run"))
    parser.add_argument("--cohort", type=Path, required=True)
    parser.add_argument("--models", type=Path, required=True, help="Mammography root containing models/.")
    parser.add_argument("--development", type=Path, help="Mammography root containing cyprus/raw, required for audit.")
    parser.add_argument("--protocol", type=Path, help="Protocol frozen before inference, required for audit.")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.action == "audit":
        if args.development is None or args.protocol is None:
            parser.error("audit requires --development and --protocol")
        audit(args.cohort, args.development, args.models, args.protocol, args.output)
    else:
        run(args.cohort, args.models, args.output)


if __name__ == "__main__":
    main()
