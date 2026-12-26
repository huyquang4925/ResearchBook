## What and why

<!-- Mô tả ngắn thay đổi và lý do. Describe the change and why it is needed. -->

Fixes #

## How it was tested

<!-- Steps, screenshots, or commands you ran. -->

## Checklist

- [ ] `python -m pytest -q backend/tests` passes
- [ ] `npm run typecheck`, `npm test` and `npm run build` pass in `frontend/`
- [ ] `python -X utf8 scripts/i18n_check.py check` passes (new UI text wrapped with `t()` / `tr()` and translated)
- [ ] `node scripts/test_mcp.js` and `node scripts/test_cli.js` pass (if `bin/` changed)
- [ ] Tests added or updated for changed behavior
- [ ] Suggested "What's new" line in this description (user-facing changes only)
