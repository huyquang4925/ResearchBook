import { useEffect, useMemo, useRef, useState, type DragEvent, type FormEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle,
  ArrowDownUp,
  Check,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  FileText,
  Folder,
  FolderInput,
  FolderPlus,
  FolderTree,
  HardDrive,
  List,
  Loader2,
  MoreVertical,
  Pencil,
  Plus,
  RotateCcw,
  Search,
  Trash2,
  X,
} from "lucide-react";
import { api } from "../../api/client";
import { keys, useSources } from "../../api/hooks";
import type { Source, SourceFolder } from "../../api/types";
import { N, fmtNum, locale, t, tr } from "../../i18n";
import { fold } from "../../lib/fold";
import { EV_ADD_SOURCE, EV_FOCUS_SOURCE_SEARCH } from "../../lib/shortcuts";
import { Popover } from "../common/Popover";
import { InlineError } from "../common/Status";
import { TitleEditor } from "../common/TitleEditor";
import { Button, PanelToggleButton, askConfirm, toast } from "../common/ui";
import AddSourceDialog from "./AddSourceDialog";
import { IndexBadge } from "./IndexBadge";
import { sortSources, type SortKey } from "./sortSources";
import { SourceIcon } from "./SourceIcon";
import SourceViewer, { type Highlight } from "./SourceViewer";

/**
 * Cột Nguồn. Hai cách xem (nhớ theo notebook):
 * - Danh sách: mọi nguồn một danh sách phẳng (như trước).
 * - Thư mục: nguồn chia theo thư mục người dùng tạo (một nguồn có thể ở nhiều thư mục); thư mục gập / mở, tick một
 *   thư mục là bật / tắt cả thư mục; kéo thả nguồn sang thư mục khác (giữ Ctrl để chép, không bỏ khỏi thư mục cũ);
 *   nguồn chưa thuộc thư mục nào nằm ở "Chưa xếp thư mục".
 * Có ô tìm nguồn (không cần gõ dấu) và sắp xếp. Trên điện thoại (không kéo thả được) dùng ⋮ → Thư mục ở mỗi nguồn.
 */

const TYPE_LABEL: Record<string, string> = {
  pdf: "PDF",
  docx: "Word",
  pptx: "Slide",
  xlsx: "Excel",
  txt: N("Tệp chữ"),
  md: "Markdown",
  text: N("Văn bản"),
  url: "Web",
  image: N("Ảnh"),
  epub: "EPUB",
  html: "HTML",
  odt: "ODT",
  ods: "ODS",
  odp: "Slide",
};

type ViewMode = "list" | "folders";
const SORTS: { key: SortKey; label: string }[] = [
  { key: "added", label: N("Thứ tự thêm") },
  { key: "newest", label: N("Mới thêm trước") },
  { key: "name", label: N("Tên A → Z") },
  { key: "type", label: N("Loại tài liệu") },
];
const DRAG_MIME = "application/x-researchbook-source";
const UNFILED = "__unfiled__";

