import { useEffect, useMemo, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  BookOpenCheck,
  CalendarClock,
  ClipboardCheck,
  Download,
  FileChartColumn,
  FileText,
  Headphones,
  HelpCircle,
  Layers,
  ListTree,
  Loader2,
  Maximize2,
  MessageSquareQuote,
  Minimize2,
  Network,
  NotebookPen,
  Plus,
  Presentation,
  RotateCcw,
  Search,
  SearchX,
  Sparkles,
  Square,
  Trash2,
  TriangleAlert,
  Wand2,
  X,
  Zap,
} from "lucide-react";
import { api } from "../../api/client";
import { keys, useNotes, useSourceGate, useSources } from "../../api/hooks";
import { EV_TEMPLATE_ON_SOURCE } from "../../lib/shortcuts";
import type { Citation, Note, NoteExportFormat, NoteKind, StudioOptions, StudioTaskKey } from "../../api/types";
import { N, fmtDate, t } from "../../i18n";
import { ModelPicker } from "../ai/ModelPicker";
import { useAISelection } from "../ai/useAISelection";
import { AnswerMarkdown, CitationList } from "../chat/MessageView";
import { InlineError } from "../common/Status";
import { Popover } from "../common/Popover";
import { Button, IconButton, PanelToggleButton, askConfirm, toast } from "../common/ui";
import { SourceGateNotice } from "../sources/SourceGateNotice";
import { MindMap } from "./MindMap";
import { MarkdownEditor } from "./MarkdownEditor";
import { QuizView } from "./Quiz";
import { AudioDialog } from "./AudioDialog";
import { AudioNoteView } from "./AudioNote";
import { FlashcardsView } from "./Flashcards";
import { PresentationView } from "./PresentationView";
import { StudioTaskDialog, type StudioDialogKind } from "./StudioTaskDialog";
import { TemplatesDialog } from "./TemplatesDialog";
import { indexNotes, searchNotes } from "./noteSearch";
import { useStudioRun, type StudioRun } from "./useStudioRun";

/**
 * Các ô tác vụ Studio (lưới 2 cột, số ô chẵn; ô rộng "Mẫu prompt" luôn ở cuối). Mọi ô mở hộp thoại hỏi yêu cầu
 * (chủ đề, số câu, nguồn dùng cho lần này...) trước khi chạy - không ô nào chạy ngay, tránh tốn token khi bấm nhầm.
 * "Ôn tập & Câu hỏi" gộp Câu hỏi thường gặp + Hướng dẫn ôn tập. Mục lục chủ đề / Dòng thời gian đã bỏ ở 1.9.11
 * (ghi chú cũ loại đó vẫn mở và hiện bình thường).
 */
const ACTIONS: {
  dialog: StudioDialogKind | "audio";
  label: string;
  hint: string;
  icon: typeof FileText;
}[] = [
  { dialog: "summary", label: N("Tóm tắt nguồn"), hint: N("Ý chính của các nguồn"), icon: FileText },
  { dialog: "review", label: N("Ôn tập & Câu hỏi"), hint: N("FAQ / hướng dẫn ôn theo chủ đề"), icon: BookOpenCheck },
  { dialog: "report", label: N("Báo cáo"), hint: N("Báo cáo chi tiết theo yêu cầu"), icon: FileChartColumn },
  { dialog: "presentation", label: N("Bản trình bày"), hint: N("Slide PowerPoint theo yêu cầu"), icon: Presentation },
  { dialog: "quiz", label: N("Bài kiểm tra"), hint: N("Trắc nghiệm A-B-C-D"), icon: ClipboardCheck },
  { dialog: "mindmap", label: N("Sơ đồ tư duy"), hint: N("Vẽ nhánh ý theo chủ đề"), icon: Network },
  { dialog: "flashcards", label: N("Thẻ ghi nhớ"), hint: N("Hỏi - đáp lật thẻ"), icon: Layers },
  { dialog: "audio", label: N("Tóm tắt âm thanh"), hint: N("Nghe như podcast"), icon: Headphones },
];

const KIND_ICON: Partial<Record<NoteKind, typeof FileText>> = {
  chat: MessageSquareQuote,
  summary: FileText,
  faq: HelpCircle,
  outline: ListTree,
  timeline: CalendarClock,
  study_guide: BookOpenCheck,
  quiz: ClipboardCheck,
  mindmap: Network,
  flashcards: Layers,
  audio: Headphones,
  report: FileChartColumn,
  presentation: Presentation,
  custom: Wand2,
};

const DATE_OPTS: Intl.DateTimeFormatOptions = { dateStyle: "short", timeStyle: "short" };

