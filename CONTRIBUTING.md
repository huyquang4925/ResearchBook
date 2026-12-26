# Contributing to ResearchBook

Thanks for helping! ResearchBook is a local-first research notebook: a FastAPI backend, a React frontend, a Node CLI (`rsbook`) and an MCP server. Contributions of any size are welcome — bug reports, translations, docs, tests and code.

Bạn có thể viết issue và PR bằng **tiếng Việt hoặc tiếng Anh**. Issues and PRs in Vietnamese or English are both fine.

## Where to start

- Issues labeled [`good first issue`](https://github.com/researchbook-team/ResearchBook/labels/good%20first%20issue) are small and well scoped.
- Issues labeled [`help wanted`](https://github.com/researchbook-team/ResearchBook/labels/help%20wanted) are bigger pieces we would love help with.
- Questions and ideas go to [Discussions](https://github.com/researchbook-team/ResearchBook/discussions).
- Found a security problem? Please do **not** open a public issue: follow [SECURITY.md](SECURITY.md).

Comment on an issue before starting so nobody duplicates work.

## Development setup

Requirements: Python 3.10+, Node.js 20.19+ or 22.12+, Git.

```bash
git clone https://github.com/researchbook-team/ResearchBook.git
cd ResearchBook
```

Run the app from source (first run creates `backend/.venv`, installs dependencies and builds the frontend):

| | Windows | macOS / Linux |
|---|---|---|
| Normal | `start.bat` | `./start.sh` |
| Hot reload (backend + Vite) | `dev.bat` | `./dev.sh` |

The app opens at http://127.0.0.1:8000. Add an API key for any one provider in **Settings**.

The full technical guide (architecture, configuration, API) is in [docs/development.md](docs/development.md) (Vietnamese); [docs/development.en.md](docs/development.en.md) contains the English translation of the developer section.

## Running the checks

CI runs all of these on every pull request; please run them locally first.

```bash
cd frontend && npm ci && npm run typecheck && npm run build && cd ..
npm --prefix frontend test
python -m pip install -r backend/requirements-dev.txt
python -X utf8 scripts/i18n_check.py check
python -m pytest -q backend/tests
node scripts/test_mcp.js
node scripts/test_cli.js
```

Tests use fake providers: they never call a real AI API and cost nothing. `npm test` needs Node.js 22.6+ because it runs TypeScript directly.

## Translations

UI text is written in Vietnamese and the Vietnamese sentence itself is the translation key (gettext style). Wrap visible text with `t()` / `tr()` in the frontend and `tr()` / `N_()` in the backend, then add translations to the JSON files in `frontend/src/i18n/locales/` and `backend/app/locales/`. `scripts/i18n_check.py` lists missing and unused keys. Details: [docs/i18n.md](docs/i18n.md).

## Pull requests

1. Fork the repo and create a branch from `main`.
2. Keep each PR focused on one change. Add or update tests when you change behavior.
3. Make sure the checks above pass and the UI still works in the browser.
4. Describe what changed and why; link the issue (`Fixes #123`).
5. A maintainer reviews every PR. CI must be green before merging.

For user-facing changes, suggest one short "What's new" line in the PR description. Please don't edit `backend/app/changelog.py`: its newest entry belongs to a version that is already published, so maintainers add the line and its translations with the next release.

## Code of Conduct

By taking part you agree to follow our [Code of Conduct](CODE_OF_CONDUCT.md).

## License

Contributions are released under the [MIT License](LICENSE).
