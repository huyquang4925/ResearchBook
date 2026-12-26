import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type CSSProperties,
  type PointerEvent as ReactPointerEvent,
} from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, FileText, LockKeyhole, MessageSquare, NotebookPen, Sparkles, Upload } from "lucide-react";
import { ApiError, api } from "../api/client";
import { keys, useNotebook, useSources, useUpdateNotebook } from "../api/hooks";
import type { Citation } from "../api/types";
import ChatPanel from "../components/chat/ChatPanel";
import { PanelToggleButton, toast } from "../components/common/ui";
import { ErrorState, Spinner } from "../components/common/Status";
import { NotebookMenu } from "../components/common/NotebookMenu";
import { SettingsLink } from "../components/common/SettingsLink";
import { TitleEditor } from "../components/common/TitleEditor";
import { UnlockScreen } from "../components/notebook/UnlockScreen";
import { LOCKED_EVENT } from "../lib/unlock";
import { EV_ADD_SOURCE, EV_FOCUS_CHAT, EV_FOCUS_SOURCE_SEARCH, EV_TOGGLE_PANEL } from "../lib/shortcuts";
import { keepNewFiles, uploadSourceFiles } from "../components/sources/AddSourceDialog";
import SourcesPanel from "../components/sources/SourcesPanel";
import type { Highlight } from "../components/sources/SourceViewer";
import StudioPanel from "../components/studio/StudioPanel";
import { N, t } from "../i18n";
import { UNTITLED_NOTEBOOK, nbTitle } from "../lib/notebookTitle";

type Tab = "sources" | "chat" | "studio";

const TABS: { key: Tab; label: string; icon: typeof FileText }[] = [
  { key: "sources", label: N("Nguồn"), icon: FileText },
  { key: "chat", label: N("Trò chuyện"), icon: MessageSquare },
  { key: "studio", label: N("Studio"), icon: Sparkles },
];

const STUDIO_PREF_KEY = "rb-studio-collapsed";
const SOURCES_PREF_KEY = "rb-sources-collapsed";

function readBoolPref(key: string): boolean {
  try {
    return localStorage.getItem(key) === "1";
  } catch {
    return false;
  }
}

const SOURCES_WIDTH_KEY = "rb-sources-width";
const STUDIO_WIDTH_KEY = "rb-studio-width";
const SRC_MIN = 248;
const STUDIO_MIN = 272;
const CHAT_MIN = 440;

function readWidthPref(key: string = SOURCES_WIDTH_KEY, min: number = SRC_MIN): number | null {
  try {
    const v = Number(localStorage.getItem(key));
    return Number.isFinite(v) && v >= min ? Math.round(v) : null;
  } catch {
    return null;
  }
}

function writeWidthPref(w: number | null, key: string = SOURCES_WIDTH_KEY): void {
  try {
    if (w) localStorage.setItem(key, String(Math.round(w)));
    else localStorage.removeItem(key);
  } catch {
    /* trình duyệt chặn lưu trữ */
  }
}

/**
 * Thanh kéo đổi độ rộng một cột bên:
 * - side="sources": nằm giữa cột Nguồn và cột Trò chuyện (kéo sang phải = cột Nguồn rộng ra).
 * - side="studio" : nằm giữa cột Trò chuyện và cột Studio (kéo sang trái = cột Studio rộng ra).
 * Nhấp đúp để về độ rộng mặc định, dùng phím ← → khi đang chọn thanh. Cột Trò chuyện luôn giữ
 * tối thiểu 440px.
 */
