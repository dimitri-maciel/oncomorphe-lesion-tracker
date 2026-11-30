"""Source-aware indexing of the local longitudinal and Mexican cohorts."""
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
import re

from pydicom.errors import InvalidDicomError

from .pixels import source_header, spacing

CYPRUS = "Sequential Mammograms (Cyprus)"
MEXICO = "Mammo-MX (Mexico)"
SOURCES = {
    CYPRUS: "https://doi.org/10.5281/zenodo.11446259",
    MEXICO: "https://doi.org/10.5281/zenodo.17740027",
}
VIEWS = ("CC", "MLO")
CYPRUS_FOLDERS = ("Normal_cases", "Benign_cases", "Malignant_cases")
MEXICO_NAME = re.compile(r"\d{6}_([RL])_(CC|MLO)_B([0-6])_D[1-4](?:\.dcm)?", re.I)


def public_id(value):
    return sha256(value.encode()).hexdigest()[:16]


def metadata(path, side, view, reference=None, birads=None):
    ds = source_header(path)
    if (str(ds.get("ViewPosition", "")) != view
            or str(ds.get("ImageLaterality", ds.get("Laterality", ""))) != side):
        raise ValueError("DICOM laterality or view disagrees with the source index.")
    return {
        "path": path, "reference": reference, "side": side, "view": view,
        "rows": int(ds.Rows), "columns": int(ds.Columns),
        "spacing": spacing(ds), "birads": birads,
        "uid": str(ds.SOPInstanceUID), "study": str(ds.StudyInstanceUID),
    }


def cyprus_cases(root, issues):
    """Only group dates when the publisher explicitly identifies a pair."""
    for group in CYPRUS_FOLDERS:
        for folder in sorted(root.joinpath(group).glob("[0-9]*")):
            if not folder.is_dir() or not folder.name.isdecimal():
                continue
            views = defaultdict(dict)
            files = defaultdict(list)
            for path in folder.iterdir():
                if path.is_file():
                    files[path.name.casefold()].append(path)
            for view in VIEWS:
                for stage, suffix in (("prior", "prior"), ("current", "recent")):
                    acquisitions = files[f"{view}_{suffix}.dcm".casefold()]
                    if len(acquisitions) > 1:
                        issues.append(f"{CYPRUS}: duplicate {stage} {view} acquisition.")
                    if len(acquisitions) != 1:
                        continue
                    path = acquisitions[0]
                    refs = files[f"{view}_{suffix}_gt.jpg".casefold()]
                    try:
                        ds = source_header(path)
                        side = str(ds.get("ImageLaterality", ds.get("Laterality", "")))
                        if side not in {"L", "R"}:
                            raise ValueError("A mammogram has unknown laterality.")
                        views[f"{side}-{view}"][stage] = metadata(
                            path, side, view, reference=refs[0] if len(refs) == 1 else None)
                    except (InvalidDicomError, ValueError, AttributeError, OSError) as error:
                        issues.append(f"{CYPRUS}: {type(error).__name__} in {stage} {view}.")
            for view, pair in views.items():
                if set(pair) == {"current", "prior"} and pair["current"]["uid"] == pair["prior"]["uid"]:
                    issues.append(f"{CYPRUS}: repeated SOP instance in {view}.")
                    del pair["prior"]
            if views:
                yield public_id(f"cyprus/{group}/{folder.name}"), dict(views)


def mexico_cases(root, issues):
    """Group projections by StudyInstanceUID, never across studies."""
    studies = defaultdict(lambda: defaultdict(list))
    for path in sorted(root.glob("B*/*")):
        match = MEXICO_NAME.fullmatch(path.name)
        if not path.is_file() or not match:
            continue
        side, view, category = match.groups()
        try:
            frame = metadata(path, side.upper(), view.upper(), birads=int(category))
        except (InvalidDicomError, ValueError, AttributeError, OSError) as error:
            issues.append(f"{MEXICO}: {type(error).__name__} in a {view.upper()} image.")
            continue
        studies[frame["study"]][f"{side.upper()}-{view.upper()}"].append(frame)
    for study, views in studies.items():
        # Ambiguous duplicate views are kept separate and never compared.
        case_id = public_id(f"mexico/{study}")
        unique = {}
        for view, frames in views.items():
            if len(frames) == 1:
                unique[view] = {"current": frames[0]}
            else:
                for frame in frames:
                    yield public_id(f"mexico/{frame['uid']}"), {view: {"current": frame}}
        if unique:
            yield case_id, unique


class Catalog:
    def __init__(self, root):
        self.root = Path(root)
        self.cases = {}
        self.issues = []

    def refresh(self):
        cases, issues = {}, []
        for source, folder, reader in ((CYPRUS, "cyprus", cyprus_cases), (MEXICO, "mexico", mexico_cases)):
            try:
                for case_id, views in reader(self.root / folder / "raw", issues):
                    cases[case_id] = {"id": case_id, "source": source, "views": views}
            except (ValueError, AttributeError, OSError) as error:
                # Avoid returning paths or patient identifiers from parser exceptions.
                issues.append(f"{source}: {type(error).__name__} while indexing a source.")
        self.cases, self.issues = cases, issues

    def overview(self):
        return [
            {"id": case["id"], "source": case["source"],
             "paired": any("current" in v and "prior" in v for v in case["views"].values())}
            for case in self.cases.values()
        ]

    def describe(self, case_id):
        case = self.cases[case_id]
        return {
            "id": case_id, "source": case["source"], "citation": SOURCES[case["source"]],
            "views": {
                key: {
                    stage: {**{k: frame[k] for k in ("side", "view", "rows", "columns", "spacing", "birads")},
                            "has_reference": frame["reference"] is not None}
                    for stage, frame in views.items()
                } for key, views in sorted(case["views"].items())
            },
        }
