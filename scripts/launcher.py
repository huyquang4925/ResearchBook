"""Trình khởi động ResearchBook (start.bat / dev.bat gọi file này).

Chỉ dùng thư viện chuẩn của Python, chạy được trước khi có venv.

  py -3 scripts/launcher.py            # chế độ thường: build frontend nếu cần, chạy 1 cổng
  py -3 scripts/launcher.py --dev      # chế độ phát triển: uvicorn --reload + vite dev
  Tuỳ chọn thêm: --no-browser  --rebuild  --setup-only

Bản cài bằng npm (lệnh rsbook, bin/rsbook.js): chạy với --home <thư mục dữ liệu> (mặc định ~/.researchbook).
Khi đó môi trường Python, .env, dữ liệu, model... đều nằm trong thư mục đó; giao diện dùng bản build sẵn
(frontend/dist); thư viện cài bằng uv (RESEARCHBOOK_UV) nếu có; cổng bận thì tự dùng cổng kế tiếp.

Nút "Tắt" / "Cập nhật" trên giao diện: máy chủ ghi "shutdown" / "restart" vào tệp lệnh
(RESEARCHBOOK_CONTROL) rồi tự tắt. Launcher dừng mọi tiến trình con rồi:
  shutdown -> thoát mã 0 (start.bat kết thúc, cửa sổ đóng);
  restart  -> thoát mã RESTART_CODE (75): start.bat chạy lại launcher, cài / build bản mới nếu cần.
  update   -> thoát mã UPDATE_CODE (76): (bản npm) rsbook cài bản mới từ npm rồi chạy lại.

Ngôn ngữ thông báo: biến RESEARCHBOOK_LANG (vi, en, fr, zh, es, de; rsbook truyền ngôn ngữ đang chọn), không có thì đọc
<thư mục dữ liệu>/.lang (bản npm), không có nữa thì theo ngôn ngữ của máy, không hỗ trợ thì tiếng Anh. Bản dịch: MESSAGES ở cuối tệp.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
IS_WIN = os.name == "nt"
DEV_PORT = 5173
RESTART_CODE = 75           # start.bat / dev.bat / rsbook: mã này = chạy lại launcher (nút "Cập nhật")
UPDATE_CODE = 76            # rsbook: cài bản mới từ npm rồi chạy lại
CONTROL_ACTIONS = ("shutdown", "restart", "update")
PORT_TRIES = 20             # bản npm: cổng bận thì thử thêm chừng này cổng kế tiếp

# Thư mục dữ liệu của bản cài npm (None = chạy từ thư mục mã nguồn). Đặt trong configure().
HOME: Path | None = None
VENV = BACKEND / ".venv"
VENV_PY = VENV / ("Scripts/python.exe" if IS_WIN else "bin/python")
ENV_PATH = BACKEND / ".env"
UV: str | None = None       # đường dẫn uv (cài thư viện nhanh hơn pip); rsbook truyền qua RESEARCHBOOK_UV

LANGS = ("vi", "en", "fr", "zh", "es", "de")
# rsbook (màn hình tương tác) đặt RESEARCHBOOK_TAGS=1: các dòng nó cần nhận ra được gắn nhãn [ResearchBook:venv] /
# [ResearchBook:error] / [ResearchBook:ready] để không phải so chữ (chữ đổi theo ngôn ngữ).
TAGS = os.environ.get("RESEARCHBOOK_TAGS") == "1"


def norm_lang(value: str | None) -> str | None:
    """Chuẩn hoá mã ngôn ngữ (en, en_US.UTF-8, zh-CN...) -> mã có hỗ trợ; None nếu không."""
    code = re.split(r"[-_.]", (value or "").strip().lower())[0]
    return code if code in LANGS else None


def system_lang() -> str:
    env = os.environ
    value = env.get("LC_ALL") or env.get("LC_MESSAGES") or env.get("LANG") or ""
    candidates = [value]
    if value and not re.match(r"(c|posix)([.@]|$)", value.strip(), re.I):
        candidates = [*env.get("LANGUAGE", "").split(":"), value]
    elif not value and IS_WIN:
        import ctypes
        import locale

        lang_id = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        candidates = [locale.windows_locale.get(lang_id, "")]
    return next((code for code in map(norm_lang, candidates) if code), "en")


LANG = norm_lang(os.environ.get("RESEARCHBOOK_LANG")) or system_lang()


def tr(vi: str, **values: object) -> str:
    """Dịch kiểu gettext như web / rsbook: câu tiếng Việt là khoá, thiếu bản dịch thì giữ tiếng Việt; thay {tên}."""
    entry = MESSAGES.get(vi) if LANG != "vi" else None
    text = (entry or {}).get(LANG) or vi.split("||")[0]
    return re.sub(r"\{(\w+)\}", lambda m: str(values[m.group(1)]) if m.group(1) in values else m.group(0), text)


def configure(home: str | None) -> None:
    global HOME, VENV, VENV_PY, ENV_PATH, UV, LANG
    if home:
        HOME = Path(home).expanduser().resolve()
        HOME.mkdir(parents=True, exist_ok=True)
        VENV = HOME / "venv"
        ENV_PATH = HOME / ".env"
        if not norm_lang(os.environ.get("RESEARCHBOOK_LANG")):
            try:
                LANG = norm_lang((HOME / ".lang").read_text(encoding="utf-8")) or LANG  # ngôn ngữ đã chọn ở rsbook
            except OSError:
                pass
    VENV_PY = VENV / ("Scripts/python.exe" if IS_WIN else "bin/python")
    uv = (os.environ.get("RESEARCHBOOK_UV") or "").strip()
    UV = uv if uv and Path(uv).is_file() else None

for stream in (sys.stdout, sys.stderr):
    try:
        stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except Exception:
        pass


def say(msg: str, tag: str | None = None) -> None:
    prefix = f"[ResearchBook:{tag}]" if tag and TAGS else "[ResearchBook]"
    print(f"{prefix} {msg}", flush=True)


def fail(msg: str) -> None:
    say(tr("LỖI: {msg}", msg=msg), "error")
    sys.exit(1)


def run(cmd: list[str], cwd: Path, what: str, tag: str | None = None) -> None:
    say(f"{what}...", tag)
    try:
        subprocess.run(cmd, cwd=cwd, check=True)
    except subprocess.CalledProcessError as exc:
        fail(tr("{what} thất bại (mã lỗi {code}).", what=what, code=exc.returncode))
    except FileNotFoundError:
        fail(tr("Không tìm thấy lệnh: {cmd}", cmd=cmd[0]))


def sha256_of(*files: Path) -> str:
    h = hashlib.sha256()
    for f in files:
        if f.is_file():
            h.update(f.read_bytes())
    return h.hexdigest()


def read_env() -> dict[str, str]:
    env: dict[str, str] = {}
    path = ENV_PATH
    if path.is_file():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    return env


# ---------------------------------------------------------------- backend


def ensure_env_file() -> None:
    env, example = ENV_PATH, BACKEND / ".env.example"
    if not env.exists() and example.exists():
        shutil.copyfile(example, env)
        if HOME is None:
            say(tr("Đã tạo backend/.env từ .env.example - hãy điền API key vào đó."))
        return
    if env.exists() and example.exists():
        add_missing_env_keys(env, example)


def add_missing_env_keys(env: Path, example: Path) -> None:
    """Bản mới có thêm cấu hình: chép các dòng còn thiếu (kèm chú thích) từ .env.example vào
    cuối .env. KHÔNG sửa hay xoá dòng nào bạn đã có (giữ nguyên key)."""
    have = set(read_env())
    current = env.read_text(encoding="utf-8-sig")
    lines = example.read_text(encoding="utf-8").splitlines()
    blocks: list[str] = []
    comments: list[str] = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("#") or not stripped:
            comments.append(line) if stripped.startswith("#") else comments.clear()
            continue
        key = stripped.split("=", 1)[0].strip()
        if key and key not in have:
            blocks.extend(comments + [line])
        comments = []
    if not blocks:
        return
    added = [b.split("=", 1)[0] for b in blocks if "=" in b and not b.lstrip().startswith("#")]
    sep = "" if current.endswith("\n") else "\n"
    with env.open("a", encoding="utf-8") as f:
        f.write(sep + "\n# ===== Thêm tự động khi cập nhật ResearchBook =====\n" + "\n".join(blocks) + "\n")
    say(tr("Đã thêm cấu hình mới vào {where}: {keys}", where=tr("tệp cấu hình") if HOME else "backend/.env",
           keys=", ".join(added)))


def ensure_venv() -> None:
    """Môi trường Python riêng + thư viện LÕI (requirements.txt). Phần nặng tuỳ chọn (bộ đọc hiểu chạy trên máy) cài
    ở Cài đặt → Bộ cài (backend/app/services/addons.py)."""
    if not VENV_PY.exists():
        if UV:
            run([UV, "venv", str(VENV), "--python", sys.executable, "--quiet"], ROOT, tr("Tạo môi trường Python"), "venv")
        else:
            run([sys.executable, "-m", "venv", str(VENV)], ROOT, tr("Tạo môi trường Python (.venv)"), "venv")
    req = BACKEND / "requirements.txt"
    marker = VENV / ".requirements.sha256"
    digest = sha256_of(req)
    if not marker.exists() or marker.read_text().strip() != digest:
        if UV:
            cmd = [UV, "pip", "install", "--python", str(VENV_PY), "-r", str(req)]
        else:
            cmd = [str(VENV_PY), "-m", "pip", "install", "--disable-pip-version-check", "-r", str(req)]
        run(cmd, BACKEND, tr("Cài thư viện Python"), "venv")
        marker.write_text(digest)


# ---------------------------------------------------------------- frontend


def find_npm() -> str | None:
    return shutil.which("npm.cmd" if IS_WIN else "npm") or shutil.which("npm")


def ensure_node_modules(npm: str) -> None:
    pkg, lock = FRONTEND / "package.json", FRONTEND / "package-lock.json"
    marker = FRONTEND / "node_modules" / ".researchbook-install.sha256"
    digest = sha256_of(pkg, lock)
    if not marker.exists() or marker.read_text().strip() != digest:
        cmd = [npm, "ci" if lock.exists() else "install", "--no-audit", "--no-fund"]
        run(cmd, FRONTEND, tr("Cài thư viện frontend (npm)"))
        marker.write_text(sha256_of(pkg, lock))


def _newest_mtime(paths: list[Path]) -> float:
    newest = 0.0
    for p in paths:
        if p.is_file():
            newest = max(newest, p.stat().st_mtime)
        elif p.is_dir():
            for f in p.rglob("*"):
                if f.is_file():
                    newest = max(newest, f.stat().st_mtime)
    return newest


def frontend_needs_build() -> bool:
    index = FRONTEND / "dist" / "index.html"
    if not index.exists():
        return True
    inputs = [FRONTEND / n for n in ("src", "public", "index.html", "package.json", "vite.config.ts")]
    inputs += list(FRONTEND.glob("tsconfig*.json"))
    return _newest_mtime(inputs) > index.stat().st_mtime


# ---------------------------------------------------------------- run


def write_run_info(port: int, url: str, control: Path) -> None:
    """Bản npm: ghi thông tin phiên đang chạy để `rsbook stop` / `rsbook status` ở cửa sổ khác tìm thấy."""
    if HOME is None:
        return
    info = {"pid": os.getpid(), "port": port, "url": url, "control": str(control)}
    try:
        (HOME / "run.json").write_text(json.dumps(info), encoding="utf-8")
    except OSError:
        pass


def clear_run_info() -> None:
    if HOME is not None:
        try:
            (HOME / "run.json").unlink()
        except OSError:
            pass


def port_free(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind((host, port))
            return True
        except OSError:
            return False


def read_control(path: Path) -> str | None:
    """Lệnh giao diện gửi cho launcher ("shutdown" | "restart"), None nếu chưa có / không hợp lệ."""
    try:
        value = path.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return value if value in CONTROL_ACTIONS else None

def stop_tree(p: subprocess.Popen) -> None:
    """Dừng tiến trình CÙNG các tiến trình con của nó (npm -> node vite, uvicorn --reload -> worker).
    Ctrl+C trong cửa sổ start.bat tự dừng cả nhóm, nhưng nút "Tắt" trên giao diện thì không."""
    if p.poll() is not None:
        return
    if IS_WIN:
        subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    else:
        p.terminate()

def open_when_ready(health_url: str, open_url: str, timeout: float = 60) -> None:
    def worker() -> None:
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                with urllib.request.urlopen(health_url, timeout=2) as r:
                    if r.status == 200:
                        say(tr("Sẵn sàng: {url}", url=open_url))
                        webbrowser.open(open_url)
                        return
            except Exception:
                time.sleep(0.5)

    threading.Thread(target=worker, daemon=True).start()


def child_failure_exit_code(codes: list[int | None], interrupted: bool = False) -> int:
    """Return a non-zero exit code when a child process crashed (0 for Ctrl+C/normal exit)."""
    if interrupted:
        return 0
    for code in codes:
        # 3221225786 = 0xC000013A: terminated by Ctrl+C on Windows; -2 = SIGINT on POSIX.
        if code not in (0, None, 3221225786, -2):
            return code if 1 <= code <= 255 else 1
    return 0


def main() -> None:
    ap = argparse.ArgumentParser(description=tr("Khởi động ResearchBook"))
    ap.add_argument("--dev", action="store_true", help=tr("chế độ phát triển (hot reload)"))
    ap.add_argument("--no-browser", action="store_true", help=tr("không tự mở trình duyệt"))
    ap.add_argument("--rebuild", action="store_true", help=tr("luôn build lại frontend"))
    ap.add_argument("--setup-only", action="store_true", help=tr("chỉ cài đặt/build rồi thoát"))
    ap.add_argument("--home", help=tr("thư mục dữ liệu (bản cài bằng npm)"))
    ap.add_argument("--restarted", action="store_true", help=argparse.SUPPRESS)  # chạy lại sau "Cập nhật"
    args = ap.parse_args()

    if sys.version_info < (3, 10):
        fail(tr("Cần Python 3.10 trở lên (đang dùng {version}).", version=sys.version.split()[0]))
    configure(args.home or os.environ.get("RESEARCHBOOK_HOME"))
    if HOME is not None and args.dev:
        fail(tr("Chế độ phát triển chỉ chạy từ thư mục mã nguồn (dev.bat)."))

    ensure_env_file()
    ensure_venv()

    npm = None if HOME is not None else find_npm()  # bản npm: luôn dùng giao diện build sẵn
    dist_ok = (FRONTEND / "dist" / "index.html").exists()
    if HOME is not None:
        if not dist_ok:
            fail(tr("Thiếu giao diện đã build (frontend/dist). Hãy cài lại: npm i -g researchbook"))
    elif npm:
        ensure_node_modules(npm)
        if not args.dev and (args.rebuild or frontend_needs_build()):
            run([npm, "run", "build"], FRONTEND, tr("Build giao diện (frontend)"))
    elif args.dev or not dist_ok:
        fail(tr("Không tìm thấy npm. Hãy cài Node.js (https://nodejs.org) rồi chạy lại."))
    else:
        say(tr("Không tìm thấy npm - dùng bản giao diện đã build sẵn."))

    if args.setup_only:
        say(tr("Cài đặt xong."))
        return

    # Giống backend (python-dotenv không ghi đè): biến môi trường của hệ thống được ưu tiên hơn .env.
    env = {**read_env(), **{k: v for k in ("HOST", "PORT") if (v := os.environ.get(k))}}
    host = env.get("HOST") or "127.0.0.1"
    port = int(env.get("PORT") or 8000)
    if args.restarted:
        # Bản cũ vừa tắt: đợi Windows trả lại cổng (tối đa 15 giây).
        deadline = time.time() + 15
        while not port_free(host, port) and time.time() < deadline:
            time.sleep(0.3)
    if not port_free(host, port) and HOME is not None:
        # Bản npm: dùng cổng trống kế tiếp (rsbook đã kiểm tra trước rằng ResearchBook chưa chạy ở cửa sổ khác).
        port = next((p for p in range(port + 1, port + PORT_TRIES + 1) if port_free(host, p)), port)
    if not port_free(host, port):
        fail(tr("Cổng {port} đang được dùng (có thể ResearchBook đang chạy ở cửa sổ khác). "
                "Đóng chương trình đó hoặc đổi PORT trong {where}.",
                port=port, where=tr("tệp cấu hình") if HOME else "backend/.env"))
    if args.dev and not port_free("127.0.0.1", DEV_PORT):
        fail(tr("Cổng {port} (Vite) đang được dùng.", port=DEV_PORT))

    # Tệp lệnh cho nút "Tắt" / "Cập nhật" trên giao diện (xem backend/app/services/system.py).
    fd, control_name = tempfile.mkstemp(prefix="researchbook-control-", suffix=".txt")
    os.close(fd)
    control = Path(control_name)
    child_env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8",
                 "RESEARCHBOOK_CONTROL": str(control),
                 "RESEARCHBOOK_MODE": "npm" if HOME is not None else ("dev" if args.dev else "start")}
    if HOME is not None:
        child_env["RESEARCHBOOK_HOME"] = str(HOME)
        child_env["PORT"] = str(port)
        child_env["PYTHONPYCACHEPREFIX"] = str(HOME / "pycache")  # không ghi gì vào thư mục chương trình
    backend_cmd = [str(VENV_PY), "-m", "app"] + (["--reload"] if args.dev else [])
    procs = [subprocess.Popen(backend_cmd, cwd=BACKEND, env=child_env)]
    if args.dev:
        procs.append(subprocess.Popen([npm, "run", "dev"], cwd=FRONTEND, env=child_env))  # type: ignore[list-item]

    browse_host = "127.0.0.1" if host in ("0.0.0.0", "::") else host
    api = f"http://{browse_host}:{port}"
    url = f"http://127.0.0.1:{DEV_PORT}" if args.dev else api
    say(tr("Đang khởi động tại {url}  (nhấn Ctrl+C để dừng)", url=url), "ready")
    write_run_info(port, url, control)
    # Sau "Cập nhật", tab cũ của trình duyệt tự tải lại khi bản mới chạy: không mở thêm tab.
    if not args.no_browser and not args.restarted:
        open_when_ready(f"{api}/api/health", url)

    action: str | None = None
    interrupted = False
    exited: list[int | None] = []
    try:
        while all(p.poll() is None for p in procs):
            action = read_control(control)
            if action:
                break
            time.sleep(0.5)
        action = action or read_control(control)
    except KeyboardInterrupt:
        interrupted = True
    finally:
        exited = [p.poll() for p in procs]
        if action == "shutdown":
            say(tr("Đã nhận lệnh tắt từ giao diện. Đang dừng..."))
        elif action == "restart":
            say(tr("Đang tắt bản cũ để cập nhật..."))
        else:
            say(tr("Đang dừng..."))
        if action:
            # Máy chủ đang tự tắt êm (đóng kết nối, dừng xử lý nền): cho nó vài giây.
            for p in procs:
                try:
                    p.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    pass
        for p in procs:
            if p.poll() is None:
                if action:
                    stop_tree(p)
                else:
                    p.terminate()
        for p in procs:
            try:
                p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                p.kill()
        try:
            control.unlink()
        except OSError:
            pass
        clear_run_info()
    codes = [p.returncode for p in procs]
    if action == "restart":
        say(tr("Đang khởi động bản mới..."))
        sys.exit(RESTART_CODE)
    if action == "update":
        say(tr("Đang tải bản mới..."))
        sys.exit(UPDATE_CODE)
    if action == "shutdown":
        say(tr("Đã tắt ResearchBook. Hẹn gặp lại!"))
        return
    fail_code = child_failure_exit_code(exited, interrupted=interrupted)
    if fail_code != 0:
        say(tr("Một tiến trình đã thoát với mã lỗi {codes}.", codes=codes))
        sys.exit(fail_code)


# Bản dịch thông báo của launcher: { "câu tiếng Việt": { en, fr, zh, es, de } } - văn phong theo docs/i18n.md.
# Thêm câu mới: viết tr("câu tiếng Việt") rồi thêm một mục ở đây (thiếu thì hiện tiếng Việt, không hỏng).
MESSAGES: dict[str, dict[str, str]] = {
    "LỖI: {msg}": {
        "en": "ERROR: {msg}",
        "fr": "ERREUR : {msg}",
        "zh": "错误：{msg}",
        "es": "ERROR: {msg}",
        "de": "FEHLER: {msg}",
    },
    "{what} thất bại (mã lỗi {code}).": {
        "en": "{what} failed (exit code {code}).",
        "fr": "Échec de l'étape « {what} » (code {code}).",
        "zh": "{what}失败（错误码 {code}）。",
        "es": "Error en el paso «{what}» (código {code}).",
        "de": "{what} fehlgeschlagen (Fehlercode {code}).",
    },
    "Không tìm thấy lệnh: {cmd}": {
        "en": "Command not found: {cmd}",
        "fr": "Commande introuvable : {cmd}",
        "zh": "找不到命令：{cmd}",
        "es": "No se encontró el comando: {cmd}",
        "de": "Befehl nicht gefunden: {cmd}",
    },
    "Đã tạo backend/.env từ .env.example - hãy điền API key vào đó.": {
        "en": "Created backend/.env from .env.example - add your API keys there.",
        "fr": "backend/.env a été créé à partir de .env.example : ajoutez-y vos clés API.",
        "zh": "已根据 .env.example 创建 backend/.env，请在其中填写 API 密钥。",
        "es": "Se creó backend/.env a partir de .env.example: añade ahí tus claves API.",
        "de": "backend/.env wurde aus .env.example erstellt - trage dort deine API-Schlüssel ein.",
    },
    "Đã thêm cấu hình mới vào {where}: {keys}": {
        "en": "Added new settings to {where}: {keys}",
        "fr": "Nouveaux réglages ajoutés ({where}) : {keys}",
        "zh": "已添加新配置（{where}）：{keys}",
        "es": "Se añadieron ajustes nuevos ({where}): {keys}",
        "de": "Neue Einstellungen hinzugefügt ({where}): {keys}",
    },
    "tệp cấu hình": {"en": "the config file", "fr": "fichier de configuration", "zh": "配置文件",
                     "es": "archivo de configuración", "de": "Konfigurationsdatei"},
    "Tạo môi trường Python": {
        "en": "Creating the Python environment",
        "fr": "Création de l'environnement Python",
        "zh": "创建 Python 环境",
        "es": "Creando el entorno de Python",
        "de": "Erstellung der Python-Umgebung",
    },
    "Tạo môi trường Python (.venv)": {
        "en": "Creating the Python environment (.venv)",
        "fr": "Création de l'environnement Python (.venv)",
        "zh": "创建 Python 环境（.venv）",
        "es": "Creando el entorno de Python (.venv)",
        "de": "Erstellung der Python-Umgebung (.venv)",
    },
    "Cài thư viện Python": {
        "en": "Installing Python libraries",
        "fr": "Installation des bibliothèques Python",
        "zh": "安装 Python 依赖库",
        "es": "Instalando las bibliotecas de Python",
        "de": "Installation der Python-Bibliotheken",
    },
    "Cài thư viện frontend (npm)": {
        "en": "Installing frontend libraries (npm)",
        "fr": "Installation des bibliothèques du frontend (npm)",
        "zh": "安装前端依赖库（npm）",
        "es": "Instalando las bibliotecas del frontend (npm)",
        "de": "Installation der Frontend-Bibliotheken (npm)",
    },
    "Build giao diện (frontend)": {
        "en": "Building the interface (frontend)",
        "fr": "Compilation de l'interface (frontend)",
        "zh": "构建界面（frontend）",
        "es": "Compilando la interfaz (frontend)",
        "de": "Build der Oberfläche (Frontend)",
    },
    "Sẵn sàng: {url}": {
        "en": "Ready: {url}",
        "fr": "Prêt : {url}",
        "zh": "已就绪：{url}",
        "es": "Listo: {url}",
        "de": "Bereit: {url}",
    },
    "Khởi động ResearchBook": {
        "en": "Start ResearchBook", "fr": "Lancer ResearchBook", "zh": "启动 ResearchBook", "es": "Iniciar ResearchBook",
        "de": "ResearchBook starten",
    },
    "chế độ phát triển (hot reload)": {
        "en": "development mode (hot reload)",
        "fr": "mode développement (rechargement à chaud)",
        "zh": "开发模式（热重载）",
        "es": "modo de desarrollo (recarga en caliente)",
        "de": "Entwicklungsmodus (Hot Reload)",
    },
    "không tự mở trình duyệt": {
        "en": "don't open the browser",
        "fr": "ne pas ouvrir le navigateur",
        "zh": "不自动打开浏览器",
        "es": "no abrir el navegador",
        "de": "Browser nicht automatisch öffnen",
    },
    "luôn build lại frontend": {
        "en": "always rebuild the frontend",
        "fr": "toujours recompiler le frontend",
        "zh": "始终重新构建前端",
        "es": "recompilar siempre el frontend",
        "de": "Frontend immer neu bauen",
    },
    "chỉ cài đặt/build rồi thoát": {
        "en": "only install/build, then exit",
        "fr": "installer/compiler uniquement, puis quitter",
        "zh": "只安装/构建，然后退出",
        "es": "solo instalar/compilar y salir",
        "de": "nur installieren/bauen, dann beenden",
    },
    "thư mục dữ liệu (bản cài bằng npm)": {
        "en": "data folder (npm install)",
        "fr": "dossier de données (installation npm)",
        "zh": "数据文件夹（npm 安装版）",
        "es": "carpeta de datos (instalación con npm)",
        "de": "Datenordner (npm-Installation)",
    },
    "Cần Python 3.10 trở lên (đang dùng {version}).": {
        "en": "Python 3.10 or later is required (you have {version}).",
        "fr": "Python 3.10 ou une version plus récente est requis (version actuelle : {version}).",
        "zh": "需要 Python 3.10 或更高版本（当前为 {version}）。",
        "es": "Se necesita Python 3.10 o posterior (tienes {version}).",
        "de": "Python 3.10 oder neuer wird benötigt (du hast {version}).",
    },
    "Chế độ phát triển chỉ chạy từ thư mục mã nguồn (dev.bat).": {
        "en": "Development mode only runs from the source folder (dev.bat).",
        "fr": "Le mode développement ne fonctionne que depuis le dossier source (dev.bat).",
        "zh": "开发模式只能在源代码文件夹中运行（dev.bat）。",
        "es": "El modo de desarrollo solo funciona desde la carpeta del código fuente (dev.bat).",
        "de": "Der Entwicklungsmodus läuft nur aus dem Quellcode-Ordner (dev.bat).",
    },
    "Thiếu giao diện đã build (frontend/dist). Hãy cài lại: npm i -g researchbook": {
        "en": "The built interface is missing (frontend/dist). Please reinstall: npm i -g researchbook",
        "fr": "L'interface compilée est introuvable (frontend/dist). Réinstallez : npm i -g researchbook",
        "zh": "缺少已构建的界面（frontend/dist）。请重新安装：npm i -g researchbook",
        "es": "Falta la interfaz compilada (frontend/dist). Vuelve a instalar: npm i -g researchbook",
        "de": "Die gebaute Oberfläche fehlt (frontend/dist). Installiere neu: npm i -g researchbook",
    },
    "Không tìm thấy npm. Hãy cài Node.js (https://nodejs.org) rồi chạy lại.": {
        "en": "npm wasn't found. Install Node.js (https://nodejs.org), then run this again.",
        "fr": "npm est introuvable. Installez Node.js (https://nodejs.org), puis relancez.",
        "zh": "找不到 npm。请安装 Node.js（https://nodejs.org）后重新运行。",
        "es": "No se encontró npm. Instala Node.js (https://nodejs.org) y vuelve a ejecutarlo.",
        "de": "npm wurde nicht gefunden. Installiere Node.js (https://nodejs.org) und starte dann erneut.",
    },
    "Không tìm thấy npm - dùng bản giao diện đã build sẵn.": {
        "en": "npm wasn't found - using the prebuilt interface.",
        "fr": "npm est introuvable : utilisation de l'interface déjà compilée.",
        "zh": "找不到 npm，将使用预先构建好的界面。",
        "es": "No se encontró npm: se usará la interfaz ya compilada.",
        "de": "npm wurde nicht gefunden - die vorgefertigte Oberfläche wird verwendet.",
    },
    "Cài đặt xong.": {"en": "Setup complete.", "fr": "Installation terminée.", "zh": "安装完成。",
                      "es": "Instalación completada.", "de": "Einrichtung abgeschlossen."},
    "Cổng {port} đang được dùng (có thể ResearchBook đang chạy ở cửa sổ khác). "
    "Đóng chương trình đó hoặc đổi PORT trong {where}.": {
        "en": "Port {port} is in use (ResearchBook may be running in another window). "
              "Close that program or change PORT in {where}.",
        "fr": "Le port {port} est déjà utilisé (ResearchBook est peut-être ouvert dans une autre fenêtre). "
              "Fermez ce programme ou changez PORT ({where}).",
        "zh": "端口 {port} 已被占用（ResearchBook 可能正在另一个窗口中运行）。请关闭该程序，或修改 PORT（{where}）。",
        "es": "El puerto {port} está en uso (puede que ResearchBook se esté ejecutando en otra ventana). "
              "Cierra ese programa o cambia PORT ({where}).",
        "de": "Port {port} wird bereits verwendet (ResearchBook läuft vielleicht in einem anderen Fenster). "
              "Schließe dieses Programm oder ändere PORT ({where}).",
    },
    "Cổng {port} (Vite) đang được dùng.": {
        "en": "Port {port} (Vite) is in use.",
        "fr": "Le port {port} (Vite) est déjà utilisé.",
        "zh": "端口 {port}（Vite）已被占用。",
        "es": "El puerto {port} (Vite) está en uso.",
        "de": "Port {port} (Vite) wird bereits verwendet.",
    },
    "Đang khởi động tại {url}  (nhấn Ctrl+C để dừng)": {
        "en": "Starting at {url}  (press Ctrl+C to stop)",
        "fr": "Démarrage sur {url}  (Ctrl+C pour arrêter)",
        "zh": "正在启动：{url}  （按 Ctrl+C 停止）",
        "es": "Iniciando en {url}  (pulsa Ctrl+C para detener)",
        "de": "Wird gestartet unter {url}  (Ctrl+C zum Beenden)",
    },
    "Đã nhận lệnh tắt từ giao diện. Đang dừng...": {
        "en": "Shutdown requested from the interface. Stopping...",
        "fr": "Arrêt demandé depuis l'interface. Arrêt en cours...",
        "zh": "已收到界面发出的关闭指令。正在停止...",
        "es": "Se ha pedido el apagado desde la interfaz. Deteniendo...",
        "de": "Beenden über die Oberfläche angefordert. Wird beendet...",
    },
    "Đang tắt bản cũ để cập nhật...": {
        "en": "Shutting down the old version to update...",
        "fr": "Arrêt de l'ancienne version pour la mise à jour...",
        "zh": "正在关闭旧版本以便更新...",
        "es": "Cerrando la versión anterior para actualizar...",
        "de": "Alte Version wird für das Update beendet...",
    },
    "Đang dừng...": {
        "en": "Stopping...",
        "fr": "Arrêt en cours...",
        "zh": "正在停止...",
        "es": "Deteniendo...",
        "de": "Wird beendet...",
    },
    "Đang khởi động bản mới...": {
        "en": "Starting the new version...",
        "fr": "Démarrage de la nouvelle version...",
        "zh": "正在启动新版本...",
        "es": "Iniciando la nueva versión...",
        "de": "Neue Version wird gestartet...",
    },
    "Đang tải bản mới...": {
        "en": "Downloading the new version...",
        "fr": "Téléchargement de la nouvelle version...",
        "zh": "正在下载新版本...",
        "es": "Descargando la nueva versión...",
        "de": "Neue Version wird heruntergeladen...",
    },
    "Đã tắt ResearchBook. Hẹn gặp lại!": {
        "en": "ResearchBook is off. See you soon!",
        "fr": "ResearchBook est arrêté. À bientôt !",
        "zh": "ResearchBook 已关闭。再见！",
        "es": "ResearchBook se ha apagado. ¡Hasta pronto!",
        "de": "ResearchBook wurde beendet. Bis bald!",
    },
    "Một tiến trình đã thoát với mã lỗi {codes}.": {
        "en": "A process exited with error code {codes}.",
        "fr": "Un processus s'est terminé avec le code d'erreur {codes}.",
        "zh": "有进程以错误码 {codes} 退出。",
        "es": "Un proceso terminó con el código de error {codes}.",
        "de": "Ein Prozess wurde mit Fehlercode {codes} beendet.",
    },
}


def _stop_on_sigterm() -> None:
    """Mac / Linux: rsbook dừng launcher bằng SIGTERM. Mặc định Python thoát ngay, bỏ lại máy chủ con đang chạy (giữ
    cổng); đổi thành như Ctrl+C để khối finally dừng êm cả máy chủ."""
    import signal

    def handler(signum, frame):  # noqa: ARG001
        raise KeyboardInterrupt

    if not IS_WIN:
        signal.signal(signal.SIGTERM, handler)


if __name__ == "__main__":
    _stop_on_sigterm()
    main()
