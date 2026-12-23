# ResearchBook – developer guide

This guide translates the "Notebook and sources" subsection of section 2 and section 8 of the [full Vietnamese developer documentation](development.md). For the remaining sections, see the full reference.

## 2. Usage

### Notebook and sources

- The home page shows notebooks as cards. The "⋮" menu on each card: rename, change icon, **set password** (only when the notebook has no password yet; once set, the notebook locks immediately), delete. Changing or removing the password must be done inside the notebook.
- **Create notebook**: click "Create notebook" to open a dialog with **Name**, **Icon**, **Description** and **Password**. All fields are optional; leave them all blank and the notebook is created as before (named automatically after the first source).
- **Top of the Chat panel** (like NotebookLM): a bordered frame around the notebook icon (click to change it), the **notebook name** in large text and the creation date; below is the **description** (all in the font chosen in Customize → Font; write `**text**` for bold; a long description gets a "Show more" button). This section always sits at the top of the conversation, even after you have asked questions. Suggested questions appear after each AI reply. Edit the description with the "Edit description" / "Add description" button next to the date, or **Customize → Notebook description**. The description only appears inside the notebook, not on the home page.
- Inside a notebook there are 3 columns: **Sources | Chat | Studio**. A window narrower than 1024px (or a phone) switches to 3 tabs.
- **Add sources**: drag and drop files, paste text, or enter a web page address.

  | Type | Notes |
  |---|---|
  | PDF | Keeps the original page numbers (including Roman-numbered pages). Password-protected PDFs report a clear error |
  | Scanned PDF | No text layer → **AI reads the text (OCR)** using a model with `"vision": true`, 5 pages at a time, keeping the exact page numbers. Up to `OCR_MAX_PAGES` pages |
  | Images `.png`, `.jpg`, `.webp` | Photos of documents, whiteboards… → AI reads the text. Up to `MAX_IMAGE_MB` |
  | Word `.docx` | Keeps headings, lists and tables. Legacy `.doc` files are not supported (use "Save As" `.docx`) |
  | PowerPoint `.pptx` | Text on slides, tables, presenter notes; each slide is a "page" for citations |
  | Excel `.xlsx` | Each sheet becomes a section, each row a line; hidden sheets are skipped. Reads values only, not formulas or charts |
  | OpenDocument `.odt` | Like Word (headings, lists, tables, bold / italic, footnotes); skips auto-generated tables of contents, comments and deleted content. Has page numbers when the file was saved from LibreOffice (soft page breaks) |
  | OpenDocument `.ods` / `.odp` | Like Excel / PowerPoint (hidden sheets are skipped; each slide is a "page", with presenter notes) |
  | EPUB `.epub` | Chapters in reading order (spine), chapter headings become sections; table of contents pages are skipped. DRM-protected books report an error |
  | HTML `.html` / `.htm` | Pages saved locally or documents exported to HTML: reads the full structure, skipping menus / headers / footers; if there is a single `<main>` / `<article>`, only that part is used. Detects the encoding automatically |
  | `.txt`, `.md` | Automatically detects encodings: UTF-8, UTF-16, Windows-1258… |
  | Web page | Extracts the main content, skips menus/ads; links to PDF files work too |
  | Paste text | Up to 2 million characters |

- Sources are processed in the background (status *Processing* → *Ready* or *Error* with a reason). Failed sources can be reprocessed with "Reprocess" from the menu.
- The checkbox next to each source determines whether that source is used for chat and Studio.
- Click a source to view its full text.