function readLocal(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

function writeLocal(key: string, value: string): void {
  try {
    localStorage.setItem(key, value);
  } catch {
    /* trình duyệt chặn lưu trữ */
  }
}

export default function SourcesPanel({
  notebookId,
  viewing,
  highlight,
  onView,
  onCollapse,
}: {
  notebookId: string;
  viewing: string | null;
  highlight: Highlight | null;
  onView: (sourceId: string | null) => void;
  onCollapse?: () => void;
}) {
  const qc = useQueryClient();
  const sources = useSources(notebookId);
  const folders = useQuery({ queryKey: keys.folders(notebookId), queryFn: () => api.listFolders(notebookId) });
  const [adding, setAdding] = useState(false);
  const [query, setQuery] = useState("");
  const [sort, setSortState] = useState<SortKey>(() => (readLocal("rb-sources-sort") as SortKey) || "added");
  const viewKey = `rb-sources-view:${notebookId}`;
  const [chosenView, setChosenView] = useState<ViewMode | null>(() => readLocal(viewKey) as ViewMode | null);
  const [creatingFolder, setCreatingFolder] = useState(false);
  const searchRef = useRef<HTMLInputElement>(null);

  // Phím "/" và A / Alt+A trong notebook (components/common/Shortcuts.tsx). Đợi một nhịp: cột Nguồn có thể vừa
  // được mở ra (đang thu gọn / đang ở tab khác trên điện thoại).
  useEffect(() => {
    const focus = () => window.setTimeout(() => searchRef.current?.focus(), 80);
    const add = () => setAdding(true);
    window.addEventListener(EV_FOCUS_SOURCE_SEARCH, focus);
    window.addEventListener(EV_ADD_SOURCE, add);
    return () => {
      window.removeEventListener(EV_FOCUS_SOURCE_SEARCH, focus);
      window.removeEventListener(EV_ADD_SOURCE, add);
    };
  }, []);

  const folderList = folders.data ?? [];
  const view: ViewMode = chosenView ?? (folderList.length ? "folders" : "list");
  const setView = (v: ViewMode) => {
    setChosenView(v);
    writeLocal(viewKey, v);
  };
  const setSort = (k: SortKey) => {
    setSortState(k);
    writeLocal("rb-sources-sort", k);
  };

  const refresh = () => qc.invalidateQueries({ queryKey: keys.sources(notebookId) });
  const applyFolders = (list: SourceFolder[]) => qc.setQueryData(keys.folders(notebookId), list);
  const setEnabled = (src: Source, enabled: boolean) => {
    void qc.cancelQueries({ queryKey: keys.sources(notebookId) });
    qc.setQueryData<Source[]>(keys.sources(notebookId), (cur) =>
      cur?.map((s) => (s.id === src.id ? { ...s, enabled } : s)),
    );
    api.updateSource(src.id, { enabled }).catch((e) => toast((e as Error).message, "error")).finally(refresh);
  };
  const setManyEnabled = (ids: string[], enabled: boolean) => {
    if (!ids.length) return;
    void qc.cancelQueries({ queryKey: keys.sources(notebookId) });
    const set = new Set(ids);
    qc.setQueryData<Source[]>(keys.sources(notebookId), (cur) =>
      cur?.map((s) => (set.has(s.id) ? { ...s, enabled } : s)),
    );
    api
      .setSourcesEnabled(notebookId, enabled, ids)
      .catch((e) => toast((e as Error).message, "error"))
      .finally(refresh);
  };
  const folderQueueRef = useRef<Map<string, Promise<void>>>(new Map());
  const setSourceFolders = (sourceId: string, folderIds: string[]) => {
    const nextSet = new Set(folderIds);
    qc.setQueryData<SourceFolder[]>(keys.folders(notebookId), (cur) =>
      cur?.map((f) => {
        const has = f.source_ids.includes(sourceId);
        const want = nextSet.has(f.id);
        if (has === want) return f;
        return {
          ...f,
          source_ids: want ? [...f.source_ids, sourceId] : f.source_ids.filter((id) => id !== sourceId),
        };
      }),
    );
    const prev = folderQueueRef.current.get(sourceId) ?? Promise.resolve();
    const run = prev
      .then(async () => {
        const updated = await api.setSourceFolders(notebookId, sourceId, folderIds);
        if (folderQueueRef.current.get(sourceId) === run) applyFolders(updated);
      })
      .catch((e) => {
        toast((e as Error).message, "error");
        void qc.invalidateQueries({ queryKey: keys.folders(notebookId) });
      });
    folderQueueRef.current.set(sourceId, run);
    return run;
  };
  const createFolder = async (name: string): Promise<SourceFolder | null> => {
    try {
      const f = await api.createFolder(notebookId, name);
      qc.setQueryData<SourceFolder[]>(keys.folders(notebookId), (cur) => [...(cur ?? []), f]);
      return f;
    } catch (e) {
      toast((e as Error).message, "error");
      return null;
    }
  };

  const list = sources.data ?? [];
  const ready = list.filter((s) => s.status === "ready");
  const allOn = ready.length > 0 && ready.every((s) => s.enabled);
  const someOn = ready.some((s) => s.enabled);
  const q = fold(query.trim());
  const uiLocale = locale();
  const shown = useMemo(
    () => sortSources(q ? list.filter((s) => fold(s.title).includes(q)) : list, sort, uiLocale),
    [list, q, sort, uiLocale],
  );
  const membership = useMemo(() => {
    const m = new Map<string, string[]>();
    for (const f of folderList) for (const sid of f.source_ids) m.set(sid, [...(m.get(sid) ?? []), f.id]);
    return m;
  }, [folderList]);

  if (viewing) {
    return <SourceViewer sourceId={viewing} highlight={highlight} onBack={() => onView(null)} />;
  }

  const rowProps = (s: Source, from: string | null) => ({
    s,
    from,
    folders: folderList,
    memberOf: membership.get(s.id) ?? [],
    onToggle: setEnabled,
    onOpen: () => onView(s.id),
    onChanged: () => {
      void refresh();
      void qc.invalidateQueries({ queryKey: keys.folders(notebookId) });
    },
    onSetFolders: (ids: string[]) => void setSourceFolders(s.id, ids),
    onCreateFolder: async (name: string) => {
      const f = await createFolder(name);
      if (f) await setSourceFolders(s.id, [...(membership.get(s.id) ?? []), f.id]);
    },
  });

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="flex h-10 items-center justify-between border-b border-line px-3.5 max-lg:hidden">
        <h2 className="flex items-center gap-2 text-[13px] font-semibold tracking-tight text-fg-2">
          <FileText className="size-3.5 text-accent-text" /> {t("Nguồn")}
        </h2>
        <div className="flex items-center gap-1.5">
          {list.length > 0 && (
            <span className="rounded-md bg-subtle px-1.5 py-0.5 text-[11px] font-medium tabular-nums text-fg-3">
              {list.filter((s) => s.enabled).length}/{list.length}
            </span>
          )}
          {onCollapse && (
            <PanelToggleButton side="left" label={t("Thu gọn bảng điều khiển nguồn")} onClick={onCollapse} />
          )}
        </div>
      </div>

      <div className="px-3 pt-3">
        <Button size="sm" className="h-8.5 w-full rounded-xl text-[13px]" onClick={() => setAdding(true)}>
          <Plus className="size-3.5 text-accent-text" /> {t("Thêm nguồn")}
        </Button>
        {list.length > 0 && (
          <p className="mt-2 text-center text-[11px] text-fg-3 lg:hidden">
            {t("{on}/{n} nguồn đang dùng khi chat", { on: list.filter((s) => s.enabled).length, n: list.length })}
          </p>
        )}
      </div>

      {list.length > 0 && (
        <div className="mx-3 mt-2.5 space-y-1.5 border-b border-line/70 pb-1.5">
          <div className="flex items-center gap-1">
            <ViewMenu
              view={view}
              onView={setView}
              onNewFolder={() => {
                setView("folders");
                setCreatingFolder(true);
              }}
            />
            <SortMenu sort={sort} onSort={setSort} />
            <label className="relative min-w-0 flex-1">
              <Search className="pointer-events-none absolute left-2 top-1/2 size-3.5 -translate-y-1/2 text-fg-3" aria-hidden />
              <input
                ref={searchRef}
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onKeyDown={(e) => e.key === "Escape" && (setQuery(""), e.currentTarget.blur())}
                placeholder={t("Tìm nguồn…")}
                aria-label={t("Tìm nguồn")}
                className="h-7 w-full rounded-lg border border-line bg-surface pl-7 pr-6 text-xs text-fg outline-none transition placeholder:text-fg-3 focus:border-accent"
              />
              {query && (
                <button
                  type="button"
                  onClick={() => setQuery("")}
                  aria-label={t("Xoá tìm kiếm")}
                  className="absolute right-1 top-1/2 -translate-y-1/2 cursor-pointer rounded p-0.5 text-fg-3 hover:text-fg"
                >
                  <X className="size-3" />
                </button>
              )}
            </label>
          </div>
          {ready.length > 1 && !q && (
            <label className="flex cursor-pointer items-center justify-between rounded-lg px-2.5 py-1 text-xs text-fg-3 transition hover:bg-subtle hover:text-fg-2">
              <span>{t("Chọn tất cả nguồn")}</span>
              <input
                type="checkbox"
                checked={allOn}
                ref={(el) => {
                  if (el) el.indeterminate = someOn && !allOn;
                }}
                onChange={(e) => {
                  const enabled = e.target.checked;
                  void api
                    .setSourcesEnabled(notebookId, enabled)
                    .catch((err) => toast((err as Error).message, "error"))
                    .finally(refresh);
                }}
                className="rb-checkbox"
              />
            </label>
          )}
        </div>
      )}

      <div className="min-h-0 flex-1 overflow-y-auto px-3 py-2">
        {sources.isPending ? (
          <div className="flex justify-center py-8 text-fg-3" role="status" aria-label={t("Đang tải nguồn")}>
            <Loader2 className="size-5 animate-spin text-accent-text" />
          </div>
        ) : sources.isError ? (
          <InlineError
            message={t("Không tải được danh sách nguồn. {error}", { error: sources.error.message })}
            onRetry={() => sources.refetch()}
          />
        ) : list.length === 0 ? (
          <div className="mt-1 rounded-xl border border-dashed border-line bg-subtle/25 px-4 py-9 text-center text-xs leading-relaxed text-fg-3">
            <FileText className="mx-auto mb-2.5 size-7 text-fg-3/65" />
            {t("Chưa có nguồn nào. Thêm PDF, tài liệu Word, văn bản hoặc trang web để bắt đầu.")}
          </div>
        ) : view === "folders" ? (
          <FolderView
            notebookId={notebookId}
            folders={folderList}
            shown={shown}
            searching={!!q}
            creating={creatingFolder}
            onCreated={() => setCreatingFolder(false)}
            createFolder={createFolder}
            applyFolders={applyFolders}
            membership={membership}
            setSourceFolders={setSourceFolders}
            setManyEnabled={setManyEnabled}
            renderRow={(s, from) => <SourceRow key={`${from ?? UNFILED}:${s.id}`} {...rowProps(s, from)} />}
          />
        ) : shown.length === 0 ? (
          <p className="py-6 text-center text-xs text-fg-3">{t("Không có nguồn nào khớp “{query}”.", { query: query.trim() })}</p>
        ) : (
          <ul className="space-y-0.5">{shown.map((s) => <SourceRow key={s.id} {...rowProps(s, null)} />)}</ul>
        )}
      </div>

      {ready.length > 0 && <IndexBadge notebookId={notebookId} />}

      <AddSourceDialog notebookId={notebookId} open={adding} onClose={() => setAdding(false)} />
    </div>
  );
}