/** Tải ghi chú về máy (.md / .txt / .docx; Bản trình bày: .pptx). Máy chủ ghép kèm danh sách nguồn trích dẫn. */
export function downloadNote(id: string, format: NoteExportFormat = "md") {
  const a = document.createElement("a");
  a.href = api.noteExportUrl(id, format);
  a.download = "";
  document.body.appendChild(a);
  a.click();
  a.remove();
}

/** Ghi chú mà ô nhập trong hộp thoại là "Yêu cầu" (dặn AI làm gì), không phải "Mô tả chủ đề". */
const REQUEST_KINDS = new Set<NoteKind>(["summary", "report", "presentation", "flashcards", "audio"]);

/** Dạng tải về của ghi chú văn bản (Bản trình bày chỉ tải .pptx; Bài kiểm tra không tải về - không lộ đáp án). */
const TEXT_DOWNLOADS: { format: NoteExportFormat; label: string; hint: string }[] = [
  { format: "md", label: "Markdown (.md)", hint: N("Giữ định dạng, mở bằng Obsidian, Notion, VS Code") },
  { format: "txt", label: N("Văn bản thuần (.txt)"), hint: N("Chữ không định dạng, mở được ở mọi nơi") },
  { format: "docx", label: "Word (.docx)", hint: N("Mở bằng Word, Google Docs, LibreOffice") },
];

function NoteDownload({ note }: { note: Note }) {
  if (note.kind === "quiz") return null;
  if (note.kind === "presentation") {
    return (
      <IconButton label={t("Tải về PowerPoint (.pptx)")} onClick={() => downloadNote(note.id, "pptx")}>
        <Download className="size-4" />
      </IconButton>
    );
  }
  return (
    <Popover
      align="right"
      side="bottom"
      trigger={(open, toggle) => (
        <IconButton label={t("Tải về")} onClick={toggle} aria-haspopup="menu" aria-expanded={open} className={open ? "bg-subtle text-fg" : ""}>
          <Download className="size-4" />
        </IconButton>
      )}
    >
      {(close) => (
        <div className="w-64">
          <p className="px-2.5 pb-1 pt-1 text-[11px] font-semibold uppercase tracking-wider text-fg-3">{t("Tải về dạng")}</p>
          {TEXT_DOWNLOADS.map((d) => (
            <button
              key={d.format}
              type="button"
              role="menuitem"
              onClick={() => {
                close();
                downloadNote(note.id, d.format);
              }}
              className="flex w-full cursor-pointer flex-col items-start rounded-lg px-2.5 py-1.5 text-left transition hover:bg-subtle"
            >
              <span className="text-[13px] font-medium text-fg">{t(d.label)}</span>
              <span className="text-[11px] leading-snug text-fg-3">{t(d.hint)}</span>
            </button>
          ))}
        </div>
      )}
    </Popover>
  );
}

/**
 * Cột Studio: tạo nội dung từ các nguồn đang bật - hoặc các nguồn chọn riêng cho lần chạy (tóm tắt, ôn tập & câu hỏi,
 * báo cáo, bản trình bày, bài kiểm tra, sơ đồ tư duy, thẻ ghi nhớ, tóm tắt âm thanh) và quản lý ghi chú. Kết quả mỗi
 * tác vụ được lưu thành một ghi chú.
 * Ghi chú đang mở có nút "Mở rộng": cột Studio rộng ra phủ cả khung trò chuyện (expanded / onExpand).
 */
