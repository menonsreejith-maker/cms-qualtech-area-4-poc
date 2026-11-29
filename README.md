# CMS QualTech Area 4 POC

This repository runs the National Quality Hospital Dashboard workflow locally
using Python 3, CSV, SQLite, and browser JavaScript. The sources represent
fictional hospitals and two simulated CMS programs. There are no third-party
runtime dependencies.

## Run end to end

From this repository directory:

```sh
python3 pipeline.py run
python3 app.py
```

Open [Hospital Quality Explorer](http://127.0.0.1:8765/). If the previous
demo is still using that port, run `python3 app.py --port 8766` and open
[port 8766](http://127.0.0.1:8766/).

Run `python3 pipeline.py generate` and `python3 pipeline.py ingest`
separately to inspect the handoff between stages. The app bootstraps the
first snapshot if needed. Subsequent ingests replace the snapshot atomically.

| Stage | Inputs and outputs |
| --- | --- |
| Generate | `fixtures.py` produces `data/raw/hospitals.csv`, `hrrp.csv`, `hac.csv`, and `manifest.json`. |
| Validate | Ingest verifies column schemas, row counts, SHA-256 hashes, facility keys, and score/footnote consistency. |
| Curate | SQLite joins program data to the hospital dimension, preserves missing scores as null, and retains program release metadata. |
| Serve | `app.py` exposes a read-only comparison endpoint. The dashboard filters by measure, region, and type. |

The generated `data/` directory is ignored by Git. To change the synthetic
inputs, edit `fixtures.py` and rerun the pipeline. To exercise a different
source producer, supply the same CSV schemas and manifest in `data/raw/`
and run the ingest stage.

## Demo walkthrough

1. With Region 1, Acute care, and heart failure selected, confirm that two of
   three hospitals report a score and the benchmark is **1.000**.
2. Confirm that Cedar Reach Medical Center shows **Suppressed** with a reason.
3. Change the region or measure. Select **Critical access** to see a cohort
   with an unavailable benchmark.
4. Select **Show cited answer**, then expand the SQL. The answer uses the
   serving query and shows its parameters, source file, release, and checksum.

The pipeline reconciles against the synthetic manifest. The comparison uses a
fixed query and a templated answer. Live CMS reconciliation and AWS deployments
are outside this repository's scope.