// ------------------------------------------------------------------ thanh công cụ

const menuItem =
  "flex w-full cursor-pointer items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-[13px] text-fg transition hover:bg-subtle";
const toolButton = (active: boolean) =>
  `inline-flex size-7 shrink-0 cursor-pointer items-center justify-center rounded-lg transition hover:bg-subtle hover:text-fg ${
    active ? "bg-subtle text-fg" : "text-fg-3"
  }`;

function ViewMenu({ view, onView, onNewFolder }: { view: ViewMode; onView: (v: ViewMode) => void; onNewFolder: () => void }) {
  return (
    <Popover
      align="left"
      side="bottom"
      trigger={(open, toggle) => (
        <button type="button" onClick={toggle} aria-label={t("Thư mục và cách xem")} title={t("Thư mục và cách xem")} className={toolButton(open)}>
          <FolderTree className="size-3.5" />
        </button>
      )}
    >
      {(close) => (
        <div className="w-56">
          <button type="button" role="menuitem" className={menuItem} onClick={() => (close(), onNewFolder())}>
            <FolderPlus className="size-3.5 text-fg-3" /> {t("Thêm thư mục mới")}
          </button>
          <div className="my-1 border-t border-line" />
          <button type="button" role="menuitemradio" aria-checked={view === "folders"} className={menuItem} onClick={() => (close(), onView("folders"))}>
            <Folder className="size-3.5 text-fg-3" /> <span className="flex-1">{t("Xem theo thư mục")}</span>
            {view === "folders" && <Check className="size-3.5 text-accent-text" />}
          </button>
          <button type="button" role="menuitemradio" aria-checked={view === "list"} className={menuItem} onClick={() => (close(), onView("list"))}>
            <List className="size-3.5 text-fg-3" /> <span className="flex-1">{t("Xem dạng danh sách")}</span>
            {view === "list" && <Check className="size-3.5 text-accent-text" />}
          </button>
        </div>
      )}
    </Popover>
  );
}

