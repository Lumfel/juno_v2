#!/usr/bin/env python3
"""Stream large offline dictionary packs into Juno v2's SQLite FTS5 database (`data/dictionary.db`).

Supports 100,000+ entries with low RAM usage via batched SQLite transactions,
deduplication by `(word, lang, part_of_speech)`, live progress reporting,
and a single fast FTS5 index rebuild + ANALYZE + WAL checkpoint at completion.

Supported formats:
- Wiktionary Kaikki JSONL / `.jsonl.gz` / `.ndjson` / `.ndjson.gz`
- Standard JSONL / `.jsonl.gz` (`word`, `lang`, `part_of_speech`, `definitions`, `phonetic`, `synonyms`, `antonyms`, `examples`)
- CSV / `.csv.gz` and TSV / `.tsv.gz` (headered or headerless WordNet TSV)
- Princeton WordNet `data.noun`, `data.verb`, `data.adj`, `data.adv` (plain or `.gz`)

Examples:
    python scripts/import_dictionary_pack.py kaikki.org-dictionary-English.jsonl.gz
    python scripts/import_dictionary_pack.py wordnet/data.noun wordnet/data.verb --batch-size 8000
    python scripts/import_dictionary_pack.py hiligaynon.csv --lang hil
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.core.dictionary import DEFAULT_DICTIONARY_DB_PATH, DICTIONARY_LANGS, OfflineDictionary


def _format_rate(count: int, elapsed_s: float) -> str:
    if elapsed_s <= 0.001:
        return "—"
    return f"{int(count / elapsed_s):,}/s"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Stream large offline dictionary packs (.jsonl/.jsonl.gz, WordNet, .csv/.tsv) into data/dictionary.db."
    )
    parser.add_argument(
        "files",
        nargs="+",
        type=Path,
        help="One or more dictionary pack files (.jsonl, .jsonl.gz, .csv, .tsv, or WordNet data.noun/verb/adj/adv).",
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DICTIONARY_DB_PATH,
        help=f"Target SQLite database path (default: {DEFAULT_DICTIONARY_DB_PATH}).",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=5000,
        help="Rows per SQLite transaction batch (default: 5000).",
    )
    parser.add_argument(
        "--lang",
        choices=list(DICTIONARY_LANGS),
        default=None,
        help="Default language code for rows that omit a language column (en, hil, tl, es).",
    )
    parser.add_argument(
        "--no-fts-rebuild",
        action="store_true",
        help="Keep per-row FTS5 triggers active instead of deferred bulk FTS5 rebuild (slower for 10k+ rows).",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress live batch progress output.",
    )

    args = parser.parse_args(argv)
    dictionary = OfflineDictionary(args.db)

    total_added = 0
    total_updated = 0
    total_skipped = 0
    t_all = time.perf_counter()

    for pack_path in args.files:
        if not pack_path.is_file():
            print(f"[ERROR] File not found: {pack_path}", file=sys.stderr)
            return 2

        if not args.quiet:
            print(f"Importing {pack_path.name} -> {args.db} (batch={args.batch_size:,}) ...")

        def _on_progress(prog: dict[str, Any]) -> None:
            if args.quiet:
                return
            rate = _format_rate(prog["processed"], prog["elapsed_s"])
            sys.stdout.write(
                f"\r  processed={prog['processed']:,} | +{prog['added']:,} added | "
                f"{prog['updated']:,} updated | {prog['skipped']:,} skipped | {rate}   "
            )
            sys.stdout.flush()

        try:
            res = dictionary.import_pack_file(
                pack_path,
                batch_size=args.batch_size,
                default_lang=args.lang,
                rebuild_fts=not args.no_fts_rebuild,
                progress_cb=_on_progress,
            )
        except ValueError as exc:
            if not args.quiet:
                print("", file=sys.stderr)
            print(f"[ERROR] {pack_path.name}: {exc}", file=sys.stderr)
            return 1

        total_added += int(res["added"])
        total_updated += int(res["updated"])
        total_skipped += int(res["skipped"])
        if not args.quiet:
            print(
                f"\n  Done {pack_path.name}: +{res['added']:,} added, {res['updated']:,} updated, "
                f"{res['skipped']:,} skipped in {res['elapsed_ms'] / 1000.0:.2f}s"
            )

    dictionary.checkpoint_and_release()
    stats = dictionary.stats()
    by_lang = stats["by_lang"]
    total_s = time.perf_counter() - t_all

    print(
        f"Import complete in {total_s:.2f}s | +{total_added:,} added, {total_updated:,} updated, "
        f"{total_skipped:,} skipped | DB total: {stats['total_entries']:,} "
        f"(EN: {by_lang.get('en', 0):,}, TL: {by_lang.get('tl', 0):,}, "
        f"HIL: {by_lang.get('hil', 0):,}, ES: {by_lang.get('es', 0):,})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
