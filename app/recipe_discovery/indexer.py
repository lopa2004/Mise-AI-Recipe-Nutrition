"""Build and inspect Mise's local SQLite recipe search index.

Run from the project root:
    python -m app.recipe_discovery.indexer --rebuild
    python -m app.recipe_discovery.indexer --status

The source CSV is downloaded/reused through Hugging Face Hub's cache. The
separate SQLite index stores the original six source fields plus deterministic
quality metadata. It does not alter the source CSV or the main Mise database.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import sqlite3
import sys
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from .ingestion import DEFAULT_FILENAME, DEFAULT_REPO_ID, download_source_csv
from .quality import assess_recipe_quality

PROJECT_ROOT = Path(__file__).resolve().parents[2]
REQUIRED_COLUMNS = ("title", "cuisine", "diet", "ingredients_text", "instructions_text", "source")
DEFAULT_INDEX_PATH = PROJECT_ROOT / "data" / "recipes" / "recipe_index.sqlite3"
INDEX_SCHEMA_VERSION = "1"


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _normalise_row(row: dict[str, Any]) -> dict[str, str]:
    return {key: ("" if row.get(key) is None else str(row.get(key)).strip()) for key in REQUIRED_COLUMNS}


def _stable_recipe_id(record: dict[str, str], duplicate_number: int) -> str:
    canonical = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    fingerprint = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:24]
    # The occurrence suffix preserves separate rows even if exact duplicate
    # records are introduced in a future dataset revision.
    return f"hfsc_{fingerprint}_{duplicate_number:03d}"


def _connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def _create_schema(conn: sqlite3.Connection) -> bool:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS recipes (
            recipe_id TEXT PRIMARY KEY,
            row_number INTEGER NOT NULL,
            title TEXT NOT NULL,
            cuisine TEXT NOT NULL,
            diet TEXT NOT NULL,
            ingredients_text TEXT NOT NULL,
            instructions_text TEXT NOT NULL,
            source TEXT NOT NULL,
            original_json TEXT NOT NULL,
            quality_json TEXT NOT NULL,
            is_content_complete INTEGER NOT NULL,
            indexed_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_recipes_title ON recipes(title COLLATE NOCASE);
        CREATE INDEX IF NOT EXISTS idx_recipes_cuisine ON recipes(cuisine COLLATE NOCASE);
        CREATE INDEX IF NOT EXISTS idx_recipes_diet ON recipes(diet COLLATE NOCASE);
        CREATE INDEX IF NOT EXISTS idx_recipes_source ON recipes(source COLLATE NOCASE);
        CREATE TABLE IF NOT EXISTS index_metadata (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
        """
    )
    try:
        conn.execute(
            """CREATE VIRTUAL TABLE IF NOT EXISTS recipes_fts USING fts5(
                recipe_id UNINDEXED, title, cuisine, diet, ingredients_text,
                instructions_text, source, tokenize='unicode61'
            )"""
        )
        return True
    except sqlite3.OperationalError:
        # SQLite builds without FTS5 can still use the normal indexed table
        # and LIKE-based search in the next phase.
        return False