function ColumnResizer({
  side = "sources",
  onResizing,
  onChange,
  onCommit,
  onReset,
}: {
  side?: "sources" | "studio";
  onResizing: (v: boolean) => void;
  onChange: (w: number) => void;
  onCommit: (w: number) => void;
  onReset: () => void;
}) {
  const isStudio = side === "studio";
  const otherSide = isStudio ? "sources" : "studio";
  const minW = isStudio ? STUDIO_MIN : SRC_MIN;
  const colName = isStudio ? t("Studio") : t("Nguồn");
  const [left, setLeft] = useState<number | null>(null);
  // Lưới = phần tử cha của chính thanh kéo (ref của cha chưa được gắn khi con chạy effect).
  const selfRef = useRef<HTMLDivElement>(null);
  const gridEl = () => selfRef.current?.parentElement ?? null;
  const ownCol = () => gridEl()?.querySelector<HTMLElement>(`:scope > [data-col=${side}]`) ?? null;
  const currentWidth = () => ownCol()?.getBoundingClientRect().width ?? minW;

  // Vị trí thanh = mép trong của cột (phải cột Nguồn / trái cột Studio), đo lại khi lưới / cột đổi kích thước.
  useLayoutEffect(() => {
    const grid = gridEl();
    if (!grid) return;
    const measure = () => {
      const col = ownCol();
      if (!col) return;
      const g = grid.getBoundingClientRect();
      const r = col.getBoundingClientRect();
      // giữa khe 10px giữa hai cột
      if (r.width > 0) setLeft(isStudio ? r.left - g.left - 5 : r.right - g.left + 5);
    };
    measure();
    const raf = requestAnimationFrame(measure); // lần đầu lưới có thể chưa xếp xong
    const ro = new ResizeObserver(measure);
    ro.observe(grid);
    const col = ownCol();
    if (col) ro.observe(col);
    // Cột co giãn có hiệu ứng (transition) -> đo lại khi hiệu ứng kết thúc.
    grid.addEventListener("transitionend", measure);
    return () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
      grid.removeEventListener("transitionend", measure);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const clamp = (w: number) => {
    const grid = gridEl();
    const total = grid ? grid.getBoundingClientRect().width : 1400;
    // Chừa chỗ cho cột Trò chuyện (440) + cột bên kia (đo thật) + khe + lề.
    const other = grid?.querySelector<HTMLElement>(`:scope > [data-col=${otherSide}]`)?.getBoundingClientRect().width ?? 272;
    const max = Math.max(minW, total - CHAT_MIN - other - 40);
    return Math.round(Math.min(Math.max(w, minW), max));
  };

  const onPointerDown = (e: ReactPointerEvent<HTMLDivElement>) => {
    e.preventDefault();
    const startX = e.clientX;
    const startW = currentWidth();
    let last = startW;
    onResizing(true);
    document.body.style.cursor = "col-resize";
    const move = (ev: PointerEvent) => {
      const dx = ev.clientX - startX;
      last = clamp(startW + (isStudio ? -dx : dx));
      onChange(last);
    };
    const up = () => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
      document.body.style.cursor = "";
      onResizing(false);
      onCommit(last);
    };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
  };

  return (
    <div
      ref={selfRef}
      role="separator"
      aria-orientation="vertical"
      aria-label={t("Kéo để đổi độ rộng cột {name} (nhấp đúp để về mặc định)", { name: colName })}
      title={t("Kéo để đổi độ rộng cột {name} · nhấp đúp để về mặc định", { name: colName })}
      tabIndex={0}
      onPointerDown={onPointerDown}
      onDoubleClick={onReset}
      onKeyDown={(e) => {
        const step = e.shiftKey ? 64 : 24;
        if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
          e.preventDefault();
          const grow = (e.key === "ArrowRight") !== isStudio; // cột Studio rộng ra khi kéo sang trái
          onCommit(clamp(currentWidth() + (grow ? step : -step)));
        }
      }}
      style={{ left: left ?? 0, visibility: left === null ? "hidden" : undefined }}
      className="group absolute inset-y-2.5 z-10 hidden w-3 -translate-x-1/2 cursor-col-resize items-center justify-center outline-none lg:flex"
    >
      <span className="h-12 w-1 rounded-full bg-line-strong/0 transition-colors group-hover:bg-line-strong group-focus-visible:bg-accent group-active:bg-accent" />
    </div>
  );
}

function writeBoolPref(key: string, val: boolean): void {
  try {
    if (val) localStorage.setItem(key, "1");
    else localStorage.removeItem(key);
  } catch {
    /* trình duyệt chặn lưu trữ */
  }
}