- **Pin notebook**: click the pin icon on the card / row (or the ⋮ menu → **Pin to top**). Pinned notebooks appear at the top in a **Pinned** group; locked notebooks can be pinned too.
- **Source folders** (notebooks with many documents): the folder button above the source list → **New folder**, switch between **View by folder** and **List view**. Folders can be collapsed / expanded, show a source count and have a **turn the whole folder on / off** checkbox; a folder's ⋮ menu: rename, move up / down, delete (sources are not deleted). **Drag and drop** sources onto another folder (hold Ctrl to copy, without removing them from the old folder) or use a source's ⋮ → **Folders** to tick: **a source can be in several folders**. Sources not yet filed are under **Unfiled**. There is a **Search sources** box (no need to type accents) and **sort** (order added, newest, name, type). Folders are included when exporting / importing a notebook.
- **Drag and drop files** from your computer anywhere in the notebook to add sources (no need to open a dialog).
- **Keyboard shortcuts** (press `?` to view them): `N` / `Alt+N` create a notebook; `/` search notebooks / search sources; `A` / `Alt+A` add sources; `C` / `Alt+C` jump to the question box; `[` `]` hide / show the Sources / Studio columns; `Alt+H` back to the list; `Ctrl+,` open Settings. Single-letter shortcuts only work when you are not typing in an input box. `Ctrl+N` is usually captured by the browser to open a new window, so use `N` or `Alt+N`.

## 8. For developers

### Technology

- **Backend**: FastAPI + uvicorn, SQLite (WAL, FTS5), calls AI providers through `httpx` (no vendor SDKs), streams with SSE. Libraries: `pypdf`, `python-docx` (+ `lxml` for PPTX/XLSX), `trafilatura`, `charset-normalizer`.
- **Frontend**: React 19 + Vite + TypeScript + Tailwind, React Query, `react-markdown` + `remark-gfm`, `markmap-view` (draws mind maps, MIT, runs offline); dialogs, menus and notifications are all custom-built.

### Structure