def build_index(
    csv_path: str | Path,
    index_path: str | Path | None = None,
    repo_id: str = DEFAULT_REPO_ID,
    source_filename: str = DEFAULT_FILENAME,
    revision: str = "main",
) -> dict[str, Any]:
    source_path = Path(csv_path).expanduser().resolve()
    if not source_path.is_file():
        raise FileNotFoundError(f"Source CSV not found: {source_path}")

    target = Path(index_path or os.getenv("MISE_RECIPE_INDEX_PATH") or DEFAULT_INDEX_PATH).expanduser().resolve()
    target.parent.mkdir(parents=True, exist_ok=True)

    # Build into a temporary DB and atomically replace the previous index only
    # after the complete CSV has been parsed and validated.
    fd, temp_name = tempfile.mkstemp(prefix="mise_recipe_index_", suffix=".sqlite3", dir=str(target.parent))
    os.close(fd)
    temp_path = Path(temp_name)
    indexed_at = datetime.now(timezone.utc).isoformat()
    counts: Counter[str] = Counter()
    duplicate_counts: Counter[str] = Counter()
    cuisine_counts: Counter[str] = Counter()
    diet_counts: Counter[str] = Counter()
    source_counts: Counter[str] = Counter()
    title_counts: Counter[str] = Counter()
    total = 0
    fts_enabled = False

    try:
        conn = _connect(temp_path)
        fts_enabled = _create_schema(conn)
        with source_path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            actual_columns = tuple(reader.fieldnames or ())
            missing = [column for column in REQUIRED_COLUMNS if column not in actual_columns]
            if missing:
                raise ValueError(
                    "Processed CSV is missing required columns: " + ", ".join(missing)
                    + ". Found: " + ", ".join(actual_columns)
                )

            insert_sql = """INSERT INTO recipes (
                recipe_id,row_number,title,cuisine,diet,ingredients_text,
                instructions_text,source,original_json,quality_json,
                is_content_complete,indexed_at
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)"""
            fts_sql = """INSERT INTO recipes_fts (
                recipe_id,title,cuisine,diet,ingredients_text,instructions_text,source
            ) VALUES (?,?,?,?,?,?,?)"""

            with conn:
                for row_number, raw_row in enumerate(reader, start=1):
                    record = _normalise_row(raw_row)
                    canonical = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
                    fingerprint = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
                    duplicate_counts[fingerprint] += 1
                    recipe_id = _stable_recipe_id(record, duplicate_counts[fingerprint])
                    quality = assess_recipe_quality(record)
                    total += 1
                    counts.update(quality["flags"])
                    cuisine_counts[record["cuisine"] or "Unknown"] += 1
                    diet_counts[record["diet"] or "Unknown"] += 1
                    source_counts[record["source"] or "Unknown"] += 1
                    title_counts[record["title"].casefold()] += 1

                    conn.execute(insert_sql, (
                        recipe_id, row_number, record["title"], record["cuisine"],
                        record["diet"], record["ingredients_text"],
                        record["instructions_text"], record["source"],
                        json.dumps(record, ensure_ascii=False),
                        json.dumps(quality, ensure_ascii=False),
                        1 if quality["is_content_complete"] else 0,
                        indexed_at,
                    ))
                    if fts_enabled:
                        conn.execute(fts_sql, (
                            recipe_id, record["title"], record["cuisine"], record["diet"],
                            record["ingredients_text"], record["instructions_text"], record["source"],
                        ))

        source_hash = _sha256_file(source_path)
        metadata = {
            "schema_version": INDEX_SCHEMA_VERSION,
            "source_repo_id": repo_id,
            "source_filename": source_filename,
            "source_revision": revision,
            "source_csv_sha256": source_hash,
            "source_csv_size_bytes": str(source_path.stat().st_size),
            "source_csv_path_at_build": str(source_path),
            "recipe_count": str(total),
            "indexed_at": indexed_at,
            "fts5_enabled": "true" if fts_enabled else "false",
            "quality_flag_counts": json.dumps(dict(counts), ensure_ascii=False),
            "cuisine_counts": json.dumps(dict(cuisine_counts), ensure_ascii=False),
            "diet_counts": json.dumps(dict(diet_counts), ensure_ascii=False),
            "source_counts": json.dumps(dict(source_counts), ensure_ascii=False),
            "unique_title_count": str(len(title_counts)),
            "duplicate_title_rows": str(sum(count - 1 for count in title_counts.values() if count > 1)),
        }
        with conn:
            conn.executemany(
                "INSERT INTO index_metadata(key,value) VALUES(?,?)",
                list(metadata.items()),
            )
        conn.close()

        # Remove SQLite sidecars before replacing the previous completed DB.
        for suffix in ("-wal", "-shm"):
            sidecar = Path(str(temp_path) + suffix)
            if sidecar.exists():
                sidecar.unlink()
        os.replace(temp_path, target)

        return {
            "status": "built",
            "index_path": str(target),
            "recipe_count": total,
            "fts5_enabled": fts_enabled,
            "source_csv_sha256": source_hash,
            "source_csv_size_bytes": source_path.stat().st_size,
            "quality_flag_counts": dict(counts),
            "cuisine_counts": dict(cuisine_counts),
            "diet_counts": dict(diet_counts),
            "source_counts": dict(source_counts),
            "unique_title_count": len(title_counts),
            "duplicate_title_rows": sum(count - 1 for count in title_counts.values() if count > 1),
            "indexed_at": indexed_at,
        }
    except Exception:
        try:
            if 'conn' in locals():
                conn.close()
        except Exception:
            pass
        for candidate in (temp_path, Path(str(temp_path) + "-wal"), Path(str(temp_path) + "-shm")):
            try:
                candidate.unlink(missing_ok=True)
            except OSError:
                pass
        raise