function SortMenu({ sort, onSort }: { sort: SortKey; onSort: (k: SortKey) => void }) {
  return (
    <Popover
      align="left"
      side="bottom"
      trigger={(open, toggle) => (
        <button type="button" onClick={toggle} aria-label={t("Sắp xếp nguồn")} title={t("Sắp xếp")} className={toolButton(open || sort !== "added")}>
          <ArrowDownUp className="size-3.5" />
        </button>
      )}
    >
      {(close) => (
        <div className="w-44">
          {SORTS.map((o) => (
            <button
              key={o.key}
              type="button"
              role="menuitemradio"
              aria-checked={sort === o.key}
              className={menuItem}
              onClick={() => (close(), onSort(o.key))}
            >
              <span className="flex-1">{t(o.label)}</span>
              {sort === o.key && <Check className="size-3.5 text-accent-text" />}
            </button>
          ))}
        </div>
      )}
    </Popover>
  );
}

// ------------------------------------------------------------------ xem theo thư mục

function collapsedKey(notebookId: string) {
  return `rb-folders-collapsed:${notebookId}`;
}

function FolderView({
  notebookId,
  folders,
  shown,
  searching,
  creating,
  onCreated,
  createFolder,
  applyFolders,
  membership,
  setSourceFolders,
  setManyEnabled,
  renderRow,
}: {
  notebookId: string;
  folders: SourceFolder[];
  shown: Source[];
  searching: boolean;
  creating: boolean;
  onCreated: () => void;
  createFolder: (name: string) => Promise<SourceFolder | null>;
  applyFolders: (list: SourceFolder[]) => void;
  membership: Map<string, string[]>;
  setSourceFolders: (sourceId: string, folderIds: string[]) => Promise<void>;
  setManyEnabled: (ids: string[], enabled: boolean) => void;
  renderRow: (s: Source, from: string | null) => React.ReactNode;
}) {
  const [collapsed, setCollapsed] = useState<Set<string>>(() => {
    try {
      return new Set(JSON.parse(readLocal(collapsedKey(notebookId)) || "[]") as string[]);
    } catch {
      return new Set();
    }
  });
  const toggle = (id: string) =>
    setCollapsed((cur) => {
      const next = new Set(cur);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      writeLocal(collapsedKey(notebookId), JSON.stringify([...next]));
      return next;
    });

  const unfiled = shown.filter((s) => !(membership.get(s.id) ?? []).length);

  /** Thả nguồn vào thư mục `target` (null = "Chưa xếp thư mục"): chuyển khỏi thư mục cũ, giữ Ctrl / Alt để chép. */
  const drop = (e: DragEvent, target: string | null) => {
    const raw = e.dataTransfer.getData(DRAG_MIME);
    if (!raw) return;
    e.preventDefault();
    let data: { id: string; from: string | null };
    try {
      data = JSON.parse(raw);
    } catch {
      return;
    }
    const copy = e.ctrlKey || e.altKey || e.metaKey;
    const current = new Set(membership.get(data.id) ?? []);
    if (data.from && !copy) current.delete(data.from);
    if (target) current.add(target);
    void setSourceFolders(data.id, [...current]);
  };

  const sections = folders.map((f) => {
    const ids = new Set(f.source_ids);
    return { folder: f, items: shown.filter((s) => ids.has(s.id)) };
  });
  return (
    <div className="space-y-1">
      {creating && (
        <NewFolderInput
          onCancel={onCreated}
          onSubmit={async (name) => {
            if (await createFolder(name)) onCreated();
          }}
        />
      )}
      {folders.length === 0 && !creating && (
        <p className="rounded-xl border border-dashed border-line px-3 py-3 text-center text-xs leading-relaxed text-fg-3">
          {tr("Chưa có thư mục. Bấm biểu tượng thư mục ở trên → <b>Thêm thư mục mới</b>.", {
            b: (c) => <b className="font-medium">{c}</b>,
          })}
        </p>
      )}
      {sections.map(({ folder, items }, i) =>
        searching && items.length === 0 ? null : (
          <FolderSection
            key={folder.id}
            notebookId={notebookId}
            folder={folder}
            items={items}
            index={i}
            last={i === sections.length - 1}
            open={searching || !collapsed.has(folder.id)}
            onToggle={() => toggle(folder.id)}
            onDrop={(e) => drop(e, folder.id)}
            applyFolders={applyFolders}
            setManyEnabled={setManyEnabled}
            renderRow={renderRow}
          />
        ),
      )}
      {(unfiled.length > 0 || folders.length > 0) && !(searching && unfiled.length === 0) && (
        <FolderSection
          notebookId={notebookId}
          folder={null}
          items={unfiled}
          open={searching || !collapsed.has(UNFILED)}
          onToggle={() => toggle(UNFILED)}
          onDrop={(e) => drop(e, null)}
          applyFolders={applyFolders}
          setManyEnabled={setManyEnabled}
          renderRow={renderRow}
        />
      )}
    </div>
  );
}

