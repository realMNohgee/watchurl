# MIT License
#
# Copyright (c) 2025 watchurl contributors
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

"""
watchurl — Poll URLs on a schedule and detect content changes.

Monitors one or more URLs by periodically fetching their content, computing
SHA256 hashes, and reporting when content changes. Supports text diff output,
JSON structured records, and CSV output.

Usage:
    watchurl https://example.com
    watchurl https://example.com --interval 30 --diff
    watchurl https://example.com --once --format json
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import sys
import time
import urllib.error
import urllib.request
from difflib import unified_diff

# ── ANSI styling helpers ────────────────────────────────────────────────
_BOLD = "\033[1m"
_RESET = "\033[0m"
_RED = "\033[31m"
_GREEN = "\033[32m"
_YELLOW = "\033[33m"
_BLUE = "\033[34m"
_CYAN = "\033[36m"


def fetch_url(url: str, timeout: int) -> tuple:
    """Fetch a URL and return (content_bytes | None, error_str | None)."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "watchurl/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read(), None
    except urllib.error.URLError as e:
        return None, str(e.reason)
    except Exception as e:
        return None, str(e)


def hash_content(content: bytes) -> str:
    """Return the SHA256 hex digest of *content*."""
    return hashlib.sha256(content).hexdigest()


def is_text(content: bytes) -> bool:
    """Heuristic: return True if *content* looks like text (not binary)."""
    if not content:
        return False
    if b"\x00" in content:
        return False
    try:
        content.decode("utf-8")
        return True
    except UnicodeDecodeError:
        return False


# ── Formatters ───────────────────────────────────────────────────────────

def _text_baseline(url: str, sha: str) -> str:
    return f"{_BOLD}{_BLUE}[{url}]{_RESET} — BASELINE: {sha}"


def _text_unchanged(url: str, sha: str) -> str:
    return f"[{url}] — unchanged ({sha[:12]}…)"


def _text_change(url: str, old_sha: str, new_sha: str,
                 diff_lines: list | None) -> str:
    parts = [f"{_BOLD}{_YELLOW}[{url}]{_RESET} — CHANGE DETECTED",
             f"  Old hash: {old_sha}",
             f"  New hash: {new_sha}"]
    if diff_lines:
        parts.append(f"  {_CYAN}--- Diff ---{_RESET}")
        for line in diff_lines:
            if line.startswith("+"):
                parts.append(f"  {_GREEN}{line.rstrip()}{_RESET}")
            elif line.startswith("-"):
                parts.append(f"  {_RED}{line.rstrip()}{_RESET}")
            elif line.startswith("@@"):
                parts.append(f"  {_CYAN}{line.rstrip()}{_RESET}")
            else:
                parts.append(f"  {line.rstrip()}")
    return "\n".join(parts)


def _text_error(url: str, error: str) -> str:
    return f"{_BOLD}{_RED}[{url}]{_RESET} — ERROR: {error}"


def _json_record(**kwargs) -> str:
    kwargs.setdefault("timestamp", time.time())
    return json.dumps(kwargs)


# ── CSV writer (global, flushed on every write) ──────────────────────────

_csv_writer = None  # type: ignore[assignment]
_csv_output = None  # type: ignore[assignment]


def _csv_init():
    """Initialize CSV writer on stdout."""
    global _csv_writer, _csv_output
    _csv_output = io.StringIO()
    _csv_writer = csv.writer(_csv_output)
    _csv_writer.writerow(["timestamp", "url", "status", "hash",
                          "old_hash", "error", "diff"])
    sys.stdout.write(_csv_output.getvalue())
    _csv_output.truncate(0)
    _csv_output.seek(0)


def _csv_emit(timestamp: float, url: str, status: str, hash_val: str = "",
              old_hash: str = "", error: str = "", diff: str = ""):
    _csv_writer.writerow([f"{timestamp:.3f}", url, status, hash_val,
                          old_hash, error, diff])
    sys.stdout.write(_csv_output.getvalue())
    sys.stdout.flush()
    _csv_output.truncate(0)
    _csv_output.seek(0)


# ── Output dispatcher ────────────────────────────────────────────────────

def emit_baseline(fmt: str, url: str, sha: str):
    if fmt == "json":
        print(_json_record(url=url, status="baseline", hash=sha))
    elif fmt == "csv":
        _csv_emit(time.time(), url, "baseline", hash_val=sha)
    else:
        print(_text_baseline(url, sha))


def emit_unchanged(fmt: str, url: str, sha: str):
    if fmt == "json":
        print(_json_record(url=url, status="unchanged", hash=sha))
    elif fmt == "csv":
        _csv_emit(time.time(), url, "unchanged", hash_val=sha)
    else:
        print(_text_unchanged(url, sha))


