"""Generate, validate, and ingest a synthetic Area 4 release."""
import argparse
import csv
import hashlib
import io
import json
import math
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from fixtures import HOSPITALS

DATA = Path(__file__).resolve().parent / "data"
RAW = DATA / "raw"
DATABASE = DATA / "quality.sqlite3"
RELEASE = "Synthetic demo release 2026-01"
HOSPITAL_COLUMNS = ("facility_id", "name", "region", "hospital_type")
PROGRAM_COLUMNS = {
    "hrrp.csv": ("facility_id", "excess_readmission_ratio", "footnote"),
    "hac.csv": ("facility_id", "total_hac_score", "footnote"),
}
SCHEMAS = {"hospitals.csv": HOSPITAL_COLUMNS, **PROGRAM_COLUMNS}


def checksum(content):
    return hashlib.sha256(content).hexdigest()


def generate(raw=RAW):
    """Write three standalone source extracts and a release manifest."""
    raw.mkdir(parents=True, exist_ok=True)
    sources = {name: [] for name in SCHEMAS}
    for number, (name, region, kind, hrrp, hac) in enumerate(HOSPITALS, 1):
        facility_id = f"SYN{number:03}"
        sources["hospitals.csv"].append((facility_id, name, region, kind))
        for filename, value in (("hrrp.csv", hrrp), ("hac.csv", hac)):
            reason = ""
            if value is None:
                reason = ("Outside the demo program population" if kind == "Critical access"
                          else "Too few eligible cases (simulated)")
            sources[filename].append((facility_id, value, reason))

    manifest = {"release_id": RELEASE, "synthetic": True, "sources": {}}
    with TemporaryDirectory(dir=raw) as work:
        staging = Path(work)
        for filename, rows in sources.items():
            path = staging / filename
            with path.open("w", encoding="utf-8", newline="") as output:
                writer = csv.writer(output)
                writer.writerow(SCHEMAS[filename])
                writer.writerows(rows)
            manifest["sources"][filename] = {"row_count": len(rows), "sha256": checksum(path.read_bytes())}
        (staging / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        for filename in (*SCHEMAS, "manifest.json"):
            os.replace(staging / filename, raw / filename)
    return raw


def read_source(raw, filename, manifest):
    content = (raw / filename).read_bytes()
    metadata = manifest["sources"][filename]
    if checksum(content) != metadata["sha256"]:
        raise ValueError(f"{filename}: checksum mismatch")
    reader = csv.reader(io.StringIO(content.decode("utf-8"), newline=""), strict=True)
    columns = SCHEMAS[filename]
    if tuple(next(reader, [])) != columns:
        raise ValueError(f"{filename}: unexpected columns")
    rows = list(reader)
    if len(rows) != metadata["row_count"] or any(len(row) != len(columns) for row in rows):
        raise ValueError(f"{filename}: row count or width mismatch")
    if any(not row[0] for row in rows) or len({row[0] for row in rows}) != len(rows):
        raise ValueError(f"{filename}: blank or duplicate facility ID")
    return rows


def ingest(raw=RAW, destination=DATABASE):
    """Publish a complete SQLite snapshot only after all source checks pass."""
    manifest = json.loads((raw / "manifest.json").read_text(encoding="utf-8"))
    release = manifest["release_id"]
    if manifest["synthetic"] is not True or not isinstance(release, str) or not release.strip():
        raise ValueError("A synthetic release ID is required")
    hospitals = read_source(raw, "hospitals.csv", manifest)
    for _, name, region, kind in hospitals:
        if not name.strip() or region not in ("Region 1", "Region 4") or kind not in ("Acute care", "Critical access"):
            raise ValueError("Invalid hospital name, region, or type")
    hospital_ids = {row[0] for row in hospitals}
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as work:
        snapshot = Path(work) / "quality.sqlite3"
        with closing(sqlite3.connect(snapshot)) as db, db:
            db.executescript("""
                PRAGMA foreign_keys = ON;
                CREATE TABLE hospital (
                    facility_id TEXT PRIMARY KEY, name TEXT NOT NULL,
                    region TEXT NOT NULL, hospital_type TEXT NOT NULL
                );
                CREATE TABLE source_release (
                    measure TEXT PRIMARY KEY, release_id TEXT NOT NULL,
                    filename TEXT NOT NULL, checksum TEXT NOT NULL, row_count INTEGER NOT NULL
                );
                CREATE TABLE measure_result (
                    facility_id TEXT REFERENCES hospital(facility_id),
                    measure TEXT REFERENCES source_release(measure),
                    value REAL, reason TEXT,
                    PRIMARY KEY (facility_id, measure),
                    CHECK ((value IS NULL) = (reason IS NOT NULL))
                );
                CREATE VIEW results AS
                SELECT name, region, hospital_type, measure, value, reason
                FROM measure_result JOIN hospital USING (facility_id);
            """)
            db.executemany("INSERT INTO hospital VALUES (?, ?, ?, ?)", hospitals)
            for filename in PROGRAM_COLUMNS:
                measure = Path(filename).stem
                rows = read_source(raw, filename, manifest)
                if {row[0] for row in rows} != hospital_ids:
                    raise ValueError(f"{filename}: facility IDs do not match hospital source")
                metadata = manifest["sources"][filename]
                db.execute("INSERT INTO source_release VALUES (?, ?, ?, ?, ?)",
                           (measure, release, filename, metadata["sha256"], len(rows)))
                for facility_id, score, note in rows:
                    value = float(score) if score else None
                    reason = note.strip() or None
                    if (value is None) != (reason is not None) or (value is not None and not math.isfinite(value)):
                        raise ValueError(f"{filename}: invalid score or footnote for {facility_id}")
                    db.execute("INSERT INTO measure_result VALUES (?, ?, ?, ?)",
                               (facility_id, measure, value, reason))
        os.replace(snapshot, destination)
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("generate", "ingest", "run"))
    args = parser.parse_args()
    if args.stage in ("generate", "run"):
        print(f"Generated source files in {generate()}")
    if args.stage in ("ingest", "run"):
        print(f"Published curated database at {ingest()}")