function NewFolderInput({ onSubmit, onCancel }: { onSubmit: (name: string) => Promise<void>; onCancel: () => void }) {
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return onCancel();
    setBusy(true);
    await onSubmit(name.trim());
    setBusy(false);
  };
  return (
    <form onSubmit={submit} className="flex items-center gap-1.5 rounded-xl border border-accent/40 bg-accent-soft/30 px-2 py-1.5">
      <FolderPlus className="size-4 shrink-0 text-accent-text" />
      <input
        autoFocus
        value={name}
        maxLength={80}
        onChange={(e) => setName(e.target.value)}
        onKeyDown={(e) => e.key === "Escape" && onCancel()}
        onBlur={() => !name.trim() && onCancel()}
        placeholder={t("Tên thư mục, Enter để tạo")}
        aria-label={t("Tên thư mục mới")}
        className="min-w-0 flex-1 bg-transparent text-[13px] text-fg outline-none placeholder:text-fg-3"
      />
      {busy && <Loader2 className="size-3.5 animate-spin text-accent-text" />}
    </form>
  );
}

function FolderSection({
  notebookId,
  folder,
  items,
  index = 0,
  last,
  open,
  onToggle,
  onDrop,
  applyFolders,
  setManyEnabled,
  renderRow,
}: {
  notebookId: string;
  folder: SourceFolder | null;
  items: Source[];
  index?: number;
  last?: boolean;
  open: boolean;
  onToggle: () => void;
  onDrop: (e: DragEvent) => void;
  applyFolders: (list: SourceFolder[]) => void;
  setManyEnabled: (ids: string[], enabled: boolean) => void;
  renderRow: (s: Source, from: string | null) => React.ReactNode;
}) {
  const [over, setOver] = useState(false);
  const [renaming, setRenaming] = useState(false);
  const ready = items.filter((s) => s.status === "ready");
  const allOn = ready.length > 0 && ready.every((s) => s.enabled);
  const someOn = ready.some((s) => s.enabled);
  const name = folder ? folder.name : t("Chưa xếp thư mục");

  const run = async (call: () => Promise<SourceFolder[]>) => {
    try {
      applyFolders(await call());
    } catch (e) {
      toast((e as Error).message, "error");
    }
  };

  return (
    <section
      onDragOver={(e) => {
        if (!e.dataTransfer.types.includes(DRAG_MIME)) return;
        e.preventDefault();
        e.dataTransfer.dropEffect = e.ctrlKey || e.altKey || e.metaKey ? "copy" : "move";
        setOver(true);
      }}
      onDragLeave={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setOver(false);
      }}
      onDrop={(e) => {
        setOver(false);
        onDrop(e);
      }}
      className={`rounded-xl transition ${over ? "bg-accent-soft/50 ring-2 ring-accent/50" : ""}`}
    >
      <div className="group flex items-center gap-1 rounded-lg px-1 py-1 hover:bg-subtle/60">
        <button
          type="button"
          onClick={onToggle}
          aria-expanded={open}
          className="flex min-w-0 flex-1 cursor-pointer items-center gap-1.5 text-left"
        >
          {open ? <ChevronDown className="size-3.5 shrink-0 text-fg-3" /> : <ChevronRight className="size-3.5 shrink-0 text-fg-3" />}
          <Folder className={`size-4 shrink-0 ${folder ? "text-accent-text" : "text-fg-3"}`} />
          {renaming && folder ? (
            <span className="min-w-0 flex-1" onClick={(e) => e.stopPropagation()}>
              <TitleEditor
                initial={folder.name}
                className="text-[13px]"
                onCancel={() => setRenaming(false)}
                onSave={(n) => {
                  setRenaming(false);
                  if (n.trim() && n !== folder.name) void run(() => api.updateFolder(notebookId, folder.id, { name: n }));
                }}
              />
            </span>
          ) : (
            <span className={`truncate text-[13px] font-semibold ${folder ? "text-fg" : "text-fg-2"}`}>{name}</span>
          )}
          <span className="shrink-0 text-[11px] tabular-nums text-fg-3">{items.length}</span>
        </button>
        {folder && (
          <Popover
            align="right"
            side="bottom"
            trigger={(isOpen, toggle) => (
              <button
                type="button"
                onClick={toggle}
                aria-label={t("Tuỳ chọn thư mục {name}", { name: folder.name })}
                className={`cursor-pointer rounded-lg p-1 text-fg-3 transition hover:bg-muted hover:text-fg ${
                  isOpen ? "bg-muted text-fg" : "opacity-0 group-hover:opacity-100 focus:opacity-100 [@media(hover:none)]:opacity-100"
                }`}
              >
                <MoreVertical className="size-3.5" />
              </button>
            )}
          >
            {(close) => (
              <div className="w-44">
                <MenuItem icon={Pencil} label={t("Đổi tên")} onClick={() => (close(), setRenaming(true))} />
                {index > 0 && (
                  <MenuItem
                    icon={ChevronLeft}
                    iconClass="rotate-90"
                    label={t("Chuyển lên")}
                    onClick={() => (close(), void run(() => api.updateFolder(notebookId, folder.id, { position: index - 1 })))}
                  />
                )}
                {!last && (
                  <MenuItem
                    icon={ChevronLeft}
                    iconClass="-rotate-90"
                    label={t("Chuyển xuống")}
                    onClick={() => (close(), void run(() => api.updateFolder(notebookId, folder.id, { position: index + 1 })))}
                  />
                )}
                <MenuItem
                  icon={Trash2}
                  label={t("Xoá thư mục")}
                  danger
                  onClick={async () => {
                    close();
                    const ok = await askConfirm({
                      title: t("Xoá thư mục “{name}”?", { name: folder.name }),
                      message: t("Chỉ xoá thư mục; các nguồn bên trong vẫn còn trong notebook."),
                      confirmLabel: t("Xoá thư mục"),
                      danger: true,
                    });
                    if (!ok) return;
                    try {
                      await api.deleteFolder(notebookId, folder.id);
                      applyFolders(await api.listFolders(notebookId));
                    } catch (e) {
                      toast((e as Error).message, "error");
                    }
                  }}
                />
              </div>
            )}
          </Popover>
        )}
        {ready.length > 0 && (
          <input
            type="checkbox"
            checked={allOn}
            ref={(el) => {
              if (el) el.indeterminate = someOn && !allOn;
            }}
            onChange={(e) => setManyEnabled(ready.map((s) => s.id), e.target.checked)}
            aria-label={t("Dùng mọi nguồn trong “{name}” khi chat", { name })}
            title={t("Bật / tắt mọi nguồn trong thư mục")}
            className="rb-checkbox mr-2.5 shrink-0"
          />
        )}
      </div>
      {open && (
        <ul className="space-y-0.5 pl-3">
          {items.length ? (
            items.map((s) => renderRow(s, folder?.id ?? null))
          ) : folder ? (
            <li className="mx-2 my-1 rounded-lg border border-dashed border-line px-3 py-2 text-[11px] text-fg-3">
              {t("Kéo nguồn thả vào đây, hoặc dùng ⋮ → Thư mục ở mỗi nguồn.")}
            </li>
          ) : null}
        </ul>
      )}
    </section>
  );
}

