#!/usr/bin/env python3
"""UTM Link Builder — build clean campaign tracking URLs from the command line.

Build a single UTM-tagged URL for Google Analytics / GA4 campaign tracking,
or generate UTM URLs in bulk from a CSV file. Standard library only.

Examples:
    python3 utm_link_builder.py --url https://example.com/pricing \\
        --source google --medium cpc --campaign "Spring Sale 2026"

    python3 utm_link_builder.py --batch examples/sample.csv --output output.csv
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

REQUIRED_PARAMS = ("source", "medium", "campaign")
OPTIONAL_PARAMS = ("term", "content")
ALL_PARAMS = REQUIRED_PARAMS + OPTIONAL_PARAMS
BATCH_COLUMNS = ("url",) + ALL_PARAMS


def slugify(value: str) -> str:
    """Return a lowercase, URL-safe slug for a UTM parameter value.

    "Spring Sale 2026!" -> "spring-sale-2026"
    "Google Ads"        -> "google-ads"
    "email_newsletter"  -> "email-newsletter"
    """
    slug = re.sub(r"[^a-z0-9]+", "-", value.strip().lower())
    return slug.strip("-")


def validate_url(url: str) -> str:
    """Validate that *url* is an absolute http(s) URL. Return it stripped.

    Raises:
        ValueError: if the URL is empty, missing a scheme/host, or is not
            http/https.
    """
    cleaned = (url or "").strip()
    if not cleaned:
        raise ValueError("URL is required and must not be empty.")
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https"):
        raise ValueError(
            f"Invalid URL {url!r}: scheme must be http or https "
            f"(got {parsed.scheme!r}). Include the full URL, "
            "for example https://example.com/page"
        )
    if not parsed.netloc:
        raise ValueError(
            f"Invalid URL {url!r}: missing host. "
            "Include the full URL, for example https://example.com/page"
        )
    return cleaned


def build_utm_url(
    url: str,
    source: str,
    medium: str,
    campaign: str,
    term: str | None = None,
    content: str | None = None,
) -> str:
    """Build a UTM tracking URL.

    Required UTM parameters (source, medium, campaign) must be non-empty
    after slugifying. Optional parameters (term, content) are only added
    when provided. All values are lowercased and slugified so campaign
    reporting stays consistent (no "Google" vs "google" splits in GA4).

    Existing query parameters on the URL are preserved; any pre-existing
    utm_* parameters are replaced by the new values. The fragment (#...)
    is preserved.
    """
    cleaned_url = validate_url(url)

    raw_values = {
        "source": source,
        "medium": medium,
        "campaign": campaign,
        "term": term,
        "content": content,
    }

    utm_params: dict[str, str] = {}
    for name in ALL_PARAMS:
        raw = raw_values[name]
        if raw is None or not str(raw).strip():
            if name in REQUIRED_PARAMS:
                raise ValueError(
                    f"Missing required UTM parameter: utm_{name} "
                    f"(--{name}) must not be empty."
                )
            continue
        slug = slugify(str(raw))
        if not slug:
            if name in REQUIRED_PARAMS:
                raise ValueError(
                    f"Missing required UTM parameter: utm_{name} "
                    f"(--{name}) value {raw!r} contains no usable characters."
                )
            continue
        if slug != str(raw).strip():
            print(
                f"Warning: utm_{name} value {raw!r} normalized to {slug!r}.",
                file=sys.stderr,
            )
        utm_params[f"utm_{name}"] = slug

    parsed = urlparse(cleaned_url)
    # Preserve existing query params, dropping old utm_* so they are replaced.
    existing = [
        (key, value)
        for key, value in parse_qsl(parsed.query, keep_blank_values=True)
        if not key.lower().startswith("utm_")
    ]
    query = urlencode(existing + list(utm_params.items()))
    return urlunparse(parsed._replace(query=query))


def process_batch(input_path: str | Path, output_path: str | Path) -> int:
    """Build UTM URLs for every row of a CSV file. Return the row count.

    Input CSV columns: url,source,medium,campaign,term,content
    (term and content may be left blank). The output CSV keeps the input
    columns and adds a final utm_url column.

    Raises:
        ValueError: if required columns are missing, or a row has an
            invalid URL / missing required parameter (message names the
            CSV line number).
        OSError: if the input cannot be read or the output cannot be written.
    """
    input_path = Path(input_path)
    output_path = Path(output_path)

    with input_path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise ValueError(f"Batch CSV {input_path} is empty: no header row.")
        headers = [name.strip().lower() for name in reader.fieldnames]
        missing = [c for c in ("url",) + REQUIRED_PARAMS if c not in headers]
        if missing:
            raise ValueError(
                "Batch CSV is missing required column(s): "
                + ", ".join(missing)
                + ". Expected columns: "
                + ",".join(BATCH_COLUMNS)
            )
        rows = list(reader)

    output_rows: list[dict[str, str]] = []
    # DictReader keys keep original header casing/spacing; normalize lookup.
    for index, row in enumerate(rows):
        line_number = index + 2  # header is line 1
        normalized = {
            (key or "").strip().lower(): (value or "").strip()
            for key, value in row.items()
        }
        if not any(normalized.values()):
            continue  # skip fully blank lines
        try:
            utm_url = build_utm_url(
                url=normalized.get("url", ""),
                source=normalized.get("source", ""),
                medium=normalized.get("medium", ""),
                campaign=normalized.get("campaign", ""),
                term=normalized.get("term") or None,
                content=normalized.get("content") or None,
            )
        except ValueError as exc:
            raise ValueError(f"Line {line_number}: {exc}") from exc
        output_row = {column: normalized.get(column, "") for column in BATCH_COLUMNS}
        output_row["utm_url"] = utm_url
        output_rows.append(output_row)

    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=[*BATCH_COLUMNS, "utm_url"])
        writer.writeheader()
        writer.writerows(output_rows)

    return len(output_rows)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="utm_link_builder.py",
        description=(
            "UTM Link Builder: build clean, consistent UTM campaign tracking "
            "URLs for Google Analytics (GA4). Single URL mode or batch mode "
            "from CSV. Values are lowercased and slugified automatically."
        ),
        epilog=(
            "Examples:\n"
            "  python3 utm_link_builder.py --url https://example.com/pricing "
            "--source google --medium cpc --campaign \"Spring Sale 2026\"\n"
            "  python3 utm_link_builder.py --url https://example.com/blog/post "
            "--source newsletter --medium email --campaign weekly-digest "
            "--content header-cta\n"
            "  python3 utm_link_builder.py --batch examples/sample.csv "
            "--output output.csv\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--url",
        help="Destination URL, e.g. https://example.com/pricing (single mode)",
    )
    parser.add_argument(
        "--source",
        help="utm_source: where traffic comes from, e.g. google, newsletter",
    )
    parser.add_argument(
        "--medium",
        help="utm_medium: marketing medium, e.g. cpc, email, social",
    )
    parser.add_argument(
        "--campaign",
        help="utm_campaign: campaign name, e.g. spring-sale-2026",
    )
    parser.add_argument(
        "--term",
        help="Optional utm_term: paid search keyword",
    )
    parser.add_argument(
        "--content",
        help="Optional utm_content: differentiates similar links/ads, e.g. header-cta",
    )
    parser.add_argument(
        "--batch",
        "--input",
        dest="batch",
        metavar="INPUT_CSV",
        help=(
            "Batch mode: read a CSV with columns "
            "url,source,medium,campaign,term,content"
        ),
    )
    parser.add_argument(
        "--output",
        metavar="OUTPUT_CSV",
        help="Batch mode: output CSV path (adds a utm_url column)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.batch:
        if not args.output:
            parser.error("--output is required with --batch")
        try:
            count = process_batch(args.batch, args.output)
        except (OSError, ValueError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2
        print(f"Wrote {count} UTM URL(s) to {args.output}")
        return 0

    if args.output:
        parser.error("--output is only used with --batch")

    missing = [
        f"--{name}"
        for name in ("url",) + REQUIRED_PARAMS
        if not getattr(args, name) or not str(getattr(args, name)).strip()
    ]
    if missing:
        parser.error(
            "missing required argument(s): "
            + ", ".join(missing)
            + " (or use --batch INPUT_CSV --output OUTPUT_CSV)"
        )

    try:
        utm_url = build_utm_url(
            url=args.url,
            source=args.source,
            medium=args.medium,
            campaign=args.campaign,
            term=args.term,
            content=args.content,
        )
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    print(utm_url)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
