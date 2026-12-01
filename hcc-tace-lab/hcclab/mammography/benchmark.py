"""Compare frozen detectors on identical images and recoverable publisher overlays."""
import argparse
from collections import Counter
from hashlib import file_digest, sha256
import json
from pathlib import Path
import platform
import sys
from time import perf_counter

import numpy as np
from pydicom.errors import InvalidDicomError

from . import analysis, digital_eye
from .catalog import Catalog, CYPRUS
from .pixels import display_pixels
from .references import annotations, iou
from .server import analyze

SCOPE = "Exploratory development comparison on Cyprus v2, not a held-out clinical validation."
REFERENCE = "Color overlays, gated by approximate image agreement. Counts include both time points."
DETECTORS = ("classical", "digital_eye")
THRESHOLDS = (("025", .25), ("050", .50), ("065", .65), ("075", .75))
ERRORS = (InvalidDicomError, ValueError, OSError, RuntimeError)


def matched_references(candidates, targets, threshold):
    """Keep the original score-ordered, one-to-one matching policy."""
    available = set(range(len(targets)))
    matched = set()
    for candidate in candidates:
        choices = [(iou(candidate["box"], targets[i]["box"]), i) for i in available]
        value, index = max(choices, default=(0, None))
        if value >= threshold:
            matched.add(index)
            available.remove(index)
    return matched


def detect_counts(candidates, annotations, threshold):
    hits = len(matched_references(candidates, annotations, threshold))
    return hits, len(candidates) - hits


def load_detector(root, name):
    if name == "classical":
        return {}, {"method": analysis.METHOD, "max_proposals": analysis.MAX_PROPOSALS}
    if name == "digital_eye":
        loaded = digital_eye.detector(root)
        if loaded is None:
            raise ValueError("Digital Eye is unavailable: install the verified ONNX model and manifest first.")
        return {"digital": loaded}, dict(loaded[1])
    raise ValueError("Unknown detector: " + name)


def empty_summary():
    summary = Counter(cases=0, paired_views=0, reference_images=0, reference_regions=0,
                   reference_empty_images=0, excluded_reference_images=0, analysis_errors=0,
                   candidate_pairs=0, paired_views_with_candidate_match=0,
                   hits_iou_025=0, hits_iou_050=0, unmatched_proposals_iou_025=0,
                   unmatched_proposals_iou_050=0)
    for key, _ in THRESHOLDS:
        summary["hits_iou_" + key] = 0
        summary["unmatched_proposals_iou_" + key] = 0
    return summary


def projection_summary(views, projection):
    summary = Counter(reference_images=0, reference_regions=0, excluded_reference_images=0)
    for key, _ in THRESHOLDS:
        summary["hits_iou_" + key] = summary["unmatched_proposals_iou_" + key] = 0
    for view in views:
        if not view["view"].endswith(projection):
            continue
        for frame in view.get("frames", {}).values():
            if frame["reference"] != "available":
                summary["excluded_reference_images"] += 1
                continue
            summary["reference_images"] += 1
            summary["reference_regions"] += frame["reference_regions"]
            for key, _ in THRESHOLDS:
                hits = frame["hits_iou_" + key]
                summary["hits_iou_" + key] += hits
                summary["unmatched_proposals_iou_" + key] += frame["proposals"] - hits
    return summary


def reference_targets(frame, pixels):
    if not frame["reference"]:
        return "unavailable", []
    try:
        regions = annotations(frame, pixels)
    except ERRORS:
        return "unreadable", []
    if regions["status"] != "available":
        return regions["status"], []
    targets = regions["regions"]
    # A green identification box may duplicate a red outline.
    return "available", [t for t in targets if t["color"] != "green"
                         or not any(other["color"] == "red" and iou(t["box"], other["box"]) > .25
                                    for other in targets)]


def paired_change(baseline, candidate, counts_by_case):
    """Resample patients, keeping both dates and both projections together."""
    cases = sorted(counts_by_case)
    totals = np.array([counts_by_case[c] for c in cases])
    changes = np.array([sum(key[0] == c for key in candidate) - sum(key[0] == c for key in baseline)
                        for c in cases])
    rng = np.random.default_rng(721407)
    draws = rng.integers(0, len(cases), size=(2000, len(cases))) if cases else np.empty((0, 0), int)
    denominator = totals[draws].sum(axis=1) if cases else np.array([])
    valid = denominator > 0
    distribution = changes[draws[valid]].sum(axis=1) / denominator[valid] if valid.any() else []
    interval = np.percentile(distribution, [2.5, 97.5]).tolist() if len(distribution) else None
    return {"retained": len(baseline & candidate), "gained": len(candidate - baseline),
            "lost": len(baseline - candidate),
            "reference_hit_fraction_difference": (len(candidate) - len(baseline)) / sum(totals) if sum(totals) else None,
            "patient_bootstrap_95_interval": interval, "bootstrap_replicates": 2000, "bootstrap_seed": 721407}