export default function NotebookPage() {
  const { id = "" } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const chunkId = searchParams.get("chunk");
  const qc = useQueryClient();
  const notebook = useNotebook(id);
  // Notebook đang khoá: chưa tải nguồn (máy chủ cũng chặn) cho tới khi nhập đúng mật khẩu.
  const sources = useSources(id, notebook.data ? !notebook.data.locked : false);
  const update = useUpdateNotebook();
  const [editing, setEditing] = useState(false);
  const [tab, setTab] = useState<Tab>("chat");
  const [viewing, setViewing] = useState<string | null>(null);
  const [highlight, setHighlight] = useState<Highlight | null>(null);

  const handleCiteOrChunk = useCallback(
    (c: { chunk_id: string; source_id: string; quote?: string; page?: number; start_char?: number; end_char?: number }) => {
      const list = sources.data;
      if (!list) return;
      const src = list.find((s) => s.id === c.source_id);
      if (!src) return;
      setViewing(c.chunk_id);
      setHighlight(c.quote ? { quote: c.quote, page: c.page, startChar: c.start_char, endChar: c.end_char } : null);
      setTab("sources");
    },
    [sources.data]
  );

  const loadedChunkRef = useRef<string | null>(null);
  useEffect(() => {
    if (!chunkId || !sources.data || loadedChunkRef.current === chunkId) return;
    loadedChunkRef.current = chunkId;
    api
      .chunk(chunkId)
      .then((chunk) => {
        handleCiteOrChunk({
          chunk_id: chunk.id,
          source_id: chunk.source_id,
          quote: chunk.text,
        });
        setSearchParams((prev) => {
          const next = new URLSearchParams(prev);
          next.delete("chunk");
          return next;
        }, { replace: true });
      })
      .catch(() => {
        toast.error(t("Không tìm thấy đoạn trích"));
      });
  }, [chunkId, sources.data, handleCiteOrChunk, setSearchParams]);
  const [studioCollapsed, setStudioCollapsed] = useState(() => readBoolPref(STUDIO_PREF_KEY));
  const [sourcesCollapsed, setSourcesCollapsed] = useState(() => readBoolPref(SOURCES_PREF_KEY));
  const [sourcesWidth, setSourcesWidth] = useState<number | null>(() => readWidthPref());
  const [studioWidth, setStudioWidth] = useState<number | null>(() => readWidthPref(STUDIO_WIDTH_KEY, STUDIO_MIN));
  const [resizing, setResizing] = useState(false);
  // Ghi chú mở rộng: cột Studio phủ luôn khung Trò chuyện (chỉ màn hình rộng).
  const [noteExpanded, setNoteExpanded] = useState(false);
  const [expandSrc, setExpandSrc] = useState("248px");
  const expandNote = useCallback((v: boolean) => {
    if (v) {
      // Chốt độ rộng hiện tại của cột Nguồn để nó không phình ra khi cột Trò chuyện nhường chỗ.
      const w = document.querySelector<HTMLElement>('[data-col="sources"]')?.getBoundingClientRect().width;
      if (w) setExpandSrc(`${Math.round(w)}px`);
    }
    setNoteExpanded(v);
  }, []);

  const saveSourcesWidth = useCallback((w: number | null) => {
    setSourcesWidth(w);
    writeWidthPref(w);
  }, []);

  const saveStudioWidth = useCallback((w: number | null) => {
    setStudioWidth(w);
    writeWidthPref(w, STUDIO_WIDTH_KEY);
  }, []);

  const toggleStudio = useCallback((next: boolean) => {
    setStudioCollapsed(next);
    writeBoolPref(STUDIO_PREF_KEY, next);
  }, []);

  const toggleSources = useCallback((next: boolean) => {
    setSourcesCollapsed(next);
    writeBoolPref(SOURCES_PREF_KEY, next);
  }, []);

  // Phím tắt (components/common/Shortcuts.tsx): mở cột cần dùng trước khi nhảy vào đó; [ / ] ẩn / hiện cột.
  useEffect(() => {
    const showSources = () => {
      setTab("sources");
      if (sourcesCollapsed) toggleSources(false);
    };
    const showChat = () => setTab("chat");
    const togglePanel = (e: Event) => {
      const which = (e as CustomEvent<string>).detail;
      if (which === "sources") toggleSources(!sourcesCollapsed);
      else if (which === "studio") toggleStudio(!studioCollapsed);
    };
    window.addEventListener(EV_ADD_SOURCE, showSources);
    window.addEventListener(EV_FOCUS_SOURCE_SEARCH, showSources);
    window.addEventListener(EV_FOCUS_CHAT, showChat);
    window.addEventListener(EV_TOGGLE_PANEL, togglePanel);
    return () => {
      window.removeEventListener(EV_ADD_SOURCE, showSources);
      window.removeEventListener(EV_FOCUS_SOURCE_SEARCH, showSources);
      window.removeEventListener(EV_FOCUS_CHAT, showChat);
      window.removeEventListener(EV_TOGGLE_PANEL, togglePanel);
    };
  }, [sourcesCollapsed, studioCollapsed, toggleSources, toggleStudio]);

  // Kéo tệp từ máy thả vào bất kỳ đâu trong notebook: tải lên làm nguồn (không cần mở hộp thoại Thêm nguồn).
  const [fileDrag, setFileDrag] = useState(false);
  const dropProps = {
    onDragEnter: (e: React.DragEvent) => {
      if (e.dataTransfer.types.includes("Files")) setFileDrag(true);
    },
    onDragOver: (e: React.DragEvent) => {
      if (!e.dataTransfer.types.includes("Files")) return;
      e.preventDefault();
      e.dataTransfer.dropEffect = "copy";
    },
    onDragLeave: (e: React.DragEvent) => {
      if (!e.relatedTarget || !(e.currentTarget as Node).contains(e.relatedTarget as Node)) setFileDrag(false);
    },
    onDrop: (e: React.DragEvent) => {
      if (!e.dataTransfer.types.includes("Files")) return;
      e.preventDefault();
      setFileDrag(false);
      const dropped = Array.from(e.dataTransfer.files);
      if (!dropped.length || !id) return;
      void keepNewFiles(qc, id, dropped).then((files) => {
        if (!files.length) return;
        toast(
          files.length === 1
            ? t("Đang tải lên \"{name}\"…", { name: files[0].name })
            : t("Đang tải lên {n} tệp…", { n: files.length }),
        );
        uploadSourceFiles(qc, id, files).then(
          (msg) => toast(msg),
          (err) => toast((err as Error).message, "error"),
        );
      });
    },
  };

  // Máy chủ báo notebook đang khoá (vé hết hạn, máy chủ vừa khởi động lại): hỏi lại -> hiện màn hình khoá.
  useEffect(() => {
    if (!id) return;
    const onLocked = () => void qc.invalidateQueries({ queryKey: keys.notebook(id), exact: true });
    window.addEventListener(LOCKED_EVENT, onLocked);
    return () => window.removeEventListener(LOCKED_EVENT, onLocked);
  }, [id, qc]);

  useEffect(() => {
    if (notebook.data) document.title = `${nbTitle(notebook.data.title)} · ResearchBook`;
    return () => {
      document.title = "ResearchBook";
    };
  }, [notebook.data]);

  // Khi sổ tay đang mang tên mặc định "Notebook chưa đặt tên" và nguồn đầu tiên vừa xử lý xong,
  // hỏi lại tiêu đề vài nhịp ngắn để cập nhật ngay tên do AI tự đặt ở nền.
  const hasReadySource = !!sources.data?.some((s) => s.status === "ready");
  const isUntitled = notebook.data?.title === UNTITLED_NOTEBOOK; // tên mặc định lưu ở máy chủ, không dịch
  useEffect(() => {
    if (!id || !isUntitled || !hasReadySource) return;
    const delays = [1100, 2400, 4200, 7000];
    const timers = delays.map((ms) =>
      window.setTimeout(() => {
        void qc.invalidateQueries({ queryKey: keys.notebook(id) });
        void qc.invalidateQueries({ queryKey: keys.notebooks });
      }, ms),
    );
    return () => timers.forEach((tm) => window.clearTimeout(tm));
  }, [id, isUntitled, hasReadySource, qc]);

  /** Mở cột Nguồn (màn rộng: bung cột đang thu gọn; màn hẹp: chuyển sang tab Nguồn). */
  const openSources = useCallback(() => {
    toggleSources(false);
    setViewing(null);
    setTab("sources");
  }, [toggleSources]);

  /** Bấm trích dẫn [n]: mở nguồn ở cột trái, cuộn và tô sáng đúng đoạn. */
  const onCite = useCallback(
    async (c: Citation) => {
      let start = c.char_start;
      let end = c.char_end;
      let pageLabel = c.page_label;
      try {
        const chunk = await api.getChunk(c.chunk_id);
        if (chunk.source_id !== c.source_id) throw new Error("stale");
        start = chunk.char_start;
        end = chunk.char_end;
        pageLabel = chunk.page_label ?? pageLabel;
      } catch (e) {
        if (e instanceof ApiError && e.status === 0) {
          toast(e.message, "error");
          return;
        }
        try {
          await api.sourceContent(c.source_id);
        } catch {
          toast(t("Nguồn của trích dẫn này đã bị xoá."), "error");
          return;
        }
      }
      toggleSources(false);
      setViewing(c.source_id);
      setHighlight({ sourceId: c.source_id, start, end, pageLabel, key: Date.now() });
      setTab("sources");
    },
    [toggleSources],
  );

  const [params, setParams] = useSearchParams();
  const chunkParam = params.get("chunk");
  const notebookReady = !!notebook.data && !notebook.data.locked;
  useEffect(() => {
    if (!chunkParam || !notebookReady) return;
    const chunkId = Number(chunkParam);
    setParams(
      (cur) => {
        const next = new URLSearchParams(cur);
        next.delete("chunk");
        return next;
      },
      { replace: true },
    );
    if (!Number.isInteger(chunkId) || chunkId <= 0) return;
    api
      .getChunk(chunkId)
      .then((c) => {
        if (c.notebook_id !== id) return;
        void onCite({
          n: 0,
          chunk_id: c.id,
          source_id: c.source_id,
          source_title: "",
          source_type: "",
          page: c.page,
          page_end: c.page_end,
          page_label: c.page_label ?? null,
          heading: c.heading,
          char_start: c.char_start,
          char_end: c.char_end,
          quote: "",
        });
      })
      .catch((e) => toast((e as Error).message, "error"));
  }, [chunkParam, notebookReady, id, onCite, setParams]);

  if (notebook.isPending) return <Spinner />;
  if (notebook.isError) {
    const notFound = notebook.error instanceof ApiError && notebook.error.status === 404;
    return (
      <div className="p-6">
        <ErrorState
          message={notFound ? t("Không tìm thấy notebook này.") : notebook.error.message}
          onRetry={notFound ? undefined : () => notebook.refetch()}
        />
        <p className="mt-4 text-center text-sm">
          <Link to="/" className="font-medium text-accent-text hover:underline">
            ← {t("Về danh sách")}
          </Link>
        </p>
      </div>
    );
  }

  const nb = notebook.data;

  // Notebook có mật khẩu và tab này chưa mở khoá: chỉ hiện tên + ô nhập mật khẩu.
  if (nb.locked) {
    return (
      <div className="flex h-dvh flex-col bg-canvas">
        <header className="flex items-center gap-2 border-b border-line/85 bg-canvas px-3 py-2 sm:px-4">
          <Link
            to="/"
            aria-label={t("Về danh sách")}
            title={t("Về danh sách")}
            className="inline-flex size-8 items-center justify-center rounded-lg text-fg-2 transition hover:bg-subtle hover:text-fg"
          >
            <ArrowLeft className="size-[18px]" />
          </Link>
          <span className="h-4 w-px bg-line max-sm:hidden" aria-hidden />
          <span className="flex min-w-0 flex-1 items-center gap-2 px-1 text-fg-3">
            <LockKeyhole className="size-4 shrink-0" />
            <span className="truncate font-serif text-[16px] font-medium tracking-tight text-fg sm:text-[17px]">{nbTitle(nb.title)}</span>
          </span>
          <SettingsLink />
        </header>
        <UnlockScreen
          nb={nb}
          // Mở khoá xong: tải lại notebook và mọi dữ liệu bên trong (nguồn, chat, ghi chú...).
          onUnlocked={() => void qc.invalidateQueries({ queryKey: keys.notebook(nb.id) })}
        />
      </div>
    );
  }

  // Trên màn hình nhỏ chỉ hiện cột của tab đang chọn; từ lg trở lên hiện cả 3 cột (cột bên có thể thu gọn thành thanh dọc).
  const col = (key: Tab) => `${tab === key ? "flex" : "hidden"} lg:flex`;
  // Cột Nguồn: rộng theo tỉ lệ mặc định, hoặc đúng số px người dùng đã kéo (thanh kéo giữa cột).
  const sourcesCol = sourcesWidth ? `${sourcesWidth}px` : "minmax(248px,0.92fr)";
  // Cột Studio: tỉ lệ mặc định, hoặc đúng số px người dùng đã kéo.
  const studioCol = studioWidth
    ? `${studioWidth}px`
    : sourcesCollapsed
      ? "minmax(272px,1.05fr)"
      : "minmax(272px,1.06fr)";
  // Ghi chú mở rộng: cột Trò chuyện ẩn, cột Studio chiếm chỗ của nó; cột Nguồn giữ đúng độ rộng đang có.
  const gridCols = noteExpanded
    ? sourcesCollapsed
      ? "lg:grid-cols-[3.25rem_minmax(0,1fr)]"
      : "lg:grid-cols-[var(--rb-src-x)_minmax(0,1fr)]"
    : sourcesCollapsed && studioCollapsed
      ? "lg:grid-cols-[3.25rem_minmax(440px,1fr)_3.25rem]"
      : sourcesCollapsed
        ? "lg:grid-cols-[3.25rem_minmax(440px,3.45fr)_var(--rb-studio)]"
        : studioCollapsed
          ? "lg:grid-cols-[var(--rb-src)_minmax(440px,3.55fr)_3.25rem]"
          : "lg:grid-cols-[var(--rb-src)_minmax(440px,2.48fr)_var(--rb-studio)]";

  const sourceCount = sources.data?.length ?? nb.source_count;

  return (
    <div className="flex h-dvh flex-col bg-canvas" {...dropProps}>
      {fileDrag && (
        <div className="pointer-events-none fixed inset-0 z-[60] flex items-center justify-center bg-canvas/70 p-6 backdrop-blur-[1px]">
          <div className="flex flex-col items-center gap-2 rounded-3xl border-2 border-dashed border-accent bg-surface px-10 py-8 text-center shadow-lg">
            <Upload className="size-7 text-accent-text" />
            <p className="text-[15px] font-medium text-fg">{t("Thả tệp để thêm vào nguồn")}</p>
            <p className="text-xs text-fg-3">{t("PDF, Word, PowerPoint, Excel, EPUB, HTML, OpenDocument, TXT, MD, ảnh")}</p>
          </div>
        </div>
      )}
      <header className="flex items-center gap-2 border-b border-line/85 bg-canvas px-3 py-2 sm:px-4">
        <Link
          to="/"
          aria-label={t("Về danh sách")}
          title={t("Về danh sách")}
          className="inline-flex size-8 items-center justify-center rounded-lg text-fg-2 transition hover:bg-subtle hover:text-fg"
        >
          <ArrowLeft className="size-[18px]" />
        </Link>
        <span className="h-4 w-px bg-line max-sm:hidden" aria-hidden />
        <div className="min-w-0 flex-1">
          {editing ? (
            <TitleEditor
              initial={nbTitle(nb.title)}
              onSave={(title) => {
                setEditing(false);
                update.mutate({ id: nb.id, title }, { onError: (e) => toast(e.message, "error") });
              }}
              onCancel={() => setEditing(false)}
              className="max-w-lg font-serif text-base font-medium"
            />
          ) : (
            <h1
              title={t("Đổi tên")}
              onClick={() => setEditing(true)}
              className="w-fit max-w-full cursor-text truncate rounded-lg px-2 py-0.5 font-serif text-[16px] font-medium tracking-tight text-fg transition hover:bg-subtle sm:text-[17px]"
            >
              {nbTitle(nb.title)}
            </h1>
          )}
        </div>
        <NotebookMenu nb={nb} />
        <SettingsLink />
      </header>

      {/* Tab cho màn hình nhỏ */}
      <nav className="flex border-b border-line bg-surface lg:hidden" role="tablist" aria-label={t("Khu vực")}>
        {TABS.map(({ key, label, icon: Icon }) => (
          <button
            key={key}
            type="button"
            role="tab"
            aria-selected={tab === key}
            onClick={() => setTab(key)}
            className={`flex flex-1 cursor-pointer items-center justify-center gap-1.5 border-b-2 py-2.5 text-sm transition ${
              tab === key
                ? "border-accent font-medium text-fg"
                : "border-transparent text-fg-3 hover:text-fg-2"
            }`}
          >
            <Icon className={`size-4 ${tab === key ? "text-accent-text" : ""}`} /> {t(label)}
          </button>
        ))}
      </nav>

      <div
        style={{ "--rb-src": sourcesCol, "--rb-studio": studioCol, "--rb-src-x": expandSrc } as CSSProperties}
        className={`relative grid min-h-0 flex-1 gap-2.5 p-0 sm:p-2.5 ${resizing ? "select-none" : "transition-[grid-template-columns] duration-200"} ${gridCols}`}
      >
        {/* Thanh kéo đổi độ rộng cột Nguồn (chỉ màn hình rộng, khi cột đang mở). */}
        {!sourcesCollapsed && (
          <ColumnResizer
            onResizing={setResizing}
            onChange={setSourcesWidth}
            onCommit={saveSourcesWidth}
            onReset={() => saveSourcesWidth(null)}
          />
        )}
        {/* Thanh kéo đổi độ rộng cột Studio (chỉ màn hình rộng, khi cột đang mở). */}
        {!studioCollapsed && !noteExpanded && (
          <ColumnResizer
            side="studio"
            onResizing={setResizing}
            onChange={setStudioWidth}
            onCommit={saveStudioWidth}
            onReset={() => saveStudioWidth(null)}
          />
        )}
        {/* Cột Nguồn */}
        <section data-col="sources" className={`${col("sources")} rb-card min-h-0 flex-col overflow-hidden bg-surface sm:rounded-2xl sm:border sm:border-line`}>
          {sourcesCollapsed && (
            <div className="hidden h-full flex-col items-center gap-2.5 py-2 max-lg:hidden lg:flex">
              <PanelToggleButton
                side="left"
                label={t("Mở rộng bảng điều khiển nguồn")}
                onClick={() => toggleSources(false)}
              />
              <span className="h-px w-5 bg-line" aria-hidden />
              <button
                type="button"
                onClick={() => toggleSources(false)}
                title={t("Nguồn ({n})", { n: sourceCount })}
                aria-label={t("Nguồn ({n})", { n: sourceCount })}
                className="flex flex-col items-center gap-1 rounded-xl p-1.5 text-fg-3 transition hover:bg-subtle hover:text-fg cursor-pointer"
              >
                <FileText className="size-4 text-accent-text" />
                {sourceCount > 0 && (
                  <span className="rounded bg-subtle px-1 text-[10px] font-medium tabular-nums text-fg-2">
                    {sourceCount}
                  </span>
                )}
              </button>
            </div>
          )}
          <div className={`min-h-0 flex-1 flex-col ${sourcesCollapsed ? "flex lg:hidden" : "flex"}`}>
            <SourcesPanel
              notebookId={nb.id}
              viewing={viewing}
              highlight={highlight}
              onView={setViewing}
              onCollapse={() => toggleSources(true)}
            />
          </div>
        </section>

        {/* Cột Trò chuyện (ẩn khi ghi chú đang mở rộng - vẫn giữ nguyên trạng thái, kể cả câu trả lời đang chạy) */}
        <section
          className={`${col("chat")} rb-card min-h-0 flex-col overflow-hidden bg-surface sm:rounded-2xl sm:border sm:border-line ${
            noteExpanded ? "lg:hidden" : ""
          }`}
        >
          <ChatPanel
            notebook={nb}
            notebookId={nb.id}
            onCite={onCite}
            onOpenSources={openSources}
            sourcesOpen={!sourcesCollapsed}
          />
        </section>

        {/* Cột Studio */}
        <section data-col="studio" className={`${col("studio")} rb-card min-h-0 flex-col overflow-hidden bg-surface sm:rounded-2xl sm:border sm:border-line`}>
          {studioCollapsed && (
            <div className="hidden h-full flex-col items-center gap-2.5 py-2 max-lg:hidden lg:flex">
              <PanelToggleButton
                side="right"
                label={t("Mở rộng bảng điều khiển studio")}
                onClick={() => toggleStudio(false)}
              />
              <span className="h-px w-5 bg-line" aria-hidden />
              <button
                type="button"
                onClick={() => toggleStudio(false)}
                title={t("Tác vụ Studio")}
                aria-label={t("Tác vụ Studio")}
                className="inline-flex size-8 cursor-pointer items-center justify-center rounded-xl text-fg-3 transition hover:bg-subtle hover:text-fg"
              >
                <Sparkles className="size-4 text-accent-text" />
              </button>
              <button
                type="button"
                onClick={() => toggleStudio(false)}
                title={t("Ghi chú đã lưu")}
                aria-label={t("Ghi chú đã lưu")}
                className="inline-flex size-8 cursor-pointer items-center justify-center rounded-xl text-fg-3 transition hover:bg-subtle hover:text-fg"
              >
                <NotebookPen className="size-4 text-fg-3" />
              </button>
            </div>
          )}
          <div className={`min-h-0 flex-1 flex-col ${studioCollapsed ? "flex lg:hidden" : "flex"}`}>
            <StudioPanel
              notebookId={nb.id}
              onCite={onCite}
              onCollapse={() => toggleStudio(true)}
              onOpenSources={openSources}
              sourcesOpen={!sourcesCollapsed}
              expanded={noteExpanded}
              onExpand={expandNote}
            />
          </div>
        </section>
      </div>
    </div>
  );
}
