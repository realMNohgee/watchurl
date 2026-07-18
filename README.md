# watchurl 🔍

**Poll URLs on a schedule and detect content changes.** Zero dependencies, pure Python stdlib.

> Part of the monitoring suite — lightweight, cron-friendly URL change detection.

## One tool, many domains

| Domain | What watchurl does for you |
|---|---|
| 🛡️ **Security** | Monitor endpoints for unauthorized content changes |
| 📡 **API Health** | Detect regressions or unexpected API response drift |
| 🏷️ **Brand Protection** | Watch competitor or partner pages for updates |
| 📊 **Data Pipelines** | Trigger downstream jobs when upstream URLs change |
| 🤖 **Agent Tooling** | A single `--once --format json` call gives agents change signals |

## Install

```bash
git clone git@github.com:realMNohgee/watchurl.git
cd watchurl
pip install .
```

Or run directly without installing:

```bash
python3 -m watchurl.cli --help
```

## Quick start

```bash
# Watch a single URL, polling every 30 seconds
watchurl https://example.com --interval 30

# One-shot poll (cron-friendly) with JSON output
watchurl https://api.example.com/status --once --format json

# Watch multiple URLs with diffs on change, max 5 polls
watchurl https://example.com https://httpbin.org/get --diff --max-runs 5
```

## Flags

| Flag | Default | Description |
|---|---|---|
| `urls` (positional) | — | One or more URLs to watch |
| `--interval SECONDS` | 60 | Polling interval between checks |
| `--diff` | off | Show unified diff of changed content (text only) |
| `--once` | off | Poll once and exit (good for cron) |
| `--timeout SECONDS` | 10 | Per-request timeout |
| `--max-runs N` | ∞ | Stop after N polls |
| `--format FORMAT` | text | `text` (colored), `json`, or `csv` |

## Example output

```
[https://example.com] — BASELINE: abc123def456...
[https://example.com] — CHANGE DETECTED
  Old hash: abc123def456...
  New hash: 789xyz012...
  --- Diff ---
  +<p>New content here</p>
  -<p>Old content here</p>
```

## License

MIT — see [LICENSE](LICENSE).

---

🧰 **[Tool on Hermtica Marketplace](https://hermtica.com/marketplace)** — the open, agent-agnostic marketplace for AI agent tools.
