"""Download and safely extract the public, literature-cited INbreast distribution."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from hashlib import file_digest, sha256
import json
from pathlib import Path, PurePosixPath
import stat
import sys
import time
from urllib.request import Request, urlopen
from zipfile import ZipFile

URL = "https://www.kaggle.com/api/v1/datasets/download/ramanathansp20/inbreast-dataset?datasetVersionNumber=1"
ARCHIVE_BYTES = 2074630259
ARCHIVE_SHA256 = "ed1afe8810ebb397794649c770b651d9292918ba2bff85aadb9890f5a35566de"
EXPANDED_BYTES = 9005839100
CHUNK_BYTES = 32 * 1024 * 1024


def download(root, workers=8):
    root.mkdir(parents=True, exist_ok=True)
    archive = root / "inbreast-dataset-v1.zip"
    if archive.exists() and archive.stat().st_size == ARCHIVE_BYTES:
        return archive
    parts = root / "download-parts"
    parts.mkdir(exist_ok=True)
    with urlopen(Request(URL, headers={"Range": "bytes=0-0"}), timeout=90) as response:
        if response.status != 206 or response.headers.get("Content-Range") != f"bytes 0-0/{ARCHIVE_BYTES}":
            raise ValueError("Public distribution byte range or archive size changed.")
        resource = response.url
        response.read()
    jobs = [(i, start, min(ARCHIVE_BYTES - 1, start + CHUNK_BYTES - 1))
            for i, start in enumerate(range(0, ARCHIVE_BYTES, CHUNK_BYTES))]

    def fetch(job):
        index, start, end = job
        path = parts / f"{index:04d}.chunk"
        if path.exists() and path.stat().st_size == end - start + 1:
            return index, path.stat().st_size
        for attempt in range(3):
            try:
                with urlopen(Request(resource, headers={"Range": f"bytes={start}-{end}"}), timeout=90) as response:
                    if response.status != 206 or response.headers.get("Content-Range") != f"bytes {start}-{end}/{ARCHIVE_BYTES}":
                        raise ValueError("Unexpected archive byte range.")
                    pending = path.with_suffix(".part")
                    length = 0
                    with pending.open("wb") as output:
                        while block := response.read(1024 * 1024):
                            output.write(block)
                            length += len(block)
                    if length != end - start + 1:
                        raise ValueError("Incomplete archive byte range.")
                    pending.replace(path)
                    return index, length
            except (OSError, ValueError):
                if attempt == 2:
                    raise
                time.sleep(2 * (attempt + 1))

    completed = 0
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for future in as_completed([pool.submit(fetch, job) for job in jobs]):
            index, length = future.result()
            completed += length
            print(f"Part {index}: {completed}/{ARCHIVE_BYTES} bytes ({completed / ARCHIVE_BYTES:.1%})", flush=True)
    pending = archive.with_suffix(".zip.assembling")
    with pending.open("wb") as output:
        for index, _, _ in jobs:
            with (parts / f"{index:04d}.chunk").open("rb") as source:
                while block := source.read(4 * 1024 * 1024):
                    output.write(block)
    if pending.stat().st_size != ARCHIVE_BYTES:
        raise ValueError("Assembled archive has an unexpected size.")
    pending.replace(archive)
    return archive


def safe_target(root, name):
    if "\\" in name or ":" in name:
        raise ValueError("Unsafe archive path.")
    relative = PurePosixPath(name)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("Unsafe archive path.")
    result = root.joinpath(*relative.parts).resolve()
    if not result.is_relative_to(root.resolve()):
        raise ValueError("Archive path leaves the destination.")
    return result


def extract(archive, root):
    with archive.open("rb") as stream:
        archive_sha = file_digest(stream, "sha256").hexdigest()
    if archive_sha != ARCHIVE_SHA256:
        raise ValueError("Archive SHA256 differs from the audited public distribution.")
    records = []
    with ZipFile(archive) as source:
        entries = source.infolist()
        if sum(e.file_size for e in entries) != EXPANDED_BYTES:
            raise ValueError("Archive inventory differs from the audited public distribution.")
        seen = set()
        for entry in entries:
            target = safe_target(root, entry.filename)
            if stat.S_ISLNK(entry.external_attr >> 16):
                raise ValueError("Archive symlinks are unsupported.")
            if str(target).casefold() in seen:
                raise ValueError("Duplicate archive path.")
            seen.add(str(target).casefold())
            relative = PurePosixPath(entry.filename)
            parent = relative.parent.name
            selected = ((parent == "AllDICOMs" and relative.suffix == ".dcm")
                        or (parent == "AllXML" and relative.suffix == ".xml")
                        or relative.name in {"INbreast.csv", "README.txt", "inbreastBuilder.m"})
            if entry.is_dir() or not selected:
                continue
            if entry.file_size > 128 * 1024 * 1024:
                raise ValueError("Unexpectedly large source file.")
            target.parent.mkdir(parents=True, exist_ok=True)
            pending = target.with_suffix(target.suffix + ".part")
            checksum = sha256()
            # ZipFile checks CRC before a source member completes.
            with source.open(entry) as incoming, pending.open("wb") as output:
                while block := incoming.read(1024 * 1024):
                    output.write(block)
                    checksum.update(block)
            pending.replace(target)
            records.append({"path": entry.filename, "bytes": entry.file_size,
                            "crc32": entry.CRC, "sha256": checksum.hexdigest()})
    report = {"source_url": URL, "source_version": 1, "archive_bytes": ARCHIVE_BYTES,
              "archive_sha256": archive_sha, "expanded_bytes": EXPANDED_BYTES,
              "source_paper": "10.1016/j.acra.2011.09.014",
              "distribution_cited_by": "10.1038/s41597-023-02430-6",
              "distribution_license_field": "Unknown; no additional license inferred",
              "selected_files": records, "source_members": len(entries),
              "excluded_members": "Medical reports, binary ROI duplicates and pectoral contours not used."}
    (root / "extraction.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destination", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=8, choices=range(1, 17))
    args = parser.parse_args()
    archive = download(args.destination, args.workers)
    report = extract(archive, args.destination)
    print(json.dumps({"archive_sha256": report["archive_sha256"], "extracted_files": len(report["selected_files"])}, indent=2))


if __name__ == "__main__":
    main()
