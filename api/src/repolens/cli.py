"""The `repolens` command: ingest a source, or search the active index, from a terminal.

It prints the same JSON the API returns, so its output can be compared with the API's or piped to `jq`. Log
lines go to standard error, never into that output.
"""

import argparse
import asyncio
import sys
from collections.abc import Sequence

import psycopg

from repolens.config import Settings
from repolens.embeddings import Embedder, EmbeddingFailed, ModelMissing, load_embedder
from repolens.ingest import pipeline
from repolens.ingest.secrets import GitleaksScanner
from repolens.retrieval.search import EmbedderMismatch, NoIndex, SearchRequest, SearchResults, search


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="repolens", description="Index one repository, and search it.")
    commands = parser.add_subparsers(dest="command", required=True)
    ingest = commands.add_parser("ingest", help="index a GitHub URL or a folder under the sources root")
    ingest.add_argument("source")
    find = commands.add_parser("search", help="search the active index")
    find.add_argument("q", help="the query")
    find.add_argument("--mode", choices=["hybrid", "dense", "fts"], default="hybrid")
    find.add_argument("--k", type=int, default=10, help="how many results, 1 to 50")
    args = parser.parse_args(argv)

    settings = Settings()
    try:
        embedder = load_embedder(settings.embedder, api_key=settings.voyage_api_key)
        if args.command == "ingest":
            report = pipeline.ingest(
                settings, args.source, embedder=embedder, scanner=GitleaksScanner(settings.gitleaks_bin)
            )
            print(report.model_dump_json(indent=2))
            return 0 if report.last_attempt is None else 1
        results = asyncio.run(_search(settings, embedder, SearchRequest(q=args.q, mode=args.mode, k=args.k)))
    # SourceError, UnknownModel and ValidationError are ValueErrors: a source, model or query refused.
    except (
        ValueError,
        ModelMissing,
        EmbeddingFailed,
        pipeline.IngestBusy,
        NoIndex,
        EmbedderMismatch,
    ) as error:
        print(f"repolens: {error}", file=sys.stderr)
        return 2
    except psycopg.Error as error:
        print(f"repolens: the database is unavailable ({type(error).__name__})", file=sys.stderr)
        return 2
    print(results.model_dump_json(indent=2))
    return 0


async def _search(settings: Settings, embedder: Embedder, request: SearchRequest) -> SearchResults:
    async with await psycopg.AsyncConnection.connect(settings.database_url) as conn:
        return await search(conn, embedder, request)
