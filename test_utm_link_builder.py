"""Unit tests for utm_link_builder. Run: python3 -m unittest -v"""

import csv
import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from utm_link_builder import build_utm_url, main, process_batch, slugify


class SlugifyTests(unittest.TestCase):
    def test_lowercases_and_hyphenates_spaces(self):
        self.assertEqual(slugify("Spring Sale 2026"), "spring-sale-2026")

    def test_strips_punctuation_and_collapses_separators(self):
        self.assertEqual(slugify("  Google Ads!! "), "google-ads")
        self.assertEqual(slugify("email_newsletter"), "email-newsletter")


class BuildUtmUrlTests(unittest.TestCase):
    def test_basic_required_params(self):
        result = build_utm_url(
            "https://example.com/pricing", "google", "cpc", "spring-sale"
        )
        self.assertEqual(
            result,
            "https://example.com/pricing"
            "?utm_source=google&utm_medium=cpc&utm_campaign=spring-sale",
        )

    def test_values_are_lowercased_and_slugified(self):
        with redirect_stderr(io.StringIO()):
            result = build_utm_url(
                "https://example.com/pricing",
                "Google Ads",
                "Paid Search",
                "Spring Sale 2026!",
            )
        self.assertIn("utm_source=google-ads", result)
        self.assertIn("utm_medium=paid-search", result)
        self.assertIn("utm_campaign=spring-sale-2026", result)

    def test_optional_term_and_content(self):
        with redirect_stderr(io.StringIO()):
            result = build_utm_url(
                "https://example.com/pricing",
                "google",
                "cpc",
                "spring-sale",
                term="running shoes",
                content="header-cta",
            )
        self.assertIn("utm_term=running-shoes", result)
        self.assertIn("utm_content=header-cta", result)

    def test_optional_params_omitted_when_not_provided(self):
        result = build_utm_url(
            "https://example.com/pricing", "google", "cpc", "spring-sale"
        )
        self.assertNotIn("utm_term", result)
        self.assertNotIn("utm_content", result)

    def test_preserves_existing_query_params_and_fragment(self):
        result = build_utm_url(
            "https://example.com/pricing?plan=pro&ref=partner#faq",
            "newsletter",
            "email",
            "weekly-digest",
        )
        self.assertEqual(
            result,
            "https://example.com/pricing?plan=pro&ref=partner"
            "&utm_source=newsletter&utm_medium=email"
            "&utm_campaign=weekly-digest#faq",
        )

    def test_replaces_existing_utm_params(self):
        result = build_utm_url(
            "https://example.com/pricing?utm_source=old&utm_medium=banner",
            "google",
            "cpc",
            "spring-sale",
        )
        self.assertNotIn("old", result)
        self.assertNotIn("banner", result)
        self.assertEqual(result.count("utm_source="), 1)

    def test_invalid_url_without_scheme_raises(self):
        with self.assertRaises(ValueError):
            build_utm_url("example.com/pricing", "google", "cpc", "spring-sale")

    def test_invalid_url_scheme_raises(self):
        with self.assertRaises(ValueError):
            build_utm_url("ftp://example.com/file", "google", "cpc", "spring-sale")

    def test_missing_required_param_raises(self):
        for kwargs in (
            {"source": "", "medium": "cpc", "campaign": "spring-sale"},
            {"source": "google", "medium": "  ", "campaign": "spring-sale"},
            {"source": "google", "medium": "cpc", "campaign": ""},
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    build_utm_url("https://example.com/pricing", **kwargs)


class BatchTests(unittest.TestCase):
    def _write_csv(self, directory: str, text: str) -> Path:
        path = Path(directory) / "input.csv"
        path.write_text(text, encoding="utf-8")
        return path

    def test_batch_writes_utm_url_column(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = self._write_csv(
                tmp,
                "url,source,medium,campaign,term,content\n"
                "https://example.com/pricing,Google,cpc,Spring Sale 2026,,header-cta\n"
                "https://example.com/blog,newsletter,email,weekly-digest,,\n",
            )
            output = Path(tmp) / "output.csv"
            with redirect_stderr(io.StringIO()):
                count = process_batch(source, output)
            self.assertEqual(count, 2)
            with output.open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(
                rows[0]["utm_url"],
                "https://example.com/pricing?utm_source=google&utm_medium=cpc"
                "&utm_campaign=spring-sale-2026&utm_content=header-cta",
            )
            self.assertIn("utm_campaign=weekly-digest", rows[1]["utm_url"])

    def test_batch_missing_column_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = self._write_csv(
                tmp, "url,source,medium\nhttps://example.com,google,cpc\n"
            )
            with self.assertRaises(ValueError):
                process_batch(source, Path(tmp) / "output.csv")

    def test_batch_invalid_row_reports_line_number(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = self._write_csv(
                tmp,
                "url,source,medium,campaign,term,content\n"
                "not-a-url,google,cpc,spring-sale,,\n",
            )
            with self.assertRaisesRegex(ValueError, "Line 2"):
                process_batch(source, Path(tmp) / "output.csv")


class CliTests(unittest.TestCase):
    def test_cli_single_url_prints_utm_url(self):
        stdout = io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(io.StringIO()):
            exit_code = main(
                [
                    "--url", "https://example.com/pricing",
                    "--source", "google",
                    "--medium", "cpc",
                    "--campaign", "Spring Sale 2026",
                ]
            )
        self.assertEqual(exit_code, 0)
        self.assertEqual(
            stdout.getvalue().strip(),
            "https://example.com/pricing?utm_source=google&utm_medium=cpc"
            "&utm_campaign=spring-sale-2026",
        )

    def test_cli_missing_required_args_exits_with_error(self):
        with redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as ctx:
                main(["--url", "https://example.com/pricing"])
        self.assertEqual(ctx.exception.code, 2)

    def test_cli_invalid_url_returns_error_code(self):
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            exit_code = main(
                [
                    "--url", "example.com/pricing",
                    "--source", "google",
                    "--medium", "cpc",
                    "--campaign", "spring-sale",
                ]
            )
        self.assertEqual(exit_code, 2)
        self.assertIn("Invalid URL", stderr.getvalue())

    def test_cli_batch_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "input.csv"
            source.write_text(
                "url,source,medium,campaign,term,content\n"
                "https://example.com/pricing,google,cpc,spring-sale,,\n",
                encoding="utf-8",
            )
            output = Path(tmp) / "output.csv"
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                exit_code = main(["--batch", str(source), "--output", str(output)])
            self.assertEqual(exit_code, 0)
            self.assertIn("Wrote 1 UTM URL(s)", stdout.getvalue())
            self.assertTrue(output.exists())


if __name__ == "__main__":
    unittest.main()