def emit_change(fmt: str, url: str, old_sha: str, new_sha: str,
                diff_text: str | None, diff_lines: list | None):
    if fmt == "json":
        rec = {"url": url, "status": "changed",
               "old_hash": old_sha, "new_hash": new_sha}
        if diff_text is not None:
            rec["diff"] = diff_text
        print(_json_record(**rec))
    elif fmt == "csv":
        _csv_emit(time.time(), url, "changed", hash_val=new_sha,
                  old_hash=old_sha, diff=diff_text or "")
    else:
        print(_text_change(url, old_sha, new_sha, diff_lines))


def emit_error(fmt: str, url: str, error: str):
    if fmt == "json":
        print(_json_record(url=url, status="error", error=error))
    elif fmt == "csv":
        _csv_emit(time.time(), url, "error", error=error)
    else:
        print(_text_error(url, error))


# ── Argument parser ──────────────────────────────────────────────────────

def _common_flags() -> argparse.ArgumentParser:
    """Return a parent parser with the --format flag (shared pattern)."""
    parent = argparse.ArgumentParser(add_help=False)
    parent.add_argument(
        "--format", choices=["text", "json", "csv"], default="text",
        help="Output format: text (colored), json, or csv (default: text)",
    )
    return parent


def build_parser() -> argparse.ArgumentParser:
    """Construct the argument parser for watchurl."""
    common = _common_flags()

    p = argparse.ArgumentParser(
        prog="watchurl",
        description="Poll URLs on a schedule and detect content changes. "
                    "Pure Python stdlib only.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        parents=[common],
    )

    p.add_argument("urls", nargs="+",
                   help="One or more URLs to watch")
    p.add_argument("--interval", type=int, default=60,
                   help="Polling interval in seconds (default: 60)")
    p.add_argument("--diff", action="store_true",
                   help="Show unified diff when content changes "
                        "(text responses only)")
    p.add_argument("--once", action="store_true",
                   help="Poll once and exit (good for cron)")
    p.add_argument("--timeout", type=int, default=10,
                   help="Per-request timeout in seconds (default: 10)")
    p.add_argument("--max-runs", type=int, default=None,
                   help="Stop after N polls (default: run forever)")
    return p


# ── Main logic ───────────────────────────────────────────────────────────

def main(argv: list[str] | None = None) -> int:
    """Entry point.  Returns an exit code (0 = success)."""

    args = build_parser().parse_args(argv)

    urls: list[str] = args.urls
    interval: int = args.interval
    timeout: int = args.timeout
    max_runs: int | None = args.max_runs
    once: bool = args.once
    show_diff: bool = args.diff
    fmt: str = args.format

    if fmt == "csv":
        _csv_init()

    # State: url -> {"hash": str, "content": bytes}
    state: dict[str, dict] = {}
    run_count = 0

    try:
        while True:
            run_count += 1

            for url in urls:
                content, error = fetch_url(url, timeout)

                if error is not None:
                    emit_error(fmt, url, error)
                    continue

                new_hash = hash_content(content)
                old_entry = state.get(url)

                if old_entry is None:
                    # First poll — establish baseline
                    state[url] = {"hash": new_hash, "content": content}
                    emit_baseline(fmt, url, new_hash)
                    continue

                old_hash = old_entry["hash"]

                if new_hash != old_hash:
                    # Change detected — optionally compute diff
                    diff_text = None
                    diff_lines = None
                    if show_diff:
                        try:
                            old_text = old_entry["content"].decode(
                                "utf-8", errors="replace"
                            )
                            new_text = content.decode(
                                "utf-8", errors="replace"
                            )
                            diff_lines = list(unified_diff(
                                old_text.splitlines(keepends=True),
                                new_text.splitlines(keepends=True),
                                fromfile=f"{url} (old)",
                                tofile=f"{url} (new)",
                            ))
                            diff_text = "".join(diff_lines)
                        except Exception:
                            diff_text = "(binary content — no diff available)"

                    emit_change(fmt, url, old_hash, new_hash,
                                diff_text, diff_lines)

                    # Update state
                    state[url] = {"hash": new_hash, "content": content}
                else:
                    emit_unchanged(fmt, url, new_hash)

            if once:
                break
            if max_runs is not None and run_count >= max_runs:
                break

            time.sleep(interval)

    except KeyboardInterrupt:
        pass   # graceful exit on Ctrl-C

    return 0


if __name__ == "__main__":
    sys.exit(main())