// ------------------------------------------------------------------ một nguồn

function SourceRow({
  s,
  from,
  folders,
  memberOf,
  onToggle,
  onOpen,
  onChanged,
  onSetFolders,
  onCreateFolder,
}: {
  s: Source;
  from: string | null;
  folders: SourceFolder[];
  memberOf: string[];
  onToggle: (s: Source, enabled: boolean) => void;
  onOpen: () => void;
  onChanged: () => void;
  onSetFolders: (ids: string[]) => void;
  onCreateFolder: (name: string) => Promise<void>;
}) {
  const [editing, setEditing] = useState(false);
  const [checked, setChecked] = useState(s.enabled);
  const [menuView, setMenuView] = useState<"menu" | "folders">("menu");
  useEffect(() => setChecked(s.enabled), [s.enabled]);
  const processing = s.status === "processing" || s.status === "pending";
  const failed = s.status === "error";

  return (
    <li
      draggable={!editing}
      onDragStart={(e) => {
        e.dataTransfer.setData(DRAG_MIME, JSON.stringify({ id: s.id, from }));
        e.dataTransfer.effectAllowed = "copyMove";
      }}
      className="group rounded-xl transition-colors hover:bg-subtle/70"
    >
      <div className="flex items-center gap-2.5 px-2.5 py-2">
        {processing ? (
          <Loader2 className="size-4 shrink-0 animate-spin text-accent-text" aria-label={t("Đang xử lý")} />
        ) : failed ? (
          <AlertCircle className="size-4 shrink-0 text-danger" aria-label={t("Lỗi")} />
        ) : (
          <SourceIcon type={s.type} url={s.url} />
        )}
        <div className="min-w-0 flex-1">
          {editing ? (
            <TitleEditor
              initial={s.title}
              className="text-[13px]"
              onCancel={() => setEditing(false)}
              onSave={async (title) => {
                setEditing(false);
                await api.updateSource(s.id, { title }).catch((e) => toast((e as Error).message, "error"));
                onChanged();
              }}
            />
          ) : (
            <button
              type="button"
              onClick={onOpen}
              disabled={s.status !== "ready"}
              title={s.title}
              className={`block w-full cursor-pointer truncate text-left text-[13px] font-medium transition disabled:cursor-default ${
                checked ? "text-fg" : "text-fg-2"
              }`}
            >
              {s.title}
            </button>
          )}
          <div className="truncate text-[11px] text-fg-3">
            {processing
              ? s.type === "image" || s.type === "pdf"
                ? t("Đang xử lý (có thể cần AI đọc chữ)…")
                : t("Đang xử lý…")
              : failed
                ? t("Lỗi xử lý")
                : describe(s)}
          </div>
        </div>
        <Popover
          align="right"
          side="bottom"
          trigger={(open, toggle) => (
            <button
              type="button"
              onClick={() => {
                setMenuView("menu");
                toggle();
              }}
              aria-label={t("Tuỳ chọn nguồn")}
              className={`cursor-pointer rounded-lg p-1 text-fg-3 transition hover:bg-muted hover:text-fg ${
                open ? "bg-muted text-fg" : "opacity-0 group-hover:opacity-100 focus:opacity-100 [@media(hover:none)]:opacity-100"
              }`}
            >
              <MoreVertical className="size-3.5" />
            </button>
          )}
        >
          {(close) =>
            menuView === "folders" ? (
              <FolderPicker
                folders={folders}
                memberOf={memberOf}
                onBack={() => setMenuView("menu")}
                onSet={onSetFolders}
                onCreate={onCreateFolder}
              />
            ) : (
              <div className="w-48">
                <MenuItem
                  icon={FolderInput}
                  label={memberOf.length ? t("Thư mục ({n})", { n: memberOf.length }) : t("Thư mục")}
                  onClick={() => setMenuView("folders")}
                  trailing={<ChevronRight className="size-3.5 text-fg-3" />}
                />
                <MenuItem icon={Pencil} label={t("Đổi tên")} onClick={() => { close(); setEditing(true); }} />
                {s.status === "ready" && s.has_file && (
                  <MenuItem
                    icon={HardDrive}
                    label={t("Bỏ file gốc")}
                    onClick={async () => {
                      close();
                      const file = s.original_name || s.title;
                      const first = s.size_bytes
                        ? t("Xoá file \"{name}\" ({size} MB) khỏi máy để tiết kiệm dung lượng.", {
                            name: file,
                            size: fmtNum(s.size_bytes / 1024 / 1024, { minimumFractionDigits: 1, maximumFractionDigits: 1 }),
                          })
                        : t("Xoá file \"{name}\" khỏi máy để tiết kiệm dung lượng.", { name: file });
                      const ok = await askConfirm({
                        title: t("Bỏ file gốc của nguồn này?"),
                        message: `${first} ${t(
                          "Nội dung, trích dẫn và số trang vẫn giữ nguyên; chỉ là bản sao lưu sẽ không còn kèm file gốc.",
                        )}`,
                        confirmLabel: t("Bỏ file gốc"),
                      });
                      if (!ok) return;
                      await api.freeSourceOriginal(s.id).catch((e) => toast((e as Error).message, "error"));
                      onChanged();
                    }}
                  />
                )}
                {failed && (
                  <MenuItem
                    icon={RotateCcw}
                    label={t("Xử lý lại")}
                    onClick={async () => {
                      close();
                      await api.reprocessSource(s.id).catch((e) => toast((e as Error).message, "error"));
                      onChanged();
                    }}
                  />
                )}
                <MenuItem
                  icon={Trash2}
                  label={t("Xoá")}
                  danger
                  onClick={async () => {
                    close();
                    const ok = await askConfirm({
                      title: t("Xoá nguồn tài liệu?"),
                      message: t("Nguồn \"{title}\" sẽ bị gỡ vĩnh viễn khỏi notebook này.", { title: s.title }),
                      confirmLabel: t("Xoá nguồn"),
                      danger: true,
                    });
                    if (!ok) return;
                    await api.deleteSource(s.id).catch((e) => toast((e as Error).message, "error"));
                    onChanged();
                  }}
                />
              </div>
            )
          }
        </Popover>
        <input
          type="checkbox"
          checked={checked}
          disabled={s.status !== "ready"}
          onChange={(e) => {
            setChecked(e.target.checked);
            onToggle(s, e.target.checked);
          }}
          aria-label={t("Dùng nguồn \"{title}\" khi chat", { title: s.title })}
          title={s.status === "ready" ? (s.enabled ? t("Đang dùng khi chat") : t("Không dùng khi chat")) : t("Nguồn chưa sẵn sàng")}
          className="rb-checkbox shrink-0"
        />
      </div>
      {failed && s.error && <p className="px-9 pb-2 text-[11px] leading-snug text-danger">{s.error}</p>}
    </li>
  );
}

