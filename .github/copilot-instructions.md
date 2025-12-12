## Purpose

This file gives concise, actionable guidance for AI coding agents (Copilot-style) to become productive in this repository. Focus on discoverable artifacts first and ask the human when essential source or build files are missing.

## Big picture (what I can see)

- Repository name: `gst-validate` — appears to contain GST return artifacts (PDF/XLSX/JSON samples). Example sample: `returns_11122025_06aanfh6005m1z6_oct_2025.json`.
- There are no source code files or manifests present in the repository root (no `package.json`, `pyproject.toml`, `go.mod`, etc.). Treat the repository as data-first until the owner provides code.

## First actions for an AI agent

- Search for source or manifest files: run `ls -la`, then look for `package.json`, `pyproject.toml`, `requirements.txt`, `setup.py`, `Makefile`, `go.mod`, or `Cargo.toml`. If none exist, ask the user where the code lives.
- If manifests are missing, inspect the repo contents for data samples (we have: `GSTR1_*.pdf`, `GSTR3B_*.xlsx`, `returns_*.json`, `attachments.zip`) and rely on them for creating examples, tests, or validation code.

## Project-specific patterns & conventions (discoverable)

- Sample data naming: `returns_{ddmmyyyy}_{gstin_lower}_{period_month_year}.json` — use this filename pattern when adding or generating sample payloads.
- JSON sample fields commonly present: `gstin`, `fp` (period), `version`, `hash`, `b2b`, `b2cs`, `hsn`, `doc_issue`. Use these keys when writing schema validators or fixtures.

## How to proceed if you are adding code

- Determine language by the manifest. If none, ask the user which language/runtime to use (Python/Node/etc.).
- Minimal tasks an agent can do without additional instructions:
  - Add a `README.md` that documents that the repo currently contains only data files and requests source code location.
  - Add a small validator script (when language chosen) that loads `returns_*.json` and validates presence and types of top-level keys.
  - Add unit tests that assert the schema of the provided `returns_*.json` sample.

## Example quick-start checks (run before coding)

- Detect language/manifests:
  - `test -f package.json && echo node || test -f pyproject.toml && echo python || echo unknown`
- Find entrypoints or likely script files:
  - `rg "if __name__ == \"__main__\"|def main\(|console\.log\(|module\.exports" || true`

## When to stop and ask the user

- No source files or build/test commands are present — ask:
  - "Where is the source code?" or "Which language/runtime should I use to add a validator?"
  - Provide choices (Python with `pyproject`, Node with `package.json`, Go, etc.).

## Key files to reference (current state)

- `returns_11122025_06aanfh6005m1z6_oct_2025.json` — canonical sample payload for tests/validators.
- `GSTR1_06AANFH6005M1Z6_102025.pdf` and `GSTR3B_*.xlsx` — examples of other supplied artifacts; may be used for end-to-end integration tests or manual validation.

## Examples the agent may add (concrete snippets)

- A one-file Python validator to parse the sample JSON and assert top-level keys exist (add only after user confirms Python is acceptable).

## Tone & collaboration

- Keep changes minimal and ask for confirmation before committing code that assumes a language or build system.
- Prefer to add a short `README.md` and a `CONTRIBUTING.md` note explaining where to find source code if it's kept elsewhere (monorepo, sibling repo, private branch).

If anything here is unclear or you want this adapted for a specific language/runtime, tell me which language and I will update the instructions and add a minimal validator + tests.
