"""Deterministic source records for fictional hospitals."""

HOSPITALS = [
    ("Harbor Point Medical Center", "Region 1", "Acute care", 0.88, -0.25),
    ("Maple Crossing Hospital", "Region 1", "Acute care", 1.12, 0.35),
    ("Cedar Reach Medical Center", "Region 1", "Acute care", None, None),
    ("Granite Brook Hospital", "Region 1", "Critical access", None, None),
    ("Pine Landing Medical Center", "Region 4", "Acute care", 0.94, -0.12),
    ("Riverbend Commons Hospital", "Region 4", "Acute care", 1.04, 0.42),
    ("Oak Valley Hospital", "Region 4", "Critical access", None, None),
]

REGIONS = tuple(f"Region {number}" for number in range(1, 11))

# Keep the original cases alongside twelve additional hospitals per region.
for region_number, region in enumerate(REGIONS, 1):
    for hospital_number in range(1, 13):
        name = f"Synthetic R{region_number:02d} Hospital {hospital_number:02d}"
        if hospital_number % 4 == 0:
            HOSPITALS.append((name, region, "Critical access", None, None))
            continue
        readmission = round(0.80 + ((region_number * 7 + hospital_number * 3) % 43) / 100, 2)
        hac = round((((region_number * 13 + hospital_number * 11) % 121) - 60) / 100, 2)
        HOSPITALS.append((name, region, "Acute care",
                          None if hospital_number == 5 else readmission,
                          None if hospital_number == 9 else hac))