/** Menu ⋮ → Thư mục: tick những thư mục chứa nguồn này (được nhiều thư mục), hoặc tạo thư mục mới. */
function FolderPicker({
  folders,
  memberOf,
  onBack,
  onSet,
  onCreate,
}: {
  folders: SourceFolder[];
  memberOf: string[];
  onBack: () => void;
  onSet: (ids: string[]) => void;
  onCreate: (name: string) => Promise<void>;
}) {
  const [creating, setCreating] = useState(folders.length === 0);
  const has = new Set(memberOf);
  return (
    <div className="w-56">
      <button
        type="button"
        role="menuitem"
        onClick={onBack}
        className="mb-1 inline-flex cursor-pointer items-center gap-1 rounded-lg px-1.5 py-1 text-xs font-medium text-fg-3 transition hover:bg-subtle hover:text-fg"
      >
        <ChevronLeft className="size-3.5" /> {t("Thư mục")}
      </button>
      <div className="max-h-60 overflow-y-auto">
        {folders.map((f) => (
          <button
            key={f.id}
            type="button"
            role="menuitemcheckbox"
            aria-checked={has.has(f.id)}
            onClick={() => onSet(has.has(f.id) ? memberOf.filter((x) => x !== f.id) : [...memberOf, f.id])}
            className={menuItem}
          >
            <span
              aria-hidden
              className={`flex size-4 shrink-0 items-center justify-center rounded-[5px] border-[1.5px] ${
                has.has(f.id) ? "border-accent bg-accent" : "border-line-strong"
              }`}
            >
              {has.has(f.id) && <Check className="size-3 text-accent-fg" strokeWidth={3} />}
            </span>
            <span className="truncate">{f.name}</span>
          </button>
        ))}
      </div>
      <div className="mt-1 border-t border-line pt-1">
        {creating ? (
          <NewFolderInput onCancel={() => setCreating(false)} onSubmit={async (name) => { await onCreate(name); setCreating(false); }} />
        ) : (
          <button type="button" role="menuitem" className={menuItem} onClick={() => setCreating(true)}>
            <FolderPlus className="size-3.5 text-fg-3" /> {t("Thư mục mới…")}
          </button>
        )}
      </div>
    </div>
  );
}