def get_index_status(index_path: str | Path | None = None) -> dict[str, Any]:
    target = Path(index_path or os.getenv("MISE_RECIPE_INDEX_PATH") or DEFAULT_INDEX_PATH).expanduser().resolve()
    if not target.is_file():
        return {"status": "not_built", "index_path": str(target)}
    conn = sqlite3.connect(str(target))
    conn.row_factory = sqlite3.Row
    try:
        metadata = {row["key"]: row["value"] for row in conn.execute("SELECT key,value FROM index_metadata")}
        count = conn.execute("SELECT COUNT(*) FROM recipes").fetchone()[0]
        return {
            "status": "ready",
            "index_path": str(target),
            "recipe_count": count,
            "fts5_enabled": metadata.get("fts5_enabled") == "true",
            "source_repo_id": metadata.get("source_repo_id"),
            "source_filename": metadata.get("source_filename"),
            "source_revision": metadata.get("source_revision"),
            "source_csv_sha256": metadata.get("source_csv_sha256"),
            "indexed_at": metadata.get("indexed_at"),
            "quality_flag_counts": json.loads(metadata.get("quality_flag_counts", "{}")),
            "cuisine_counts": json.loads(metadata.get("cuisine_counts", "{}")),
            "diet_counts": json.loads(metadata.get("diet_counts", "{}")),
            "source_counts": json.loads(metadata.get("source_counts", "{}")),
            "unique_title_count": int(metadata.get("unique_title_count", "0")),
            "duplicate_title_rows": int(metadata.get("duplicate_title_rows", "0")),
        }
    finally:
        conn.close()


def main() -> int:
    load_dotenv(PROJECT_ROOT / ".env")
    parser = argparse.ArgumentParser(description="Build or inspect the Mise Hugging Face recipe index.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--rebuild", action="store_true", help="Download/reuse the Hugging Face cache and rebuild the local index.")
    group.add_argument("--status", action="store_true", help="Show the current local recipe index status.")
    parser.add_argument("--csv", help="Optional local CSV path (useful for offline tests).")
    parser.add_argument("--index", help="Optional index output path.")
    parser.add_argument("--revision", default=None, help="Hugging Face dataset revision (default: main).")
    args = parser.parse_args()

    index_path = args.index or os.getenv("MISE_RECIPE_INDEX_PATH") or str(DEFAULT_INDEX_PATH)
    if args.status:
        print(json.dumps(get_index_status(index_path), indent=2, ensure_ascii=False))
        return 0

    repo_id = os.getenv("HF_DATASET_REPO_ID", DEFAULT_REPO_ID)
    filename = os.getenv("HF_DATASET_FILENAME", DEFAULT_FILENAME)
    revision = args.revision or os.getenv("HF_DATASET_REVISION", "main")
    source_path = Path(args.csv).expanduser().resolve() if args.csv else download_source_csv(
        repo_id=repo_id, filename=filename, revision=revision
    )
    result = build_index(source_path, index_path, repo_id, filename, revision)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
