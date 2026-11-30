"""Prepare the published OncoMorphe pilot without storing medical files in Git."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import md5
from pathlib import Path
import re
import shutil
import struct
from urllib.request import Request, urlopen
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile
import zlib

CYPRUS_URL = "https://zenodo.org/records/11446259/files/Dataset.zip?download=1"
CYPRUS_SIZE = 3252762174
MEXICO_RECORD = "https://zenodo.org/records/17740027/files"
PILOT_CASES = {1, 2, 3, 4, 10, 11}
CYPRUS_MEMBER = re.compile(
    r"Dataset/((?:Benign|Malignant|Normal)_cases)/(\d+)/((?:CC|MLO)_(?:prior|recent)(?:\.dcm|_gt\.jpg))",
    re.IGNORECASE,
)
MX_MEMBER = re.compile(r"B([0-6])/(\d{6}_[RL]_(?:CC|MLO)_B[0-6]_D[1-4](?:\.dcm)?)", re.IGNORECASE)


def fetch_range(first, last):
    request = Request(CYPRUS_URL, headers={"Range": f"bytes={first}-{last}"})
    with urlopen(request, timeout=180) as response:
        expected = f"bytes {first}-{last}/{CYPRUS_SIZE}"
        if response.status != 206 or response.headers.get("Content-Range") != expected:
            raise ValueError("Zenodo did not return the expected published archive range.")
        data = response.read(last - first + 2)
    if len(data) != last - first + 1:
        raise ValueError("The archive range was incomplete.")
    return data


def cases_from_directory(tail, offset):
    end = tail.rfind(b"PK\x05\x06")
    if end < 0:
        raise ValueError("ZIP end of central directory is missing.")
    number, _, start = struct.unpack_from("<HII", tail, end + 10)
    index = start - offset
    results = {}
    for _ in range(number):
        header = struct.unpack_from("<4s6H3L5H2L", tail, index)
        if header[0] != b"PK\x01\x02":
            raise ValueError("ZIP central directory did not match the published format.")
        length, extra, comment = header[10:13]
        path = tail[index + 46:index + 46 + length].decode()
        index += 46 + length + extra + comment
        entry = CYPRUS_MEMBER.fullmatch(path)
        if entry and int(entry[2]) in PILOT_CASES:
            results.setdefault((entry[1], entry[2]), []).append((entry[3], header))
    return results


def write_file(destination, data):
    destination.parent.mkdir(parents=True, exist_ok=True)
    pending = destination.with_name(destination.name + ".part")
    pending.write_bytes(data)
    pending.replace(destination)


def fetch_case(root, key, entries):
    if len(entries) != 8:
        raise ValueError("A selected case in the published index is incomplete.")
    entries.sort(key=lambda item: item[1][-1])
    directory = root.joinpath(*key)
    if all((directory / name).is_file() and (directory / name).stat().st_size == header[9]
           for name, header in entries):
        return
    first = entries[0][1][-1]
    last = entries[-1][1][-1] + entries[-1][1][8] + 256
    blob = fetch_range(first, last)
    for name, header in entries:
        i = header[-1] - first
        local = struct.unpack_from("<4s5H3L2H", blob, i)
        if local[0] != b"PK\x03\x04" or header[4] not in (ZIP_STORED, ZIP_DEFLATED):
            raise ValueError("ZIP member format is not supported.")
        start = i + 30 + local[-2] + local[-1]
        data = blob[start:start + header[8]]
        if header[4] == ZIP_DEFLATED:
            data = zlib.decompress(data, -15)
        if len(data) != header[9] or zlib.crc32(data) != header[7]:
            raise ValueError("A downloaded ZIP member failed its CRC check.")
        write_file(directory / name, data)


def mexico_pilot(root):
    downloads = root / "downloads"
    downloads.mkdir(parents=True, exist_ok=True)
    for name, filename, digest in (
        ("Metadata.csv", "mammo-mx-metadata.csv", "aad9a12b988a684df831ec1338ed616f"),
        ("B0.zip", "mammo-mx-b0.zip", "ab939d1fd5151d5962f933d61046a9ab"),
    ):
        target = downloads / filename
        if not target.exists():
            pending = target.with_name(target.name + ".part")
            with urlopen(f"{MEXICO_RECORD}/{name}?download=1", timeout=180) as response, pending.open("wb") as output:
                shutil.copyfileobj(response, output)
            pending.replace(target)
        with target.open("rb") as source:
            checksum = md5(usedforsecurity=False)
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                checksum.update(chunk)
        if checksum.hexdigest() != digest:
            raise ValueError(f"{name} does not match the source's published checksum.")
    extract_archive(downloads / "mammo-mx-b0.zip", root, "mexico")


def extract_archive(archive_path, root, source):
    matcher = CYPRUS_MEMBER if source == "cyprus" else MX_MEMBER
    with ZipFile(archive_path) as archive:
        for name in archive.namelist():
            entry = matcher.fullmatch(name)
            if entry:
                directory = root / source / "raw"
                if source == "cyprus":
                    destination = directory.joinpath(*entry.groups())
                else:
                    destination = directory / ("B" + entry[1]) / entry[2]
                write_file(destination, archive.read(name))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data/mammography"))
    parser.add_argument("--source", choices=("cyprus", "mexico"), required=True)
    parser.add_argument("--archive", type=Path, help="Import a local ZIP from the published source.")
    parser.add_argument("--workers", type=int, choices=range(1, 11), default=6)
    args = parser.parse_args()
    if args.archive:
        extract_archive(args.archive, args.data, args.source)
    elif args.source == "mexico":
        mexico_pilot(args.data)
    else:
        start = CYPRUS_SIZE - 131072
        cases = cases_from_directory(fetch_range(start, CYPRUS_SIZE - 1), start)
        if len(cases) != 3 * len(PILOT_CASES):
            raise ValueError("The official archive index does not match the expected pilot cases.")
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            list(pool.map(lambda item: fetch_case(args.data / "cyprus" / "raw", *item), cases.items()))
    print(f"Prepared {args.source} data at {args.data}")


if __name__ == "__main__":
    main()