function MenuItem({
  icon: Icon,
  label,
  onClick,
  danger,
  iconClass = "",
  trailing,
}: {
  icon: typeof Pencil;
  label: string;
  onClick: () => void;
  danger?: boolean;
  iconClass?: string;
  trailing?: React.ReactNode;
}) {
  return (
    <button
      type="button"
      role="menuitem"
      onClick={onClick}
      className={`flex w-full cursor-pointer items-center gap-2 rounded-lg px-2.5 py-1.5 text-[13px] transition ${
        danger ? "text-danger hover:bg-danger-soft" : "text-fg hover:bg-subtle"
      }`}
    >
      <Icon className={`size-3.5 ${iconClass}`} /> <span className="flex-1 text-left">{label}</span>
      {trailing}
    </button>
  );
}

function describe(s: Source): string {
  const parts: string[] = [];
  if (s.type === "url" && s.url) {
    try {
      parts.push(new URL(s.url).hostname.replace(/^www\./, ""));
    } catch {
      parts.push("Web");
    }
  } else if (TYPE_LABEL[s.type]) {
    parts.push(t(TYPE_LABEL[s.type]));
  }
  if (s.page_count)
    parts.push(
      s.type === "pptx" || s.type === "odp" ? t("{n} slide", { n: s.page_count }) : t("{n} trang", { n: s.page_count }),
    );
  if (s.ocr_model) parts.push("OCR");
  return parts.join(" · ") || t("Sẵn sàng");
}
