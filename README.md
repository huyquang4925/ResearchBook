<div align="center">
  <img src="./docs/huong-dan-cai-dat/img/notebook.jpg" alt="ResearchBook: answers with clickable citations, sources and Studio side by side" width="820"/>

  # ResearchBook - Local NotebookLM Alternative

  **Chat with your PDFs, Word files, slides and web pages. Every answer cites the exact passage, so you can check it in one click.**

  **Runs on your computer (Windows, macOS, Linux), works with your own Gemini, OpenAI, Claude or DeepSeek key, and plugs into Claude Code, Codex and Antigravity through MCP.**

  [![npm](https://img.shields.io/npm/v/researchbook?color=CA7A5E&label=npm)](https://www.npmjs.com/package/researchbook)
  [![Downloads](https://img.shields.io/npm/dm/researchbook?color=CA7A5E&label=downloads)](https://www.npmjs.com/package/researchbook)
  [![GHCR](https://img.shields.io/badge/GHCR-researchbook-blue?logo=github)](https://github.com/researchbook-team/ResearchBook/pkgs/container/researchbook)
  [![MCP](https://img.shields.io/badge/MCP-Claude%20%C2%B7%20Codex%20%C2%B7%20Antigravity-8A2BE2)](#-use-with-ai-assistants-mcp)
  [![ResearchBook MCP server](https://glama.ai/mcp/servers/researchbook-team/ResearchBook/badges/score.svg)](https://glama.ai/mcp/servers/researchbook-team/ResearchBook)
  [![License: MIT](https://img.shields.io/badge/license-MIT-green)](https://github.com/researchbook-team/ResearchBook/blob/main/LICENSE)

  [🚀 Quick Start](#-quick-start) • [💡 Features](#-key-features) • [🤖 MCP](#-use-with-ai-assistants-mcp) • [🐳 Docker](#-docker) • [❓ FAQ](#-faq)

  [🇻🇳 Tiếng Việt](./i18n/README.vi.md) • [🇫🇷 Français](./i18n/README.fr.md) • [🇨🇳 简体中文](./i18n/README.zh-CN.md) • [🇪🇸 Español](./i18n/README.es.md) • [🇩🇪 Deutsch](./i18n/README.de.md)
</div>

---

## 🤔 Why ResearchBook?

**Reading with AI usually means trading away control:**

- ❌ Your documents live in someone else's cloud
- ❌ Answers sound confident, but you cannot see where they came from
- ❌ One AI vendor, one subscription, one price
- ❌ Scanned PDFs, slides and spreadsheets are hard to search
- ❌ Your coding assistant cannot read the papers sitting in your notes

**ResearchBook fixes that:**

- ✅ **Local first** - notebooks, notes and keys stay in one folder on your computer. No account.
- ✅ **Clickable citations** - every point gets a `[1]`; click it to open the exact passage and page.
- ✅ **Bring your own AI** - Gemini (free tier), OpenAI, Claude, DeepSeek, Grok, Mistral, Qwen and 10+ more, plus any OpenAI / Anthropic compatible gateway. Daily and monthly spend limits included.
- ✅ **Real documents** - PDF (scanned too, via OCR), Word, PowerPoint, Excel, EPUB, OpenDocument (ODT/ODS/ODP), HTML, images, Markdown, pasted text, web pages, YouTube videos, audio and video files.
- ✅ **Studio** - summaries, FAQs, study guides, detailed reports, PowerPoint presentations, quizzes, mind maps, flashcards, audio overviews and your own prompt templates.
- ✅ **MCP server** - Claude Code, Codex, Antigravity, Cursor and VS Code can search and cite your notebooks.

---

## 🔄 How It Works

```
┌──────────────────────────┐        ┌──────────────────────────────────────┐
│  Your sources            │        │  ResearchBook (on your computer)     │
│  PDF · Office · EPUB     │ ─────► │  • extract text (+ OCR for scans)    │
│  images · web · YouTube  │        │  • split into passages, keep pages   │
└──────────────────────────┘        │  • keyword search (BM25)             │
                                    │  • semantic search (on-device        │
┌──────────────────────────┐        │    model or an embedding API)        │
│  Claude Code · Codex     │ ◄────► │  • MCP server (rsbook mcp)           │
│  Antigravity · Cursor    │  MCP   └───────────────┬──────────────────────┘
└──────────────────────────┘                        │ question + relevant passages
                                                    ▼
                                    ┌──────────────────────────────────────┐
                                    │  AI provider you choose (your key)   │
                                    │  Gemini · OpenAI · Claude · DeepSeek │
                                    └───────────────┬──────────────────────┘
                                                    ▼
                                    Answer with [1] [2] citations → click to verify
```

---

## ⚡ Quick Start

**1. Install** - needs [Node.js](https://nodejs.org) 18+ (LTS). Python is downloaded automatically.

```bash
npm i -g researchbook
rsbook
```

On Windows, run these in **Command Prompt** (`cmd`). The first run takes from a few seconds to a few minutes, then ResearchBook opens in your browser at `http://127.0.0.1:8000`. Prefer containers? See [Docker](#-docker).

**2. Connect an AI provider** - **Settings** (gear icon) → **AI & API keys** → pick a provider → **Get a key** → paste → **Save key**. Google Gemini has a free tier and is the easiest start.

**3. Create a notebook, add sources, ask** - press `N` for a new notebook, `A` to add sources (or drag and drop files), then ask:

> *"How did each study select participants? Cite the methods section of each paper."*

Click `[1]`, `[2]` in the answer to read the original passages. The interface is in English, Tiếng Việt, Français, 简体中文, Español and Deutsch (flag button in the top bar).

---

## 💡 Key Features

### 💬 Answers you can verify

- Numbered citations `[n]` for every point; hover to preview, click to open the passage in its source.
- Ask by chapter, section or article (*"what does chapter 3 say?"*, *"Article 5"*) and the AI reads that whole part.
- Answer style (default, study coach, or your own instructions) and length (short / medium / long / adaptive).
- Answer language per notebook: follow the question, or always English / Vietnamese / French / Chinese / Spanish / German. Ask in one language about documents in another; the question is translated to find the right passages.
- Several chats per notebook, follow-up suggestions, save any answer as a note, retry with a different model in one click.
- Diagrams (Mermaid) are drawn right in answers and notes.

### 🔎 Keyword + semantic search (RAG)

- Passages are found before anything is sent to the AI: keyword search (BM25) handles accents, typos, plurals and abbreviations in English, French, Spanish, German, Chinese and Vietnamese.
- Semantic search finds the right passage even when the words differ. Run it free and offline with the on-device reader: [Basic](https://www.npmjs.com/package/researchbook-e5-vien) (English, Vietnamese, French) or [Advanced](https://www.npmjs.com/package/researchbook-e5-multi) (adds Chinese, Spanish, German, Japanese, Korean, Russian…; recommended for Chinese, Spanish or German documents), or use Gemini, OpenAI, Voyage AI, Cohere or Jina AI embeddings.
- More on-device models: BGE-M3 (best quality, 100+ languages) and Granite 97M (light), plus an optional on-device reranker (BGE Reranker v2 M3). Each is a separate add-on in **Settings → Add-ons**: nothing is downloaded until you install it, and each can be removed to free disk space.
- Small notebooks are sent whole; large ones switch to search automatically.
- **Search all notebooks** at once, or **Ask AI across notebooks**: it plans a few searches and writes one cited answer from all of them (password-protected notebooks are skipped).

### 🎓 Studio

Turn sources into summaries, FAQs, study guides, quizzes, mind maps, flashcards and audio overviews (podcast-style, two hosts or one narrator), plus:

- **Report** - a detailed report with a proper title, sections and citations, written to your request.
- **Presentation** - slides made to your request, previewed in the app and downloaded as a PowerPoint `.pptx` file (speaker notes and a sources slide included).
- **Prompt templates** - pick a built-in one (paper analysis, critique, glossary…) or write your own, run it on a single source, or let it run automatically on every new source.

Every task asks for your request first and lets you untick sources for that run only, so the AI reads just what you need (and spends fewer tokens). Outputs are saved as notes and download as `.md`, `.txt` or `.docx`.

### 🎬 YouTube, audio and video

Paste a YouTube link to import its captions with timestamps (no API key needed). Audio (MP3, M4A, WAV…) and video (MP4, MOV, WebM) files are transcribed with timestamps by Google Gemini (needs a Gemini key). Adding a file or link that is already in the notebook asks first.

### 💰 Cost control

Pay providers directly for what you use. Daily and monthly limits (USD, or tokens for custom gateways), a cost dashboard, accurate token counting and prompt caching keep the bill predictable.

### 🗂️ Organise and protect

Pin notebooks, icons and descriptions, source folders, enable / disable sources, password-protected notebooks, export / import notebooks as `.zip`, one-click backups (automatic before every update), light / dark theme, six fonts (including Times New Roman and Arial), keyboard shortcuts (`?`). Open notebooks from your phone on the same Wi-Fi (encrypted, password protected).

---

## 🌐 Supported AI Providers

Google Gemini · OpenAI · Anthropic (Claude) · DeepSeek · xAI (Grok) · Mistral · Qwen · Z.ai (GLM) · Kimi · MiniMax · Meta · Microsoft AI · Cohere · Groq · OpenRouter · Perplexity · Command Code · Cerebras · NVIDIA · Together AI, and any **OpenAI compatible** or **Anthropic compatible** gateway (including local models). One provider is enough; each notebook picks its own model.

---

## 🤖 Use with AI Assistants (MCP)

ResearchBook ships a local **MCP** (Model Context Protocol) server. Claude Code, Claude Desktop, OpenAI Codex, Google Antigravity, Cursor, VS Code and Gemini CLI can list your notebooks, search passages with page numbers, read sources, add files, save notes and run Studio. If ResearchBook is not open, it starts in the background.

**Fastest setup** - let `rsbook` add itself to your app's MCP config (other servers are kept, a `.researchbook.bak` backup is made), or print a ready-to-paste config:

```bash
rsbook mcp install claude-desktop   # or: claude-code, codex, antigravity, cursor, vscode, gemini
rsbook mcp config                   # print the config for every app
rsbook mcp config codex             # just one
```

Manual config (`mcpServers`):

```json
{
  "mcpServers": {
    "researchbook": { "command": "rsbook", "args": ["mcp"] }
  }
}
```

On Windows use `"command": "cmd", "args": ["/c", "rsbook", "mcp"]`. For Codex (`~/.codex/config.toml`) add a `[mcp_servers.researchbook]` table with the same `command` / `args` and `tool_timeout_sec = 300`.

| Tool | What it does | Cost |
|---|---|---|
| `search_notebook` | Find passages in one notebook or **all notebooks**, fully on your computer | Free |
| `list_notebooks`, `list_sources`, `read_source`, `get_chunk`, `list_notes`, `read_note`, `list_models`, `list_templates`, `list_chat_sessions`, `read_chat`, `server_info` | Browse notebooks, read sources page by page, read notes and past conversations | Free |
| `add_file_source`, `add_url_source`, `add_text_source`, `wait_sources` | Add local files, web pages or text and wait until they are indexed (flags scans with no readable text) | Free* |
| `create_notebook`, `create_note`, `update_notebook`, `update_source`, `update_note` | Create and rename notebooks, turn sources on/off, write and edit Markdown notes | Free |
| `delete_notebook`, `delete_source`, `delete_note` | Delete, only after a preview and a second call with the id and `confirm=true` | Free |
| `ask_notebook` | ResearchBook's own AI answers with citations; continue a conversation or start a new one | **Paid** |
| `ask_all_notebooks` | One cited answer from every notebook at once | **Paid** |
| `create_studio_note` | Studio summaries, FAQs, quizzes, mind maps, flashcards, reports, presentations or your own prompt templates, on all or selected sources | **Paid** |
| `task_status`, `cancel_task` | Follow or stop work started with `background=true` | Free |

\* Scanned PDFs and images use your AI key for OCR. Paid tools respect your spend limits and stop when the assistant cancels. Long answers and Studio runs can use `background=true` so the assistant does not time out.

Notebooks can be named by id or title, with or without accents (`lich su` finds `Lịch sử`). Errors come with a code such as `NOT_FOUND`, `LOCKED` or `BUDGET` and say whether retrying can help.

**Prompts**: `research_question`, `summarize_notebook`, `literature_review` (in Claude Code: `/mcp__researchbook__research_question`).

- Password-protected notebooks are never available over MCP.
- Read-only mode (hides tools that add, edit, delete or cost money): set `RESEARCHBOOK_MCP_READONLY=1` in the server's `env`.
- `add_file_source` only reads from Documents, Downloads, Desktop and OneDrive (never hidden folders such as `.ssh`), up to 10 files of 50 MB. Allow other folders with `RESEARCHBOOK_MCP_FILE_DIRS` (separated by `;` on Windows, `:` elsewhere).

---

## 🐳 Docker

Images for `linux/amd64` and `linux/arm64` are published to GitHub Container Registry:

```bash
docker run -d --name researchbook --restart unless-stopped \
  -p 127.0.0.1:8000:8000 -v researchbook-data:/data \
  ghcr.io/researchbook-team/researchbook:latest
```

Open `http://127.0.0.1:8000`. Everything (notebooks, notes, API keys, backups, on-device models) lives in the `/data` volume. Or use the [`docker-compose.yml`](./docker-compose.yml) in this repository: `docker compose up -d`.

- **Update**: `docker pull ghcr.io/researchbook-team/researchbook:latest`, then recreate the container (data stays in the volume). Pin a version with a tag such as `:1.9.7`.
- **Security**: there is no login on the main port. Keep the `127.0.0.1:` prefix so only this computer can reach it. Requests whose `Host` is not `localhost` / `127.0.0.1` are rejected unless listed in `ALLOWED_HOSTS`.
- The container runs as a non-root user. Phone access and the `rsbook` command are features of the desktop install.

---

## ⌨️ The `rsbook` Command

| Command | What it does |
|---|---|
| `rsbook` | Start ResearchBook and open the browser (menu: open browser, logs, bug report, language, quit) |
| `rsbook stop` | Stop ResearchBook |
| `rsbook status` | Running or not, version, disk usage, update available |
| `rsbook update` | Update to the latest version (or click **Install update** in the app) |
| `rsbook lang en` | Terminal language: `en`, `vi`, `fr`, `zh`, `es`, `de` |
| `rsbook mcp config` | Ready-to-paste MCP config for AI assistants |
| `rsbook mcp install cursor` | Add ResearchBook to an AI app's MCP config for you |
| `rsbook report` | Create a bug report file (no documents, no API keys) |
| `rsbook uninstall` | Delete ResearchBook's data and uninstall (asks for confirmation) |
| `rsbook --port 8080` | Use another port |

---

## 🔒 Data & Privacy

- Everything lives in `~/.researchbook` (`%USERPROFILE%\.researchbook` on Windows). Updates keep your data; `rsbook uninstall` only removes what ResearchBook created.
- **Stored locally, processed where you choose.** When you use a cloud AI provider, ResearchBook sends your key and only what the task needs: the question and relevant passages for chat and Studio, scanned pages for OCR, passage text for embedding APIs. The on-device reader keeps search fully local.
- API keys are never shown back in full; a saved key for a custom gateway is only ever sent to the address it was saved for.
- Notebook passwords protect access in the app; they do not encrypt files. Backups contain protected notebooks too, so store them carefully.
- The app listens on `127.0.0.1` only. Web pages as sources must be public Internet addresses unless allowed in `URL_ALLOW_HOSTS`.
- No account, no ads, no telemetry. Besides your AI provider, ResearchBook only goes online to download Python on first run, check for updates, download the add-ons and on-device models you install, and fetch the web pages and YouTube captions you add. Audio and video files you add are uploaded to Gemini for transcription.

---

## ❓ FAQ

**Is it free?** ResearchBook is free and open source (MIT). You pay your AI provider for usage, or use Gemini's free tier; on-device search is free.

**How is it different from NotebookLM?** Your notebooks stay on your computer, you choose the AI provider and model, citations open the exact passage, and coding assistants can use your notebooks over MCP.

**Does it work offline?** Reading, organising and on-device search work offline. Answers and Studio need the AI provider you configured (or a local model behind an OpenAI compatible gateway).

**Which languages?** The interface supports English, Vietnamese, French, Chinese, Spanish and German. It follows your browser language (the terminal follows your system language) and falls back to English; you can change it at any time. AI answers in all six (or in the language of your question); the Advanced reader searches documents in many more languages.

**Can my assistant read password-protected notebooks?** No. Those notebooks are only available in the web app.

---

## 🐛 Troubleshooting

| Problem | Fix |
|---|---|
| PowerShell says `running scripts is disabled` | Use **Command Prompt** (`cmd`) instead |
| `'npm'` or `'rsbook' is not recognized` | Close the terminal and open a new one |
| No model to choose from | **Settings → AI & API keys**, paste a key |
| "Invalid API key" / "Quota exceeded" | Re-enter the key, check your balance, or **Try another model** |
| Scanned PDF / image has no text | Needs a Gemini, Claude or OpenAI key; then **Reprocess** from the source's ⋮ menu |
| A web page cannot be fetched | The site blocks automated tools or needs a login: copy the text and use **Paste text** |
| Anything else | **Settings → About → Create bug report** (or `rsbook report`) and attach it to an [issue](https://github.com/researchbook-team/ResearchBook/issues) |

---

## 🛠️ Tech Stack

FastAPI + Uvicorn · SQLite (WAL, FTS5) · React 19 + Vite + TypeScript + Tailwind · ONNX Runtime (multilingual-e5-small, BGE-M3, Granite 97M, BGE Reranker v2 M3) · httpx (no vendor SDKs) · Node.js CLI and MCP server (no dependencies).

Developer docs (run from source, configuration, security, tests, releases): [docs/development.md](https://github.com/researchbook-team/ResearchBook/blob/main/docs/development.md) (Vietnamese) · [English developer guide](./docs/development.en.md) · translations: [docs/i18n.md](https://github.com/researchbook-team/ResearchBook/blob/main/docs/i18n.md).

---

## 🤝 Contributing

Bug reports, translations, docs and code are all welcome. Start with [CONTRIBUTING.md](https://github.com/researchbook-team/ResearchBook/blob/main/CONTRIBUTING.md) and the [good first issues](https://github.com/researchbook-team/ResearchBook/labels/good%20first%20issue); ask questions in [Discussions](https://github.com/researchbook-team/ResearchBook/discussions). Please report security problems privately as described in [SECURITY.md](https://github.com/researchbook-team/ResearchBook/blob/main/SECURITY.md).

---

## 📬 Contact

- Website: [huyrsbook.dev](https://huyrsbook.dev/)
- Email: [khongcobiet1049@gmail.com](mailto:khongcobiet1049@gmail.com)
- Discord: [discord.com/invite/8KA7KvGEp](https://discord.com/invite/8KA7KvGEp)
- GitHub: [researchbook-team/ResearchBook](https://github.com/researchbook-team/ResearchBook)
- npm: [researchbook](https://www.npmjs.com/package/researchbook)

---

## 📄 License

[MIT](https://github.com/researchbook-team/ResearchBook/blob/main/LICENSE) - free to use, copy, modify and distribute, including commercially, as long as the copyright notice and license are kept.