export default function StudioPanel({
  notebookId,
  onCite,
  onCollapse,
  onOpenSources,
  sourcesOpen,
  expanded = false,
  onExpand,
}: {
  notebookId: string;
  onCite?: (c: Citation) => void;
  onCollapse?: () => void;
  onOpenSources?: () => void;
  sourcesOpen?: boolean;
  expanded?: boolean;
  onExpand?: (v: boolean) => void;
}) {
  const ai = useAISelection(notebookId, "studio");
  const gate = useSourceGate(notebookId);
  const qc = useQueryClient();
  const notes = useNotes(notebookId);
  const studio = useStudioRun(notebookId);
  const [openId, setOpenId] = useState<string | null>(null);
  const [dialog, setDialog] = useState<StudioDialogKind | "audio" | "templates" | null>(null);
  const [templateSource, setTemplateSource] = useState<{ id: string; title: string } | null>(null);
  const [queryByNotebook, setQueryByNotebook] = useState<{ notebookId: string; query: string }>({ notebookId, query: "" });
  const sources = useSources(notebookId);
  const processing = !!sources.data?.some((s) => s.status === "pending" || s.status === "processing");
  const auto = useQuery({
    queryKey: keys.autoTemplate(notebookId),
    queryFn: () => api.getAutoTemplate(notebookId),
    refetchInterval: (q) => (q.state.data?.template_id && (processing || q.state.data.running > 0) ? 3000 : false),
  });
  const autoRunning = auto.data?.running ?? 0;
  const wasRunning = useRef(0);

  useEffect(() => {
    if (wasRunning.current > autoRunning) void qc.invalidateQueries({ queryKey: keys.notes(notebookId) });
    wasRunning.current = autoRunning;
  }, [autoRunning, notebookId, qc]);

  useEffect(() => {
    const onSource = (e: Event) => {
      const detail = (e as CustomEvent<{ id: string; title: string }>).detail;
      if (!detail?.id) return;
      setTemplateSource(detail);
      setDialog("templates");
    };
    window.addEventListener(EV_TEMPLATE_ON_SOURCE, onSource);
    return () => window.removeEventListener(EV_TEMPLATE_ON_SOURCE, onSource);
  }, []);

  const refresh = () => qc.invalidateQueries({ queryKey: keys.notes(notebookId) });
  const opened = notes.data?.find((n) => n.id === openId);
  const query = queryByNotebook.notebookId === notebookId ? queryByNotebook.query : "";
  const setQuery = (value: string) => setQueryByNotebook({ notebookId, query: value });
  const noteIndex = useMemo(() => indexNotes(notes.data ?? []), [notes.data]);
  const shownNotes = useMemo(() => searchNotes(noteIndex, query), [noteIndex, query]);
  const trimmedQuery = query.trim();
  const filtering = shownNotes.length !== noteIndex.length;

  // Mức suy luận do Studio tự chọn theo tác vụ (Thấp / Vừa / Cao) nên chỉ gửi model.
  const runTask = (key: StudioTaskKey, label: string, modelId?: string, options: StudioOptions = {}) => {
    if (!gate.ready && !options.source_ids?.length) return toast(gate.reason ?? t("Chưa bật nguồn nào. Tích chọn ít nhất 1 nguồn để bắt đầu."), "error");
    const target = (modelId && ai.models?.models.find((m) => m.id === modelId)) || ai.model;
    if (!target) return toast(t("Chưa có API key nào. Mở Cài đặt (biểu tượng bánh răng) → AI & API key và dán key của một hãng AI."), "error");
    if (target.id !== ai.model?.id) ai.selectModel(target);
    void studio.start(key, label, target.id, null, options);
  };

  // Thu gọn chế độ mở rộng khi đóng ghi chú.
  const closeNote = () => {
    setOpenId(null);
    onExpand?.(false);
  };

  const templatesDialog = dialog === "templates" && (
    <TemplatesDialog
      notebookId={notebookId}
      source={templateSource}
      onClose={() => {
        setDialog(null);
        setTemplateSource(null);
      }}
      onRun={(task, label, options) => {
        if (opened) closeNote();
        runTask(task, label, undefined, options);
      }}
    />
  );

  if (opened) {
    return (
      <>
        <NoteEditor
          key={opened.id}
          note={opened}
          onBack={closeNote}
          onCite={onCite}
          onCollapse={expanded ? undefined : onCollapse}
          expanded={expanded}
          onExpand={onExpand}
          onSaved={refresh}
          onDeleted={async () => {
            writeNoteDraft(opened.id, null);
            closeNote();
            await refresh();
            await qc.invalidateQueries({ queryKey: keys.messages(notebookId) });
          }}
        />
        {templatesDialog}
      </>
    );
  }

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="flex h-10 items-center justify-between border-b border-line px-3.5 max-lg:hidden">
        <h2 className="flex items-center gap-2 text-[13px] font-semibold tracking-tight text-fg-2">
          <Sparkles className="size-3.5 text-accent-text" /> {t("Studio")}
        </h2>
        {onCollapse && (
          <PanelToggleButton side="right" label={t("Thu gọn bảng điều khiển studio")} onClick={onCollapse} />
        )}
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto">
        <div className="space-y-2.5 p-3">
          {ai.models && (
            <div className="rounded-xl border border-line/80 bg-subtle/40 p-1">
              <ModelPicker
                data={ai.models}
                value={ai.model}
                onChange={ai.selectModel}
                savedDefaultId={ai.savedModelId}
                onSaveDefault={ai.saveDefault}
                disabled={studio.busy}
                fullWidth
                side="bottom"
              />
            </div>
          )}

          <SourceGateNotice gate={gate} onOpenSources={onOpenSources} sourcesOpen={sourcesOpen} />

          <div className="grid grid-cols-2 gap-1.5">
            {ACTIONS.map(({ dialog: dlg, label, hint, icon: Icon }) => (
              <button
                key={dlg}
                type="button"
                disabled={studio.busy || !ai.model || !gate.ready}
                title={gate.ready ? t(hint) : (gate.reason ?? undefined)}
                onClick={() => setDialog(dlg)}
                className="group flex min-w-0 cursor-pointer flex-col items-start gap-1.5 rounded-xl border border-line/85 bg-raised/60 p-2.5 text-left transition hover:border-accent/55 hover:bg-accent-soft/35 disabled:cursor-not-allowed disabled:opacity-50 disabled:hover:border-line/85 disabled:hover:bg-raised/60"
              >
                <span className="flex size-7 shrink-0 items-center justify-center rounded-lg border border-accent/20 bg-accent-soft/85 text-accent-text transition group-hover:bg-accent group-hover:text-accent-fg">
                  <Icon className="size-3.5" />
                </span>
                <span className="w-full min-w-0">
                  <span className="block truncate text-[13px] font-medium text-fg">{t(label)}</span>
                  <span className="line-clamp-2 block text-[11px] leading-snug text-fg-3">{t(hint)}</span>
                </span>
              </button>
            ))}
            <button
              type="button"
              disabled={studio.busy || !ai.model || !gate.ready}
              title={gate.ready ? t("Chạy mẫu prompt có sẵn hoặc do bạn tự viết") : (gate.reason ?? undefined)}
              onClick={() => setDialog("templates")}
              className="group col-span-2 flex min-w-0 cursor-pointer items-center gap-2.5 rounded-xl border border-dashed border-line-strong/80 bg-raised/40 p-2.5 text-left transition hover:border-accent/55 hover:bg-accent-soft/35 disabled:cursor-not-allowed disabled:opacity-50 disabled:hover:border-line-strong/80 disabled:hover:bg-raised/40"
            >
              <span className="flex size-7 shrink-0 items-center justify-center rounded-lg border border-accent/20 bg-accent-soft/85 text-accent-text transition group-hover:bg-accent group-hover:text-accent-fg">
                <Wand2 className="size-3.5" />
              </span>
              <span className="min-w-0">
                <span className="block truncate text-[13px] font-medium text-fg">{t("Mẫu prompt")}</span>
                <span className="block truncate text-[11px] leading-snug text-fg-3">
                  {t("Phân tích bài báo, phản biện, thuật ngữ… hoặc mẫu của riêng bạn")}
                </span>
              </span>
            </button>
            {auto.data?.template_name && (
              <p className="col-span-2 flex items-center gap-1.5 px-1 text-[11px] text-fg-3" role="status">
                {autoRunning > 0 ? (
                  <Loader2 className="size-3 animate-spin text-accent-text" aria-hidden />
                ) : (
                  <Zap className="size-3 text-accent-text" aria-hidden />
                )}
                <span className="truncate">
                  {autoRunning > 0
                    ? t("Đang chạy mẫu “{name}” cho {n} nguồn mới…", { name: auto.data.template_name, n: autoRunning })
                    : t("Nguồn mới tự chạy mẫu “{name}”", { name: auto.data.template_name })}
                </span>
              </p>
            )}
            {auto.data?.template_name && autoRunning === 0 && auto.data.last_error && (
              <p className="col-span-2 flex items-start gap-1.5 px-1 text-[11px] leading-snug text-warn" role="alert">
                <TriangleAlert className="mt-px size-3 shrink-0" aria-hidden />
                <span>{t("Lần tự chạy gần nhất chưa được: {error}", { error: auto.data.last_error })}</span>
              </p>
            )}
          </div>

          {templatesDialog}
          {dialog === "audio" && (
            <AudioDialog
              notebookId={notebookId}
              onClose={() => setDialog(null)}
              onRun={(task, label, options) => runTask(task, label, undefined, options)}
            />
          )}
          {dialog && dialog !== "audio" && dialog !== "templates" && (
            <StudioTaskDialog
              notebookId={notebookId}
              kind={dialog}
              onClose={() => setDialog(null)}
              onRun={(task, label, options) => runTask(task, label, undefined, options)}
            />
          )}

          {studio.run && (
            <RunCard
              key={studio.run.runId}
              run={studio.run}
              onStop={studio.stop}
              onClose={studio.clear}
              onOpenNote={(id) => {
                studio.clear();
                setOpenId(id);
              }}
              onRetry={(modelId) => runTask(studio.run!.task, studio.run!.title, modelId ?? undefined, studio.run!.options)}
            />
          )}
        </div>

        <div className="border-t border-line p-3">
          <div className="mb-2 flex items-center justify-between px-0.5">
            <h3 className="text-[11px] font-semibold uppercase tracking-wider text-fg-3">{t("Ghi chú đã lưu")}</h3>
            <Button
              size="sm"
              variant="ghost"
              className="h-7 px-2 text-xs"
              onClick={async () => {
                try {
                  const n = await api.createNote(notebookId, { title: t("Ghi chú mới"), content: "" });
                  await refresh();
                  setQuery("");
                  setOpenId(n.id);
                } catch (e) {
                  toast((e as Error).message, "error");
                }
              }}
            >
              <Plus className="size-3.5 text-accent-text" /> {t("Thêm ghi chú")}
            </Button>
          </div>
          {(!!notes.data?.length || !!query) && (
            <label className="relative mb-2 block">
              <Search className="pointer-events-none absolute left-2 top-1/2 size-3.5 -translate-y-1/2 text-fg-3" aria-hidden />
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onKeyDown={(e) => e.key === "Escape" && (setQuery(""), e.currentTarget.blur())}
                placeholder={t("Tìm ghi chú…")}
                aria-label={t("Tìm ghi chú")}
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
          )}
          {filtering && shownNotes.length > 0 && (
            <p className="mb-1.5 px-0.5 text-[10.5px] text-fg-3" role="status">
              {t("Đang hiện {shown}/{n} ghi chú", { shown: shownNotes.length, n: noteIndex.length })}
            </p>
          )}
          {notes.isPending ? (
            <div className="flex justify-center py-6 text-fg-3" role="status" aria-label={t("Đang tải ghi chú")}>
              <Loader2 className="size-4 animate-spin text-accent-text" />
            </div>
          ) : notes.isError ? (
            <InlineError message={t("Không tải được ghi chú. {error}", { error: notes.error.message })} onRetry={() => notes.refetch()} />
          ) : !notes.data?.length ? (
            <p className="rounded-xl border border-dashed border-line bg-subtle/25 px-3.5 py-7 text-center text-xs leading-relaxed text-fg-3">
              {t('Chưa có ghi chú. Bấm một tác vụ ở trên, "Lưu vào ghi chú" dưới câu trả lời, hoặc tự viết ghi chú.')}
            </p>
          ) : shownNotes.length === 0 ? (
            <div className="flex flex-col items-center gap-2 rounded-xl border border-dashed border-line bg-subtle/25 px-3.5 py-6 text-center" role="status">
              <SearchX className="size-5 text-fg-3/70" aria-hidden />
              <p className="text-xs leading-relaxed text-fg-3">
                {t("Không có ghi chú nào khớp “{query}”.", { query: trimmedQuery })}
              </p>
              <Button size="sm" variant="ghost" className="h-7 px-2 text-xs" onClick={() => setQuery("")}>
                {t("Xoá tìm kiếm")}
              </Button>
            </div>
          ) : (
            <ul className="space-y-1.5">
              {shownNotes.map((n) => (
                <li key={n.id}>
                  <button
                    type="button"
                    onClick={() => setOpenId(n.id)}
                    className="w-full cursor-pointer rounded-xl border border-line bg-raised/60 px-3 py-2.5 text-left transition hover:border-line-strong hover:bg-subtle/60"
                  >
                    {/* Chỉ tiêu đề + thời gian: không hé lộ nội dung (đáp án bài kiểm tra, sơ đồ...) ở danh sách. */}
                    <span className="flex items-center gap-1.5 font-serif text-[14.5px] font-medium text-fg">
                      <NoteIcon kind={n.kind} />
                      <span className="truncate">{n.title}</span>
                    </span>
                    <span className="mt-1 block text-[10.5px] text-fg-3">
                      {fmtDate(n.updated_at, DATE_OPTS)}
                      {!n.content.trim() && ` · ${t("(trống)")}`}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}

interface NoteDraft {
  title: string;
  content: string;
}

function readNoteDraft(noteId: string): NoteDraft | null {
  try {
    const raw = localStorage.getItem(`rb-note-draft:${noteId}`);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<NoteDraft>;
    if (typeof parsed.title !== "string" || typeof parsed.content !== "string") return null;
    return { title: parsed.title, content: parsed.content };
  } catch {
    return null;
  }
}

function writeNoteDraft(noteId: string, draft: NoteDraft | null): void {
  try {
    if (draft) localStorage.setItem(`rb-note-draft:${noteId}`, JSON.stringify(draft));
    else localStorage.removeItem(`rb-note-draft:${noteId}`);
  } catch {
    /* trình duyệt chặn lưu trữ */
  }
}

function NoteEditor({
  note,
  onBack,
  onSaved,
  onDeleted,
  onCite,
  onCollapse,
  expanded = false,
  onExpand,
}: {
  note: Note;
  onBack: () => void;
  onSaved: () => void;
  onDeleted: () => void;
  onCite?: (c: Citation) => void;
  onCollapse?: () => void;
  expanded?: boolean;
  onExpand?: (v: boolean) => void;
}) {
  const initialDraft = useMemo(() => readNoteDraft(note.id), [note.id]);
  const [title, setTitle] = useState(initialDraft?.title ?? note.title);
  const [content, setContent] = useState(initialDraft?.content ?? note.content);
  const [editing, setEditing] = useState(
    (note.kind === "manual" && !note.content) || Boolean(initialDraft && initialDraft.content !== note.content),
  );
  const [saving, setSaving] = useState(false);
  const dirty = title !== note.title || content !== note.content;

  useEffect(() => {
    if (dirty) writeNoteDraft(note.id, { title, content });
    else writeNoteDraft(note.id, null);
  }, [note.id, title, content, dirty]);

  useEffect(() => {
    if (!dirty) return;
    const warn = (e: BeforeUnloadEvent) => {
      e.preventDefault();
      e.returnValue = "";
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);

  const save = async () => {
    if (!title.trim()) return toast(t("Tiêu đề không được để trống"), "error");
    setSaving(true);
    try {
      await api.updateNote(note.id, { title, content });
      writeNoteDraft(note.id, null);
      onSaved();
      setEditing(false);
      toast(t("Đã lưu ghi chú"));
    } catch (e) {
      toast((e as Error).message, "error");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="flex items-center gap-1 border-b border-line px-2.5 py-2">
        <IconButton
          label={t("Quay lại")}
          onClick={async () => {
            if (dirty) {
              const ok = await askConfirm({
                title: t("Bỏ thay đổi chưa lưu?"),
                message: t("Nội dung bạn vừa chỉnh sửa trong ghi chú này chưa được lưu lại."),
                confirmLabel: t("Bỏ thay đổi"),
                danger: true,
              });
              if (!ok) return;
              writeNoteDraft(note.id, null);
            }
            onBack();
          }}
        >
          <ArrowLeft className="size-4" />
        </IconButton>
        <input
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          maxLength={200}
          aria-label={t("Tiêu đề ghi chú")}
          className="min-w-0 flex-1 rounded-lg bg-transparent px-2 py-1 font-serif text-[15.5px] font-medium text-fg outline-none transition hover:bg-subtle focus:bg-subtle"
        />
        {onExpand && (
          <span className="max-lg:hidden">
            <IconButton
              label={expanded ? t("Thu gọn ghi chú") : t("Mở rộng ghi chú (to ngang khung trò chuyện)")}
              onClick={() => onExpand(!expanded)}
              className={expanded ? "text-accent-text" : ""}
            >
              {expanded ? <Minimize2 className="size-4" /> : <Maximize2 className="size-4" />}
            </IconButton>
          </span>
        )}
        <NoteDownload note={note} />
        <IconButton
          label={t("Xoá ghi chú")}
          onClick={async () => {
            const ok = await askConfirm({
              title: t("Xoá ghi chú?"),
              message: t('Ghi chú "{title}" sẽ bị xoá vĩnh viễn.', { title: note.title }),
              confirmLabel: t("Xoá ghi chú"),
              danger: true,
            });
            if (!ok) return;
            await api.deleteNote(note.id).catch((e) => toast((e as Error).message, "error"));
            onDeleted();
          }}
        >
          <Trash2 className="size-4" />
        </IconButton>
        {onCollapse && (
          <span className="max-lg:hidden">
            <PanelToggleButton side="right" label={t("Thu gọn bảng điều khiển studio")} onClick={onCollapse} />
          </span>
        )}
      </div>
      <div className={`min-h-0 flex-1 overflow-y-auto p-4 ${expanded ? "sm:px-8" : ""}`}>
        {!editing && (
          <p className="mb-3 text-[11px] text-fg-3">
            {t("Cập nhật {date}", { date: fmtDate(note.updated_at, DATE_OPTS) })}
            {note.meta?.topic ? (
              <>
                {" · "}
                {REQUEST_KINDS.has(note.kind)
                  ? t("Yêu cầu: {topic}", { topic: note.meta.topic })
                  : t("Chủ đề: {topic}", { topic: note.meta.topic })}
              </>
            ) : null}
          </p>
        )}
        {editing ? (
          <MarkdownEditor value={content} onChange={setContent} placeholder={t("Viết ghi chú (hỗ trợ Markdown)…")} />
        ) : content.trim() ? (
          <div className={expanded ? "mx-auto max-w-4xl" : ""}>
            {note.kind === "mindmap" ? (
              <MindMap content={content} title={note.title} height={expanded ? "calc(100dvh - 15rem)" : 440} />
            ) : note.kind === "quiz" ? (
              <QuizView content={content} citations={note.citations} onCite={onCite} />
            ) : note.kind === "flashcards" ? (
              <FlashcardsView content={content} citations={note.citations} onCite={onCite} />
            ) : note.kind === "audio" ? (
              <AudioNoteView note={note} onCite={onCite} onChanged={onSaved} />
            ) : note.kind === "presentation" ? (
              <PresentationView
                note={note}
                content={content}
                citations={note.citations}
                onCite={onCite}
                onDownload={() => downloadNote(note.id, "pptx")}
                onChanged={onSaved}
                expanded={expanded}
              />
            ) : (
              <AnswerMarkdown content={content} citations={note.citations} onCite={onCite} />
            )}
            {note.citations && note.citations.length > 0 && <CitationList citations={note.citations} onCite={onCite} />}
          </div>
        ) : (
          <p className="text-sm text-fg-3">{t("(Ghi chú trống)")}</p>
        )}
      </div>
      <div className="flex justify-end gap-2 border-t border-line bg-subtle/25 px-3.5 py-2.5">
        {editing ? (
          <>
            <Button
              size="sm"
              variant="ghost"
              onClick={() => {
                setContent(note.content);
                setTitle(note.title);
                setEditing(false);
              }}
            >
              {t("Huỷ")}
            </Button>
            <Button size="sm" variant="primary" disabled={saving || !dirty} onClick={save}>
              {t("Lưu")}
            </Button>
          </>
        ) : (
          <>
            {dirty && (
              <Button size="sm" variant="primary" disabled={saving} onClick={save}>
                {t("Lưu tiêu đề")}
              </Button>
            )}
            <Button size="sm" onClick={() => setEditing(true)}>
              {t("Sửa nội dung")}
            </Button>
          </>
        )}
      </div>
    </div>
  );
}

function NoteIcon({ kind }: { kind: NoteKind }) {
  const Icon = KIND_ICON[kind] ?? NotebookPen;
  return <Icon className={`size-3.5 shrink-0 font-sans ${kind === "manual" ? "text-fg-3" : "text-accent-text"}`} />;
}

/** Tiến trình 0-100 và dòng chữ mô tả. KHÔNG dựa vào nội dung chữ AI viết ra (không hé lộ kết quả). */
function runProgress(run: StudioRun): { pct: number | null; message: string } {
  const p = run.progress;
  const multi = run.strategy === "map_reduce";
  // Nguồn dài: đọc từng phần chiếm 80% thanh, gộp + viết kết quả 20% còn lại.
  const readShare = multi ? 80 : 0;
  if (run.stage === "connecting" || !p) {
    return { pct: null, message: multi ? t("Đang chuẩn bị {n} phần nguồn…", { n: run.parts }) : t("Đang chuẩn bị nguồn…") };
  }
  if (run.stage === "map") {
    return { pct: Math.round((p.done / Math.max(1, p.total)) * readShare), message: p.message };
  }
  if (run.stage === "reduce") return { pct: readShare + 5, message: p.message };
  // Bản trình bày giao diện Tuỳ chỉnh: AI thiết kế màu / phông trước khi viết slide.
  if (run.stage === "design") return { pct: null, message: p.message };
  // Tóm tắt âm thanh: viết kịch bản (tới 40%), đọc thành giọng (40-95%), nén MP3.
  if (run.task === "audio") {
    if (run.stage === "audio") return { pct: 40 + Math.round((p.done / Math.max(1, p.total)) * 55), message: p.message };
    if (run.stage === "encode") return { pct: 97, message: p.message };
    return { pct: null, message: t("Đang viết kịch bản…") };
  }
  // Bước viết: bài kiểm tra / thẻ ghi nhớ đếm được số câu / thẻ đã soạn (chỉ đếm, không hiện nội dung).
  if ((run.task === "quiz" || run.task === "flashcards") && run.options.count) {
    const done = Math.min(run.options.count, run.quizDone);
    const share = 100 - readShare;
    const quiz = run.task === "quiz";
    const vars = { done, total: run.options.count };
    return {
      pct: readShare + Math.round((done / run.options.count) * share),
      message: done
        ? quiz
          ? t("Đang soạn câu {done}/{total}…", vars)
          : t("Đang soạn thẻ {done}/{total}…", vars)
        : quiz
          ? t("Đang soạn câu hỏi…")
          : t("Đang soạn thẻ…"),
    };
  }
  // Bản trình bày: đếm số slide đã soạn (tiêu đề "## " trong luồng chữ, không hiện nội dung).
  if (run.task === "presentation" && run.options.count) {
    const done = Math.min(run.options.count, run.quizDone);
    const share = 100 - readShare;
    return {
      pct: readShare + Math.round((done / run.options.count) * share),
      message: done
        ? t("Đang soạn slide {done}/{total}…", { done, total: run.options.count })
        : t("Đang soạn slide…"),
    };
  }
  if (run.task === "report") return { pct: null, message: t("Đang viết báo cáo…") };
  return { pct: null, message: run.task === "mindmap" ? t("Đang vẽ sơ đồ…") : t("Đang viết kết quả…") };
}

function RunCard({
  run,
  onStop,
  onClose,
  onOpenNote,
  onRetry,
}: {
  run: StudioRun;
  onStop: () => void;
  onClose: () => void;
  onOpenNote: (id: string) => void;
  onRetry: (modelId: string | null) => void;
}) {
  const running = run.status === "running";
  const raw = runProgress(run);
  const best = useRef(0);
  if (raw.pct !== null) best.current = Math.max(best.current, raw.pct);
  const progress = raw.pct === null ? raw : { ...raw, pct: best.current };
  return (
    <div className="rounded-xl border border-line bg-subtle/50 p-3" aria-live="polite">
      <div className="flex items-center gap-2">
        {running ? (
          <Loader2 className="size-4 animate-spin text-accent-text" />
        ) : run.status === "error" ? (
          <TriangleAlert className="size-4 text-danger" />
        ) : (
          <Sparkles className="size-4 text-accent-text" />
        )}
        <span className="min-w-0 flex-1 truncate text-[13.5px] font-medium text-fg">{run.title}</span>
        {running ? (
          <Button size="sm" variant="ghost" onClick={onStop}>
            <Square className="size-3 fill-current" /> {t("Dừng")}
          </Button>
        ) : (
          <IconButton label={t("Đóng")} onClick={onClose}>
            <X className="size-4" />
          </IconButton>
        )}
      </div>

      {/* Đang chạy: chỉ hiện tiến trình. Nội dung được lưu thẳng vào ghi chú, không xem trước ở đây. */}
      {running && (
        <div className="mt-2.5" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={progress.pct ?? undefined}>
          <div className="h-1.5 overflow-hidden rounded-full bg-muted">
            {progress.pct === null ? (
              <div key="indeterminate" className="rb-indeterminate h-full w-1/3 rounded-full bg-accent" />
            ) : (
              <div
                key="determinate"
                className="h-full rounded-full bg-accent transition-[width] duration-500"
                style={{ width: `${Math.max(4, progress.pct)}%` }}
              />
            )}
          </div>
          <div className="mt-1 flex items-center justify-between gap-2 text-[11px] text-fg-2">
            <span className="truncate">{progress.message}</span>
            {progress.pct !== null && <span className="shrink-0 tabular-nums text-fg-3">{progress.pct}%</span>}
          </div>
        </div>
      )}

      {run.status === "error" && run.error && (
        <div className="mt-2.5 rounded-xl border border-danger-line bg-danger-soft px-3 py-2 text-xs text-danger">
          {run.error.message}
          {run.error.retry && run.error.alternatives.length > 0 && (
            <div className="mt-1.5 flex flex-wrap items-center gap-1">
              <span>{t("Thử lại bằng:")}</span>
              {run.error.alternatives.map((a) => (
                <button
                  key={a.id}
                  type="button"
                  onClick={() => onRetry(a.id)}
                  className="inline-flex cursor-pointer items-center gap-1 rounded-lg border border-danger-line bg-raised px-2 py-0.5 font-medium transition hover:brightness-95"
                >
                  <RotateCcw className="size-3" /> {a.label}
                </button>
              ))}
            </div>
          )}
        </div>
      )}
      {run.status === "stopped" && <p className="mt-2 text-xs text-warn">{t("Đã dừng. Kết quả chưa được lưu.")}</p>}

      {run.status === "done" && (
        <div className="mt-2.5 flex items-center justify-between gap-2">
          <span className="text-xs text-fg-2">{t("Đã lưu vào danh sách ghi chú")}</span>
          {run.noteId && (
            <Button size="sm" variant="primary" onClick={() => onOpenNote(run.noteId!)}>
              {t("Mở ghi chú")}
            </Button>
          )}
        </div>
      )}
    </div>
  );
}
