"""Evaluate image-only proposals against recoverable publisher annotations."""
import argparse
from collections import Counter
import json
from pathlib import Path

from pydicom.errors import InvalidDicomError

from .catalog import Catalog, CYPRUS
from .references import iou
from .server import analyze, frame_key, reference


def detect_counts(candidates, annotations, threshold):
    available = set(range(len(annotations)))
    hits = 0
    for candidate in candidates:
        choices = [(iou(candidate["box"], annotations[i]["box"]), i) for i in available]
        value, index = max(choices, default=(0, None))
        if value >= threshold:
            hits += 1
            available.remove(index)
    return hits, len(candidates) - hits


def evaluate(catalog):
    summary = Counter(cases=0, paired_views=0, reference_images=0, reference_regions=0,
                      reference_empty_images=0, excluded_reference_images=0, analysis_errors=0,
                      candidate_pairs=0, paired_views_with_candidate_match=0,
                      hits_iou_025=0, hits_iou_050=0, unmatched_proposals_iou_025=0,
                      unmatched_proposals_iou_050=0)
    per_view = []
    for case in catalog.cases.values():
        if case["source"] != CYPRUS:
            continue
        summary["cases"] += 1
        for view, frames in case["views"].items():
            summary["paired_views"] += set(frames) == {"current", "prior"}
            try:
                result = analyze(frames)
            except (InvalidDicomError, ValueError, OSError, RuntimeError):
                summary["analysis_errors"] += 1
                per_view.append({"case": case["id"], "view": view, "status": "analysis_error"})
                continue
            matched = result["comparison"]["pairs"]
            summary["candidate_pairs"] += len(matched)
            summary["paired_views_with_candidate_match"] += bool(matched)
            record = {"case": case["id"], "view": view, "comparison": result["comparison"]["status"], "frames": {}}
            for stage, frame in frames.items():
                jpeg = frame["reference"]
                key = frame_key(frame)
                regions = {"status": "unavailable", "regions": []}
                if jpeg:
                    try:
                        stat = jpeg.stat()
                        regions = reference(*key, jpeg, (stat.st_size, stat.st_mtime_ns))
                    except (InvalidDicomError, ValueError, OSError, RuntimeError):
                        regions["status"] = "unreadable"
                if regions["status"] != "available":
                    summary["excluded_reference_images"] += 1
                    record["frames"][stage] = {"reference": regions["status"]}
                    continue
                targets = regions["regions"]
                # A green identification box may duplicate a red outline.
                targets = [t for t in targets if t["color"] != "green"
                           or not any(other["color"] == "red" and iou(t["box"], other["box"]) > .25 for other in targets)]
                summary["reference_images"] += 1
                summary["reference_regions"] += len(targets)
                summary["reference_empty_images"] += not targets
                counts = {"reference_regions": len(targets), "proposals": len(result[stage])}
                for key, threshold in (("025", .25), ("050", .50)):
                    hits, others = detect_counts(result[stage], targets, threshold)
                    summary["hits_iou_" + key] += hits
                    summary["unmatched_proposals_iou_" + key] += others
                    counts["hits_iou_" + key] = hits
                record["frames"][stage] = counts
            per_view.append(record)
    return {"scope": "Exploratory technical pilot, not a held-out clinical validation.",
            "reference": "Color overlays, gated by approximate image agreement. Counts include both time points.",
            "summary": summary, "index_issues": catalog.issues, "views": per_view}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("/mammography"))
    args = parser.parse_args()
    catalog = Catalog(args.data)
    catalog.refresh()
    print(json.dumps(evaluate(catalog), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
