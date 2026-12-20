# UTM Link Builder — Python CLI to Build Google Analytics Campaign Tracking URLs (Single & Batch CSV)

A free, open-source **UTM link builder** and **campaign URL builder** for marketers, social media managers, and growth teams. Build clean, consistent **UTM tracking URLs** for **Google Analytics 4 (GA4)** from the command line — one link at a time, or hundreds at once in **batch mode from a CSV file**.

No dependencies, no sign-up, no web form. Just Python's standard library.

## Why use a UTM builder?

Hand-typed UTM parameters break campaign reporting. `Google`, `google`, and `google ads` show up as three different sources in GA4, spaces and capital letters split your campaign data, and one missing `utm_medium` makes a whole campaign untrackable.

This UTM URL generator fixes that automatically:

- Every value is **lowercased and slugified** (`Spring Sale 2026!` → `spring-sale-2026`), so naming stays consistent across every ad, email, and social post.
- **Required parameters are validated** — `utm_source`, `utm_medium`, and `utm_campaign` can never be silently missing or empty.
- **Invalid URLs are rejected** with a clear error instead of producing a broken tracking link.
- **Existing query parameters are preserved** (`?plan=pro` stays), old `utm_*` parameters are replaced, and `#fragment` anchors survive.

## Features

- **Single URL mode** — build one UTM-tagged campaign link with `--url`, `--source`, `--medium`, and `--campaign`.
- **Optional parameters** — add `--term` (`utm_term`, paid search keyword) and `--content` (`utm_content`, to differentiate ads and CTA placements).
- **Batch CSV mode** — read a spreadsheet-style CSV of campaigns and write an output CSV with a ready-to-use `utm_url` column. Perfect for bulk UTM link generation for ad campaigns, email newsletters, and social media calendars.
- **Automatic normalization** — lowercase slugify for every UTM value, with a warning printed whenever a value is changed.
- **Validation with clear errors** — missing required parameters, missing CSV columns, and invalid URLs (no `http://` / `https://` scheme or host) fail loudly; batch errors name the exact CSV line number.
- **Zero dependencies** — standard-library-only Python (`argparse`, `csv`, `urllib`), so it runs anywhere Python does.
- **Tested** — 18 unit tests covering slugifying, query preservation, validation, batch mode, and the CLI.

## Install

Requires Python 3.9 or newer. There is nothing to `pip install`.

```bash
git clone <this-repository-url>
cd utm-link-builder
python3 utm_link_builder.py --help
```

Or simply download `utm_link_builder.py` and run it directly — it is a single self-contained file.

## Usage

### Build a single UTM tracking URL

```bash
python3 utm_link_builder.py --url "https://example.com/pricing?plan=pro" --source "Google Ads" --medium cpc --campaign "Spring Sale 2026" --term "running shoes" --content header-cta
```

Real output (warnings go to stderr, the finished URL to stdout, so the link pipes cleanly into other tools):

```text
Warning: utm_source value 'Google Ads' normalized to 'google-ads'.
Warning: utm_campaign value 'Spring Sale 2026' normalized to 'spring-sale-2026'.
Warning: utm_term value 'running shoes' normalized to 'running-shoes'.
https://example.com/pricing?plan=pro&utm_source=google-ads&utm_medium=cpc&utm_campaign=spring-sale-2026&utm_term=running-shoes&utm_content=header-cta
```

Note that the existing `plan=pro` query parameter is preserved and every UTM value is normalized to a lowercase slug.

A minimal link needs only the three required parameters:

```bash
python3 utm_link_builder.py --url https://example.com/pricing --source google --medium cpc --campaign "Spring Sale 2026"
```

### Batch mode: generate UTM URLs from CSV

Prepare a CSV with the columns `url,source,medium,campaign,term,content` (`term` and `content` may be left blank). A sample is included at [`examples/sample.csv`](examples/sample.csv):

```csv
url,source,medium,campaign,term,content
https://example.com/pricing,google,cpc,Spring Sale 2026,running shoes,header-cta
https://example.com/blog/how-to-grow,newsletter,email,weekly-digest,,top-banner
https://example.com/landing?plan=pro,facebook,social,Product Launch,,video-ad
```

Then run:

```bash
python3 utm_link_builder.py --batch examples/sample.csv --output output.csv
```

Real output:

```text
Wrote 3 UTM URL(s) to output.csv
```

The generated `output.csv` keeps your original columns and adds a `utm_url` column with the finished tracking link for each row:

```csv
url,source,medium,campaign,term,content,utm_url
https://example.com/pricing,google,cpc,Spring Sale 2026,running shoes,header-cta,https://example.com/pricing?utm_source=google&utm_medium=cpc&utm_campaign=spring-sale-2026&utm_term=running-shoes&utm_content=header-cta
https://example.com/blog/how-to-grow,newsletter,email,weekly-digest,,top-banner,https://example.com/blog/how-to-grow?utm_source=newsletter&utm_medium=email&utm_campaign=weekly-digest&utm_content=top-banner
https://example.com/landing?plan=pro,facebook,social,Product Launch,,video-ad,https://example.com/landing?plan=pro&utm_source=facebook&utm_medium=social&utm_campaign=product-launch&utm_content=video-ad
```

### UTM parameter reference

| CLI flag | UTM parameter | Required | What it tracks | Example |
| --- | --- | --- | --- | --- |
| `--url` | — | Yes | Destination page URL | `https://example.com/pricing` |
| `--source` | `utm_source` | Yes | Where traffic comes from | `google`, `newsletter`, `facebook` |
| `--medium` | `utm_medium` | Yes | Marketing medium | `cpc`, `email`, `social` |
| `--campaign` | `utm_campaign` | Yes | Campaign name | `spring-sale-2026` |
| `--term` | `utm_term` | No | Paid search keyword | `running-shoes` |
| `--content` | `utm_content` | No | Which ad / link variant | `header-cta`, `video-ad` |

### Validation and error handling

Invalid input fails with a clear message and a non-zero exit code instead of generating a broken link. For example, a URL without a scheme:

```bash
python3 utm_link_builder.py --url example.com/pricing --source google --medium cpc --campaign spring-sale
```

```text
Error: Invalid URL 'example.com/pricing': scheme must be http or https (got ''). Include the full URL, for example https://example.com/page
```

Missing required flags, empty required values, missing CSV columns, and invalid batch rows (reported with their CSV line number) are handled the same way. Run `python3 utm_link_builder.py --help` for the full option list.

## Run the tests

```bash
python3 -m unittest -v
```

```text
----------------------------------------------------------------------
Ran 18 tests in 0.008s

OK
```

## Project structure

```text
utm-link-builder/
├── utm_link_builder.py       # CLI tool (single + batch UTM URL generation)
├── test_utm_link_builder.py  # unittest test suite
├── examples/
│   └── sample.csv            # sample batch-mode input
├── README.md
└── LICENSE                   # MIT
```

## License

MIT — see [LICENSE](LICENSE). Copyright (c) 2026 SMM Ahsan.