| Path | Role |
| --- | --- |
| `start.bat, dev.bat` | start from source (logic in scripts/launcher.py) |
| `bin/rsbook.js` | rsbook command for the npm install (downloads Python; uv is downloaded only when libraries need to be installed, then removed; menu, stop/status/update/uninstall); it never opens the browser by itself, only from the menu |
| `bin/mcp.js` | rsbook mcp: MCP server (stdio, no third-party libraries) calling the running ResearchBook API: tools (+ structuredContent), prompts, progress reporting, cancellation; find notebooks by accent-insensitive name; errors have codes (NOT_FOUND, LOCKED...) + retry flag; deletion requires a preview then confirm with id; long jobs run in background (background=true → task_status / cancel_task, lost when MCP stops); rsbook mcp config prints a ready-to-paste config, `rsbook mcp install <app>` writes to the app's config file; RESEARCHBOOK_MCP_READONLY / _AUTOSTART / RESEARCHBOOK_URL variables. The Settings → MCP guide lives in `frontend/src/components/settings/McpPanel.tsx` + `mcpApps.ts`: when apps or config files change in `installTargets()`, update `mcpApps.ts` too |
| `package.json` | npm package "researchbook" (scripts/prepack.js runs before packaging) |
| `server.json` | MCP Registry manifest (prepack syncs its version with package.json) |
| `scripts/chat.py` | test chat from the command line |
| `scripts/eval_*.py` | measure retrieval quality (one notebook / multiple document types) |
| `backend/.env.example` | configuration template |
| `backend/models.json` | model list + prices |
| `backend/app/main.py` | FastAPI, Vietnamese error handling, serves frontend/dist |
| `backend/app/security.py` | Host allowlist, CSRF protection, body size limits, security headers |
| `backend/app/config.py, db.py` | configuration, SQLite + migrations (migrations/*.sql) |
| `backend/app/routers/` | notebooks, sources, folders (source folders), retrieval, chat, notes, studio, backup |
| `backend/app/ingest/` | pdf, word, office (pptx/xlsx), odf (odt/ods/odp), epub, markup (html), text, url (SSRF protection), ocr (AI text recognition) |
| `backend/app/services/` | chunker, ingestion (background processing), vi_text, budget (cost log, budgets), backup (backups, automatic backup before updates, notebook export/import), whatsnew (What's new, first-run guide), tokencal (provider-specific token estimate calibration), uvtool, addons, cleanup, remote + remote_server (phone access), report (bug report file) |
| `backend/app/changelog.py` | release notes for the What's new section |
| `backend/app/remote_gate.py` | access gate for phone connections (LAN, Host, Origin, login, permissions) |
| `backend/app/retrieval/` | retrieve(): Vietnamese FTS5 + embedding (embedding.py), full-context / search mode, RRF, full chapter / section reading (focus.py), reranking (rerank.py) |
| `backend/app/providers/` | gemini, openai, anthropic, openai_compat (deepseek, groq), registry (models.json), reasoning, pricing |
| `backend/app/chat/` | prompts, citations, citation_check, followups, context (estimation), service (SSE) |
| `backend/app/studio/` | prompts (tasks), service (chunking then merging), export (Markdown), audio (Gemini TTS voice generation + MP3 compression for Audio Overviews) |
| `backend/tests/` | pytest + sample files in fixtures/ |
| `frontend/src/api/` | fetch client, React Query hooks, SSE |
| `frontend/src/pages/` | notebook list, notebook page, Cost & backup |
| `frontend/src/components/` | sources, chat, studio, ai (model picker), common |
| `frontend/src/lib/` | theme, models, cost |
| `frontend/src/i18n/locales/*.json` | UI translations (the Vietnamese sentence is the key) |

<details>
<summary>Original repository tree (Vietnamese annotations)</summary>

```
start.bat, dev.bat      khởi động từ mã nguồn (logic trong scripts/launcher.py)
bin/rsbook.js           lệnh rsbook của bản cài bằng npm (tải Python; uv chỉ tải khi cần cài thư viện rồi xoá;
                        menu, stop/status/update/uninstall); không tự mở trình duyệt, chỉ mở khi chọn trong menu
bin/mcp.js              rsbook mcp: máy chủ MCP (stdio, không thư viện ngoài) gọi API của ResearchBook đang chạy:
                        tools (+ structuredContent), prompts, báo tiến độ, huỷ; tìm notebook theo tên không dấu;
                        lỗi có mã (NOT_FOUND, LOCKED...) + cờ thử lại; xoá phải xem trước rồi confirm bằng id;
                        việc dài chạy nền (background=true → task_status / cancel_task, mất khi tắt MCP);
                        rsbook mcp config in cấu hình dán sẵn, rsbook mcp install <app> tự ghi vào tệp cấu hình;
                        biến RESEARCHBOOK_MCP_READONLY / _AUTOSTART / RESEARCHBOOK_URL. Trang hướng dẫn Cài đặt → MCP:
                        frontend/src/components/settings/McpPanel.tsx + mcpApps.ts (đổi ứng dụng, tệp cấu hình ở
                        installTargets() thì sửa cả mcpApps.ts)
package.json            gói npm "researchbook" (scripts/prepack.js chạy trước khi đóng gói)
server.json             khai báo cho MCP Registry (prepack tự đồng bộ phiên bản với package.json)
scripts/chat.py         thử chat từ dòng lệnh
scripts/eval_*.py       đo chất lượng tìm đoạn (một notebook / nhiều loại tài liệu)
backend/
  .env.example          mẫu cấu hình
  models.json           danh sách model + giá
  app/
    main.py             FastAPI, xử lý lỗi tiếng Việt, phục vụ frontend/dist
    security.py         Host allowlist, chống CSRF, giới hạn body, header bảo mật
    config.py, db.py    cấu hình, SQLite + migration (migrations/*.sql)
    routers/            notebooks, sources, folders (thư mục nguồn), retrieval, chat, notes, studio, backup
    ingest/             pdf, word, office (pptx/xlsx), odf (odt/ods/odp), epub, markup (html), text, url (chặn SSRF),
                        ocr (AI đọc chữ)
    services/           chunker, ingestion (xử lý nền), vi_text, budget (nhật ký chi phí, ngân sách),
                        backup (sao lưu, tự sao lưu trước khi cập nhật, xuất/nhập notebook), whatsnew (Có gì mới,
                        hướng dẫn lần đầu), tokencal (hiệu chỉnh ước tính token theo hãng), uvtool, addons, cleanup,
                        remote + remote_server (mở từ điện thoại), report (tệp báo lỗi)
    changelog.py        nhật ký phiên bản cho mục Có gì mới
    remote_gate.py      cổng bảo vệ cho truy cập từ điện thoại (mạng nội bộ, Host, Origin, đăng nhập, quyền)
    retrieval/          retrieve(): FTS5 tiếng Việt + embedding (embedding.py), gửi toàn bộ / tìm kiếm, RRF,
                        đọc trọn chương / mục (focus.py), xếp hạng lại (rerank.py)
    providers/          gemini, openai, anthropic, openai_compat (deepseek, groq),
                        registry (models.json), reasoning, pricing
    chat/               prompts, citations, citation_check, followups, context (ước lượng), service (SSE)
    studio/             prompts (các tác vụ), service (chia phần rồi gộp), export (Markdown), audio (đọc giọng
                        Gemini TTS + nén MP3 cho Tóm tắt âm thanh)
  tests/                pytest + file mẫu trong fixtures/
frontend/src/
  api/                  client fetch, hooks React Query, SSE
  pages/                danh sách notebook, trang notebook, Chi phí & sao lưu
  components/           sources, chat, studio, ai (bộ chọn model), common
  lib/                  theme, models, cost
  i18n/locales/*.json   bản dịch giao diện (khoá là câu tiếng Việt)
```

</details>

### Publishing releases

Users install with `npm i -g researchbook` (the `rsbook` command, code in `bin/rsbook.js`). The npm package only includes the entries in `"files"` in `package.json`: backend code, `scripts/launcher.py`, and the built UI (`frontend/dist`). It never includes `.env`, `data\`, or `.venv`. The npm package is **public**: anyone can download and read the code in it.

1. Change the version in **two** places so they match: `backend/app/__init__.py` (`__version__ = "1.9"`) and `package.json` (`"version": "1.9.0"`). Add an entry for the new version at the **top** of `backend/app/changelog.py` (a short user-facing sentence): it appears in **What's new** for users who update.
2. Try it locally before releasing: from the repository root, run `npm i -g .` and then `rsbook`. This creates a link to the source folder (it runs the current code directly; remember to build the UI first); test data lives in `%USERPROFILE%\.researchbook`. Afterwards, run `rsbook uninstall`: it deletes the test data and link while leaving the source folder intact. To test the exact package you will publish, use `npm pack` then `npm i -g .\researchbook-1.9.0.tgz`.
3. Publish: `npm login` (once), then `npm publish` from the repository root. The **Multilingual** model package is a separate npm package `researchbook-e5-multi` (folder `packages/researchbook-e5-multi`, unmodified upstream, ~82 MB compressed): prepare it with `backend\.venv\Scripts\python scripts\pack_multi_model.py backend\.models\multilingual-e5-small`, then run `npm publish` inside the package folder; if npm fails, the app downloads it from Hugging Face automatically. The **Basic** model package (Vietnamese–English–French) is a separate npm package `researchbook-e5-vien` (folder `packages/researchbook-e5-vien`); only republish it when the model changes: run `uv run --no-project --with onnx --with numpy python scripts/prune_vocab.py backend/.models/multilingual-e5-small packages/researchbook-e5-vien`, update `NPM_VERSION` and the SHA-256 hash in `backend/app/retrieval/local_embed.py` to match `manifest.json` (add a `Legacy` entry recording the old file sizes so machines with the old version upgrade themselves), then run `npm publish` inside the package folder **before** releasing the ResearchBook version that uses it. Before packaging, `scripts/prepack.js` automatically checks that the two versions match, rebuilds the UI and cleans `__pycache__`.
   - The **Holiday logo** pack is a separate npm package `researchbook-festive-logos` (folder `packages/researchbook-festive-logos`, ~27 KB compressed). Republish it only when the images change: run `node scripts/pack_festive_logos.mjs "<image folder>"`, bump `version` in the package's `package.json`, update `VERSION` and `MANIFEST_SHA256` in `backend/app/services/festive_logos.py`, then run `npm publish` in the package folder **before** releasing ResearchBook. The holiday dates live in `frontend/src/lib/holidays.ts`: every year, add the dates of Eid al-Fitr, Holi, Diwali, Hanukkah and Oktoberfest to `WORLD_DATED` / `NATIONAL_DATED` (a holiday is skipped in years missing from the table). The time zone table `frontend/src/lib/timeZones.ts` is generated by `scripts/gen_timezones.mjs`.
4. The user's machine checks npm about every 6 hours (or immediately when hovering over the version number in the bottom-left corner): when it finds a new version, it shows the **Update available** button (*Cập nhật bản mới* in the Vietnamese UI); clicking it makes `rsbook` install the new version with npm and restart. Data in `~/.researchbook` is untouched; database migrations run automatically at startup.
5. MCP Registry (after `npm publish`, so AI assistants can find ResearchBook): `prepack` has already updated the version in `server.json` to match (commit this file). Install [`mcp-publisher`](https://github.com/modelcontextprotocol/registry), run `mcp-publisher login github` (the account must be a member of the researchbook-team organization, since the name is `io.github.researchbook-team/researchbook`, matching `mcpName` in `package.json`), then run `mcp-publisher publish` from the repository root.
6. GitHub Release + GitHub Packages: push the tag `vX.Y.Z`, then create a Release for that tag (`gh release create vX.Y.Z --title "v X.Y.Z" --notes-file …`). The workflow `.github/workflows/publish-packages.yml` runs automatically: it waits for all tests and the install test to pass, builds the container (`Dockerfile`), smoke-tests it (startup, `/api/health`, rejecting unknown `Host` headers, data persistence after restart, running as a non-root user), then pushes `ghcr.io/researchbook-team/researchbook` with the tags `X.Y.Z`, `X.Y`, and `latest` for `linux/amd64` and `linux/arm64`. It can be re-run manually from the Actions tab (*Run workflow*). The npm package is only published on npmjs.com (`npm publish`), not to GitHub Packages.

Test a real install on Linux, Mac (Apple chip) and Windows: workflow `.github/workflows/install-test.yml` (GitHub **Actions** tab → *Run workflow*, or automatically when a Release is created, before the container is published): packages, runs `npm i -g`, runs `rsbook`, installs the Basic reader add-on, runs `rsbook report`, and stops.

Test the update flow without an actual release: set `RESEARCHBOOK_REGISTRY` (a registry that returns `{"version": ...}` at `/researchbook/latest`) and `RESEARCHBOOK_UPDATE_SPEC` (path to the new version's `.tgz` file).

### Testing

```bat
cd backend
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest -q
```

```bat
cd frontend
npm run typecheck
npm test
```

`npm test` runs TypeScript directly, so it requires Node.js 22.6+.

MCP server and `rsbook` command (Node, no Python needed; fake backend, no network calls):

```bat
node scripts\test_mcp.js
node scripts\test_cli.js
```

The workflow `.github/workflows/ci.yml` runs all of these (UI build and tests, `npm audit`, `pip-audit`, translations, pytest, and the two files above; pytest and the CLI also run on Windows and macOS, the CLI on Node 18 too; and a trial Docker build) for every PR and every push to `main`; Actions are pinned by commit SHA.

Tests use fake providers, never call real APIs, and cost nothing. To regenerate the sample PDF files: `.venv\Scripts\python tests\make_fixtures.py`.

Measure retrieval quality (runs on a copy / temporary directory and does not write to real data; keys are only read from `backend\.env`):

```bat
:: một notebook có sẵn: câu tự sinh từ tài liệu (miễn phí), so các cách trộn / rerank
backend\.venv\Scripts\python scripts\eval_retrieval.py --notebook "tên notebook"
:: nhiều loại tài liệu (giáo trình, luật, báo cáo, truyện, tiếng Anh...): AI rẻ viết câu hỏi diễn đạt lại
:: (~$0.006 cho 45 đoạn, lưu lại để chạy lại không tốn thêm), đo đúng đường tìm của app so với chỉ tìm từ khoá
backend\.venv\Scripts\python scripts\eval_suite.py --suite scripts\eval_suite.json --work D:\rb-eval ^
    --db-notebook "tên notebook=Truyện"
```

Replace the example notebook name with a notebook in your test copy. The first command generates free questions from one notebook to compare result blending and reranking. The second uses inexpensive AI-generated paraphrases across document types and saves them for reuse (the example costs about $0.006 for 45 passages).

The document set is declared in `scripts/eval_suite.json` (a file or URL for each type; the sample includes a public-domain English book). First measurement (3 sets, 190 questions): exact quotes from documents ranked first 60–67% → 100% after the fix; paraphrased / hastily typed questions are still weak with long stories (hit in the top 10 results 33–47%) — the next area for improvement.

Try chat from the command line (sending a question calls the real API and **costs money**):

```bat
backend\.venv\Scripts\python scripts\chat.py --models
backend\.venv\Scripts\python scripts\chat.py "Câu hỏi của bạn" --model gemini-3.5-flash-lite --reasoning low
```

### Main API

Full documentation, try it directly: http://127.0.0.1:8000/docs

| Method | Path | Description |
|---|---|---|
| GET | `/api/health` | Server status, schema version |
| GET/POST | `/api/notebooks` | List / create notebooks |
| GET/PATCH/DELETE | `/api/notebooks/{id}` | View / edit (name, icon, description) / delete (with all data) |
| POST | `/api/notebooks/{id}/unlock` \| `/lock` | Unlock with password (returns a ticket, sent back in the `X-Notebook-Key` header) / lock again |
| PUT | `/api/notebooks/{id}/password` | Set / change / remove password (`current_password`, `new_password`) |
| GET | `/api/notebooks/{id}/sources` | List sources |
| POST | `/api/notebooks/{id}/sources/upload` \| `/text` \| `/url` | Add sources |
| PATCH | `/api/notebooks/{id}/sources/enabled` | Enable/disable in bulk |
| GET/PATCH/DELETE | `/api/sources/{id}` | Source; `/content` full text; `/reprocess` reprocess |
| GET | `/api/chunks/{id}` | One passage (used for citations) |
| POST | `/api/notebooks/{id}/retrieve` | See which passages chat would send to the AI |
| GET | `/api/models` | Available models (with prices), providers missing keys |
| GET | `/api/models/remote/{provider}` | Model list from the provider's API |
| GET/PATCH | `/api/notebooks/{id}/ai-settings` | Model, default reasoning level |
| POST | `/api/notebooks/{id}/context-estimate` | Estimate tokens and cost before sending |
| POST | `/api/notebooks/{id}/chat` | SSE: `start` → `thinking`* → `token`* → `citations` → `suggestions` → `usage` (with `cost_usd`) → `done`/`error` |
| GET/DELETE | `/api/notebooks/{id}/messages` | Chat history / clear |
| GET | `/api/studio/tasks` | List Studio tasks |
| POST | `/api/notebooks/{id}/studio/{task}` | SSE: `start` → `progress`* → `token`* → `citations` → `usage` → `done`/`error`. Body: `model`, `topic` (required for `mindmap`), `count` (5-50, `quiz`) |
| GET/POST | `/api/notebooks/{id}/notes` | Notes |
| GET/PATCH/DELETE | `/api/notes/{id}` | Notes; `/export.md` downloads Markdown |
| POST | `/api/messages/{id}/save-as-note` | Save an answer as a note |
| GET | `/api/usage?days=30`, `/api/budget` | Cost statistics; budget status |
| GET/POST | `/api/backups` | List backups / create a backup; `GET /api/backups/{name}` downloads it |
| GET | `/api/notebooks/{id}/export.zip` | Export notebook |
| POST | `/api/notebooks/import` | Import notebook (multipart, field `file`) |

> `requirements*.txt` files must contain ASCII characters only: pip on Windows reads them using the system code page, and accented characters break installation.
