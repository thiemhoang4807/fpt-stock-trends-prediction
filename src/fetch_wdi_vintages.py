
"""Collect conservative availability snapshots of Vietnam's annual WDI archives.

A monthly vintage is considered available at the start of the next month.
For each series, retain the most recent fully elapsed reference year that the
vintage contains. Annual releases and revisions are taken from source 57.
"""
from __future__ import annotations

import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import hashlib
import io
from itertools import batched, groupby
import math
import json
from pathlib import Path
from urllib.request import urlopen


ARCHIVE = "https://api.worldbank.org/v2/sources/57"
VINTAGES_URL = f"{ARCHIVE}/version?format=json&per_page=1000"
INDICATORS = ("FP.CPI.TOTL.ZG", "NY.GDP.MKTP.CD")
FILENAME = "wdi_annual_vintages.csv"
MANIFEST_NAME = "wdi_annual_vintages_lineage.json"
MIN_VINTAGE = "201204"
CUTOFF = date(2025, 9, 30)


def request_json(url: str) -> tuple[dict, str]:
    with urlopen(url, timeout=40) as response:
        body = response.read()
    payload = json.loads(body)
    if not isinstance(payload, dict) or payload.get("pages") != 1:
        raise ValueError(f"Expected complete, single-page archive response: {url}")
    return payload, hashlib.sha256(body).hexdigest()


def available_from(vintage: str) -> date:
    year = int(vintage[:4])
    month = int(vintage[4:])
    return date(year + (month == 12), month % 12 + 1, 1)


def list_vintages() -> tuple[list[str], str]:
    payload, digest = request_json(VINTAGES_URL)
    source, = payload["source"]
    if source["id"] != "57":
        raise ValueError("The version list is not the WDI archive")
    concept, = source["concept"]
    if concept["id"] != "version":
        raise ValueError("The version list is missing vintage identifiers")
    vintages = sorted(
        row["id"] for row in concept["variable"]
        if row["id"] >= MIN_VINTAGE and available_from(row["id"]) <= CUTOFF
    )
    if not vintages or len(set(vintages)) != len(vintages):
        raise ValueError("The archive vintage list is empty or contains duplicates")
    return vintages, digest


def release_batch(year: int, vintages: tuple[str, ...]) -> tuple[dict, dict]:
    years = ";".join(f"yr{period}" for period in range(year - 4, year))
    url = (
        f"{ARCHIVE}/country/VNM/series/{';'.join(INDICATORS)}"
        f"/time/{years}/version/{';'.join(vintages)}/data?format=json&per_page=500"
    )
    payload, digest = request_json(url)
    source = payload["source"]
    if source["id"] != "57":
        raise ValueError(f"Unexpected WDI data source: {url}")
    observations = {}
    for row in source["data"]:
        coordinates = {part["concept"]: part["id"] for part in row["variable"]}
        vintage, indicator, period = (
            coordinates["Version"], coordinates["Series"], int(coordinates["Time"][2:])
        )
        if (
            coordinates["Country"] != "VNM"
            or vintage not in vintages
            or indicator not in INDICATORS
            or not year - 4 <= period < year
        ):
            raise ValueError(f"Unexpected observation in archive response: {coordinates}")
        key = (vintage, indicator, period)
        if key in observations:
            raise ValueError(f"Duplicate observation in archive response: {key}")
        observations[key] = row["value"]
    expected = len(vintages) * len(INDICATORS) * 4
    if len(observations) != expected:
        raise ValueError(f"Missing coordinates in archive response: {url}")
    return observations, {"url": url, "response_sha256": digest, "observations": expected}


def collect(output_dir: Path) -> None:
    vintages, list_hash = list_vintages()
    rows = []
    queries = []
    batches = [
        (int(vintage_year), release_ids)
        for vintage_year, releases in groupby(vintages, lambda value: value[:4])
        for release_ids in batched(releases, 10)
    ]
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda batch: release_batch(*batch), batches))
    for (_, release_ids), (observations, source) in zip(batches, results, strict=True):
        queries.append(source)
        for vintage in release_ids:
            pair = []
            for indicator in INDICATORS:
                candidates = [
                    (year, value)
                    for (release, code, year), value in observations.items()
                    if release == vintage and code == indicator and value is not None
                ]
                if not candidates:
                    raise ValueError(f"No elapsed annual observation in {vintage} {indicator}")
                year, value = max(candidates)
                if not math.isfinite(value) or (indicator == INDICATORS[1] and value <= 0):
                    raise ValueError(f"Invalid archived value in {vintage} {indicator}")
                pair.extend((year, value))
            rows.append((vintage, available_from(vintage).isoformat(), *pair))

    year_regressions = [
        {"vintage": current[0], "previous_cpi_year": previous[2], "cpi_year": current[2],
         "previous_gdp_year": previous[4], "gdp_year": current[4]}
        for previous, current in zip(rows, rows[1:])
        if current[2] < previous[2] or current[4] < previous[4]
    ]

    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(("vintage", "available_date", "cpi_year", "cpi_annual_inflation_pct", "gdp_year", "gdp_usd"))
    writer.writerows(rows)
    content = stream.getvalue().encode("utf-8")
    manifest = {
        "provider": "World Bank",
        "source_id": 57,
        "country": "VNM",
        "indicator_codes": dict(zip(("cpi_annual_inflation_pct", "gdp_usd"), INDICATORS)),
        "archive_documentation": "https://datatopics.worldbank.org/world-development-indicators/wdi-archives.html",
        "availability_rule": "Each archived monthly vintage is usable on the first calendar day of the following month. Exact intramonth release timestamps were not assumed.",
        "reference_year_rule": "Latest non-null elapsed calendar year in each series, independently. Query the previous four years. Do not use the vintage calendar year.",
        "study_cutoff": CUTOFF.isoformat(),
        "archive_listing": {"url": VINTAGES_URL, "response_sha256": list_hash},
        "archive_queries": queries,
        "archived_reference_year_regressions": year_regressions,
        "output": {
            "filename": FILENAME,
            "sha256_utf8_lf": hashlib.sha256(content).hexdigest(),
            "rows": len(rows),
            "first_vintage": rows[0][0],
            "last_vintage": rows[-1][0],
        },
        "archive_revision_scope": "Monthly public archive observations are frozen in the committed CSV. The response digests cover the online JSON, which includes a service-level metadata timestamp.",
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / FILENAME).write_bytes(content)
    (output_dir / MANIFEST_NAME).write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"WDI archive: {len(rows)} vintages, {rows[0][0]} through {rows[-1][0]}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, type=Path, help="Directory for the generated CSV and lineage manifest.")
    collect(parser.parse_args().output_dir)
