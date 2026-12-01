"""Local HTTP interface for OncoMorphe's mammography workspace."""
import argparse
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
from urllib.parse import parse_qs, urlsplit

from pydicom.errors import InvalidDicomError

from .analysis import METHOD, match, prepare, propose
from .catalog import Catalog, CYPRUS
from . import cc_refinement,digital_eye
from .neural_inference import detector, neural_proposals
from .neural_input import METHOD as NEURAL_METHOD
from .pixels import display_pixels, fingerprint, preview
from .references import annotations

WEB = Path(__file__).resolve().parents[2] / "web"
STATIC = {
    "/": ("mammography/index.html", "text/html; charset=utf-8"),
    "/mammography.css": ("mammography/styles.css", "text/css; charset=utf-8"),
    "/mammography.js": ("mammography/app.js", "text/javascript; charset=utf-8"),
    "/frame-loader.js": ("frame-loader.js", "text/javascript; charset=utf-8"),
}
CASE = r"/api/cases/([0-9a-f]{16})"
VIEW = r"/([LR]-(?:CC|MLO))"


def frame_key(frame):
    return (frame["path"], fingerprint(frame["path"]), frame["spacing"],
            frame["rows"], frame["columns"])


@lru_cache(maxsize=16)
def findings(path, fingerprint_key, spacing, rows, columns):
    image = prepare(display_pixels(path))
    return image, list(propose(image, {"spacing": spacing, "rows": rows, "columns": columns}))


@lru_cache(maxsize=16)
def reference(path, fingerprint_key, spacing, rows, columns, jpeg, jpeg_key):
    return annotations({"reference": jpeg, "spacing": spacing, "rows": rows, "columns": columns},
                       display_pixels(path))


def analyze(views, neural=None, digital=None, refined=None, decoded_pixels=None):
    method = cc_refinement.METHOD if refined else digital_eye.METHOD if digital else NEURAL_METHOD if neural else METHOD
    result = {"method": method, "current": [], "prior": [],
              "comparison": {"status": "no_prior", "pairs": []}}
    if refined:
        result["detector_artifact"] = refined[1]
    elif digital:
        result["detector_artifact"] = digital[1]
    elif neural:
        result["operating_threshold"] = neural[1]
    if "current" not in views:
        result["comparison"]["status"] = "no_current_image"
        return result

    def find(frame):
        # A paired benchmark decodes each source once for all detectors.
        if decoded_pixels is None and refined is None and digital is None and neural is None:
            return findings(*frame_key(frame))
        pixels = (decoded_pixels[frame["path"]] if decoded_pixels is not None
                  else display_pixels(frame["path"]))
        if refined is not None:
            return prepare(pixels), cc_refinement.proposals(pixels, frame, refined)
        if digital is not None:
            return prepare(pixels), digital_eye.proposals(pixels, frame, digital)
        if neural is None:
            work = prepare(pixels)
            return work, list(propose(work, frame))
        return prepare(pixels), neural_proposals(pixels, frame, neural)

    current, result["current"] = find(views["current"])
    if "prior" in views:
        prior, result["prior"] = find(views["prior"])
        result["comparison"] = match(current, prior, result["current"], result["prior"])
    return result


def default_detector(catalog, case_id):
    """The measured research default applies to Cyprus; other sources keep baseline."""
    case = catalog.cases[case_id]
    if case["source"] == CYPRUS and digital_eye.detector(catalog.root) is not None:
        return "digital_eye"
    return "classical"


def handler(catalog):
    class Handler(BaseHTTPRequestHandler):
        server_version = "OncoMorphe"

        def send_payload(self, status, payload, content_type):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy",
                             "default-src 'self'; img-src 'self' blob:; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(payload)

        def send_json(self, status, body):
            self.send_payload(status, json.dumps(body, allow_nan=False).encode(), "application/json")

        def do_GET(self):
            try:
                if urlsplit("//" + self.headers.get("Host", "")).hostname not in ("localhost", "127.0.0.1", "::1"):
                    return self.send_json(403, {"error": "This workspace accepts local requests only."})
                path = urlsplit(self.path)
                self.route(path.path, parse_qs(path.query, max_num_fields=3))
            except (BrokenPipeError, ConnectionResetError):
                pass
            except KeyError:
                self.send_json(404, {"error": "Study, view or resource not found."})
            except (InvalidDicomError, ValueError, AttributeError, OSError, RuntimeError) as error:
                self.log_error("Mammography operation failed: %s", type(error).__name__)
                self.send_json(422, {"error": "This image or operation could not be processed."})

        def route(self, path, query):
            if path in STATIC:
                file, mime = STATIC[path]
                return self.send_payload(200, (WEB / file).read_bytes(), mime)
            if path == "/health":
                return self.send_json(200, {"status": "ok", "studies": len(catalog.cases), "issues": catalog.issues})
            if path == "/api/detectors":
                loaded = detector(catalog.root)
                digital = digital_eye.detector(catalog.root)
                refined = cc_refinement.detector(catalog.root)
                return self.send_json(200, {"classical": METHOD, "neural": NEURAL_METHOD if loaded else None,
                                            "digital_eye": digital_eye.METHOD if digital else None,
                                            "digital_eye_refined": cc_refinement.METHOD if refined else None})
            if path == "/api/cases":
                return self.send_json(200, catalog.overview())
            if match_case := re.fullmatch(CASE, path):
                description = catalog.describe(match_case[1])
                description["default_detector"] = default_detector(catalog, match_case[1])
                return self.send_json(200, description)
            if route := re.fullmatch(CASE + VIEW + r"/analyze", path):
                case, view = route.groups()
                selected = query["detector"][0] if "detector" in query else default_detector(catalog, case)
                neural = detector(catalog.root) if selected == "neural" else None
                digital = digital_eye.detector(catalog.root) if selected == "digital_eye" else None
                refined = cc_refinement.detector(catalog.root) if selected == "digital_eye_refined" else None
                if (selected not in {"classical", "neural", "digital_eye", "digital_eye_refined"}
                        or (selected == "neural" and neural is None)
                        or (selected == "digital_eye" and digital is None)
                        or (selected == "digital_eye_refined" and refined is None)):
                    return self.send_json(422, {"error": "The requested detector is unavailable."})
                return self.send_json(200, analyze(catalog.cases[case]["views"][view], neural, digital, refined))
            if route := re.fullmatch(CASE + VIEW + r"/(prior|current)/(image|reference)", path):
                case, view, stage, action = route.groups()
                frame = catalog.cases[case]["views"][view][stage]
                if action == "image":
                    return self.send_payload(200, preview(frame["path"]), "image/png")
                jpeg = frame["reference"]
                body = reference(*frame_key(frame), jpeg, fingerprint(jpeg)) if jpeg else {
                    "status": "unavailable", "regions": []}
                return self.send_json(200, body)
            raise KeyError(path)

    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("/mammography"))
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    catalog = Catalog(args.data)
    catalog.refresh()
    with ThreadingHTTPServer((args.host, args.port), handler(catalog)) as server:
        print(f"OncoMorphe · {len(catalog.cases)} studies · {len(catalog.issues)} source issues", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