def compare(catalog, names, progress=None):
    if not names or len(set(names)) != len(names):
        raise ValueError("Specify distinct detectors.")
    loaded = {name: load_detector(catalog.root, name) for name in names}
    reports = {name: {"scope": SCOPE, "reference": REFERENCE, "detector": name,
                      "configuration": loaded[name][1], "summary": empty_summary(),
                      "analysis_seconds": 0., "views": [], "index_issues": list(catalog.issues)} for name in names}
    hits = {name: {key: set() for key, _ in THRESHOLDS} for name in names}
    reference_counts = Counter()
    inventory = []
    decode_seconds = 0.
    completed = 0
    for case in catalog.cases.values():
        if case["source"] != CYPRUS:
            continue
        reference_counts[case["id"]] += 0
        for report in reports.values():
            report["summary"]["cases"] += 1
        for view, frames in case["views"].items():
            for report in reports.values():
                report["summary"]["paired_views"] += set(frames) == {"current", "prior"}
            start = perf_counter()
            try:
                pixels = {f["path"]: display_pixels(f["path"]) for f in frames.values()}
                for array in pixels.values():
                    array.setflags(write=False)
            except ERRORS as error:
                for report in reports.values():
                    report["summary"]["analysis_errors"] += 1
                    report["views"].append({"case": case["id"], "view": view, "status": "decode_error",
                                            "error_type": type(error).__name__})
                continue
            finally:
                decode_seconds += perf_counter() - start
            targets = {stage: reference_targets(f, pixels[f["path"]]) for stage, f in frames.items()}
            for stage, f in frames.items():
                status, boxes = targets[stage]
                reference_counts[case["id"]] += len(boxes)
                stat = f["path"].stat()
                inventory.append({"case": case["id"], "view": view, "stage": stage,
                                  "source_bytes": stat.st_size, "source_mtime_ns": stat.st_mtime_ns,
                                  "sop_sha256": sha256(f["uid"].encode()).hexdigest(),
                                  "reference_status": status, "targets": boxes})
            for name, report in reports.items():
                start = perf_counter()
                try:
                    result = analyze(frames, decoded_pixels=pixels, **loaded[name][0])
                except ERRORS as error:
                    report["summary"]["analysis_errors"] += 1
                    report["views"].append({"case": case["id"], "view": view, "status": "analysis_error",
                                            "error_type": type(error).__name__})
                    continue
                finally:
                    report["analysis_seconds"] += perf_counter() - start
                summary = report["summary"]
                summary["candidate_pairs"] += len(result["comparison"]["pairs"])
                summary["paired_views_with_candidate_match"] += bool(result["comparison"]["pairs"])
                record = {"case": case["id"], "view": view, "comparison": result["comparison"]["status"], "frames": {}}
                for stage in frames:
                    status, boxes = targets[stage]
                    proposals = result[stage]
                    counts = {"reference": status, "proposals": len(proposals), "candidates": proposals}
                    record["frames"][stage] = counts
                    if status != "available":
                        summary["excluded_reference_images"] += 1
                        continue
                    summary["reference_images"] += 1
                    summary["reference_regions"] += len(boxes)
                    summary["reference_empty_images"] += not boxes
                    counts["reference_regions"] = len(boxes)
                    for key, threshold in THRESHOLDS:
                        matched = matched_references(proposals, boxes, threshold)
                        summary["hits_iou_" + key] += len(matched)
                        summary["unmatched_proposals_iou_" + key] += len(proposals) - len(matched)
                        counts["matched_reference_indices_iou_" + key] = sorted(matched)
                        counts["hits_iou_" + key] = len(matched)
                        hits[name][key].update((case["id"], view, stage, index) for index in matched)
                report["views"].append(record)
            completed += 1
            if progress:
                progress(completed, case["id"], view)
    inventory.sort(key=lambda f: (f["case"], f["view"], f["stage"]))
    baseline = names[0]
    comparisons = {}
    for report in reports.values():
        report["by_projection"] = {p: projection_summary(report["views"], p) for p in ("CC", "MLO")}
    for name in names[1:]:
        comparisons[name] = {"baseline": baseline,
                             "valid": bool(inventory) and not catalog.issues and not any(
                                 reports[n]["summary"]["analysis_errors"] for n in (baseline, name))}
        for key, _ in THRESHOLDS:
            comparisons[name]["iou_" + key] = paired_change(hits[baseline][key], hits[name][key], reference_counts)
    return {"scope": SCOPE, "detectors": reports, "comparisons": comparisons,
            "shared_decode_seconds": decode_seconds,
            "source_inventory_sha256": sha256(json.dumps(inventory, sort_keys=True).encode()).hexdigest(),
            "source_inventory": inventory, "python": platform.python_version(),
            "code_sha256": {p.name: sha256(p.read_bytes()).hexdigest() for p in Path(__file__).parent.glob("*.py")}}


def evaluate(catalog, detector="classical"):
    return compare(catalog, [detector])["detectors"][detector]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("/mammography"))
    parser.add_argument("--detector", choices=DETECTORS, action="append", help="Repeat to compare frozen detectors in one run.")
    parser.add_argument("--archive", type=Path, help="Hash the source archive for the run provenance; never extracts or modifies it.")
    args = parser.parse_args()
    catalog = Catalog(args.data)
    catalog.refresh()
    def progress(count, case, view):
        print(f"Evaluated {count} views; case {case}, {view}", file=sys.stderr, flush=True)
    try:
        report = compare(catalog, args.detector or ["classical"], progress=progress)
        if args.archive:
            with args.archive.open("rb") as stream:
                report["source_archive_sha256"] = file_digest(stream, "sha256").hexdigest()
        if len(report["detectors"]) == 1:
            single = next(iter(report["detectors"].values()))
            # Preserve the original CLI's top-level summary for single-detector consumers.
            report.update(single)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
