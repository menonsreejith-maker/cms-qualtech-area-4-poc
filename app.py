"""Local CMS QualTech Area 4 demo. Standard library only."""
import json
import sqlite3
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from pipeline import DATABASE, ingest, generate
MEASURES = {
    "hrrp": ("Heart failure excess readmission ratio", "Hospital Readmissions Reduction Program",
             "https://data.cms.gov/provider-data/dataset/9n3s-kdb3"),
    "hac": ("Total hospital-acquired condition score", "Hospital-Acquired Condition Reduction Program",
            "https://data.cms.gov/provider-data/dataset/yq43-i98g"),
}
QUERY = """SELECT COUNT(*) AS hospitals, COUNT(value) AS reported,
       AVG(value) AS benchmark
FROM results
WHERE measure = :measure
  AND (:region = '' OR region = :region)
  AND (:hospital_type = '' OR hospital_type = :hospital_type)"""
DETAILS = """
SELECT name, region, hospital_type, value, reason
FROM results
WHERE measure = :measure
  AND (:region = '' OR region = :region)
  AND (:hospital_type = '' OR hospital_type = :hospital_type)
ORDER BY value IS NULL, value, name
"""
def comparison(measure, region, hospital_type):
    params = dict(measure=measure, region=region, hospital_type=hospital_type)
    with closing(sqlite3.connect(DATABASE.as_uri() + "?mode=ro", uri=True)) as database:
        database.row_factory = sqlite3.Row
        database.execute("BEGIN")
        release = database.execute(
            "SELECT release_id, filename, checksum FROM source_release WHERE measure = ?", (measure,)
        ).fetchone()
        summary = dict(database.execute(QUERY, params).fetchone())
        results = [dict(row) for row in database.execute(DETAILS, params)]
    label, program, source = MEASURES[measure]
    return dict(summary, results=results, label=label, program=program, reference=source,
                sql=QUERY, parameters=params, release=release["release_id"], checksum=release["checksum"],
                source_file=release["filename"])


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == "/":
            return self.respond("text/html", Path(__file__).with_name("index.html").read_bytes())
        if url.path != "/compare":
            return self.send_error(404)
        values = parse_qs(url.query)
        measure = values.get("measure", ["hrrp"])[0]
        region = values.get("region", [""])[0]
        hospital_type = values.get("type", [""])[0]
        if measure not in MEASURES or region not in ("", "Region 1", "Region 4") or hospital_type not in (
            "", "Acute care", "Critical access"
        ):
            return self.send_error(400, "Unsupported comparison filter")
        payload = comparison(measure, region, hospital_type)
        self.respond("application/json", json.dumps(payload).encode())

    def respond(self, content_type, body):
        self.send_response(200)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if not DATABASE.exists():
        ingest(generate())
    print(f"CMS QualTech POC at http://127.0.0.1:{args.port}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()
