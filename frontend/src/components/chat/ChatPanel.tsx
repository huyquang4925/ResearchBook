import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowUp,
  BrainCircuit,
  Info,
  Loader2,
  MessageSquare,
  MessageSquarePlus,
  Pencil,
  Plus,
  Square,
  Trash2,
  TriangleAlert,
} from "lucide-react";
import { useQueryClient } from "@tanstack/react-query";
import { api } from "../../api/client";
import { EV_FOCUS_CHAT } from "../../lib/shortcuts";
import { keys, useChatSessions, useMessages, useSourceGate, useUpdateNotebook } from "../../api/hooks";
import type {
  ChatMessage,
  ChatSession,
  Citation,
  ContextEstimate,
  ModelsResponse,
  Notebook,
  RetrievalMode,
} from "../../api/types";
import { fmtDate, t } from "../../i18n";
import { nbTitle } from "../../lib/notebookTitle";
import { ModelPicker, ReasoningPicker } from "../ai/ModelPicker";
import { useAISelection } from "../ai/useAISelection";
import { ChatConfigButton } from "./ChatConfigDialog";
import { ChatSessionMenu, sessionLabel } from "./ChatSessions";
import { InlineError } from "../common/Status";
import { askConfirm, toast } from "../common/ui";
import { useSettingsFrom } from "../common/SettingsLink";
import { SourceGateNotice } from "../sources/SourceGateNotice";
import { DescriptionDialog } from "../notebook/NotebookSettingsDialogs";
import { EmojiButton } from "../common/EmojiButton";
import {
  AnswerActions,
  AnswerMarkdown,
  CitationList,
  ErrorBox,
  StoppedNotice,
  Suggestions,
  ThinkingBlock,
  TranslatedQueryNote,
} from "./MessageView";
import { useChatStream, type LiveAnswer } from "./useChatStream";

interface Props {
  /** Để hiện mô tả notebook ở khung trống (chưa hỏi gì). */
  notebook?: Notebook;
  notebookId: string;
  onCite?: (c: Citation) => void;
  onOpenSources?: () => void;
  sourcesOpen?: boolean;
}

function readChatDraft(key: string): string {
  try {
    return localStorage.getItem(key) ?? "";
  } catch {
    return "";
  }
}

function writeChatDraft(key: string, value: string): void {
  try {
    if (value) localStorage.setItem(key, value);
    else localStorage.removeItem(key);
  } catch {
    /* trình duyệt chặn lưu trữ */
  }
}

const chatDraftKey = (notebookId: string, sessionId: string | null) => `rb-chat-draft:${notebookId}:${sessionId ?? "new"}`;

export default function ChatPanel({ notebook, notebookId, onCite, onOpenSources, sourcesOpen }: Props) {
  const qc = useQueryClient();
  const sessions = useChatSessions(notebookId);
  const [pickedSession, setPickedSession] = useState<string | null>(null);
  const sessionList = sessions.data ?? [];
  const activeSession = pickedSession === "" ? null : (pickedSession ?? sessionList[0]?.id ?? null);
  useEffect(() => {
    setPickedSession(null);
  }, [notebookId]);
  useEffect(() => {
    if (!pickedSession || !sessions.data || sessions.isFetching) return;
    if (!sessions.data.some((s) => s.id === pickedSession)) setPickedSession(null);
  }, [pickedSession, sessions.data, sessions.isFetching]);
  const messages = useMessages(notebookId, activeSession, !sessions.isPending);
  const ai = useAISelection(notebookId, "chat");
  const gate = useSourceGate(notebookId);
  const settingsFrom = useSettingsFrom();
  const draftKey = chatDraftKey(notebookId, activeSession);
  const [input, setInput] = useState(() => readChatDraft(draftKey));
  const lastDraftKeyRef = useRef(draftKey);
  useEffect(() => {
    if (lastDraftKeyRef.current !== draftKey) {
      lastDraftKeyRef.current = draftKey;
      setInput(readChatDraft(draftKey));
    } else {
      writeChatDraft(draftKey, input);
    }
  }, [draftKey, input]);
  const { live, send, stop, busy } = useChatStream(
    notebookId,
    setPickedSession,
    (question, sessionId) => restoreQuestion(question, sessionId),
  );
  const restoreQuestion = (question: string, sessionId: string | null) => {
    const key = chatDraftKey(notebookId, sessionId);
    if (key === draftKey) setInput((cur) => (cur.trim() ? cur : question));
    else if (!readChatDraft(key).trim()) writeChatDraft(key, question);
  };
  const visibleLive =
    live && (live.sessionId === null ? activeSession === null : live.sessionId === activeSession)
      ? live
      : null;
  /** Không gửi được khi đang trả lời hoặc chưa có nguồn đang bật nào dùng được. */
  const blocked = busy || !gate.ready;
  const inputRef = useRef<HTMLTextAreaElement>(null);
  // Phím C / Alt+C (components/common/Shortcuts.tsx): tới ô đặt câu hỏi (đợi một nhịp nếu vừa đổi tab trên điện thoại).
  useEffect(() => {
    const focus = () => window.setTimeout(() => inputRef.current?.focus(), 80);
    window.addEventListener(EV_FOCUS_CHAT, focus);
    return () => window.removeEventListener(EV_FOCUS_CHAT, focus);
  }, []);
  const [mode, setMode] = useState<RetrievalMode>("auto");
  const [estimate, setEstimate] = useState<ContextEstimate | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const stickToBottomRef = useRef(true);
  const [showJumpToLatest, setShowJumpToLatest] = useState(false);

  const onScroll = () => {
    const el = scrollRef.current;
    if (!el) return;
    const atBottom = el.scrollHeight - el.scrollTop - el.clientHeight <= 80;
    stickToBottomRef.current = atBottom;
    setShowJumpToLatest(!atBottom);
  };

  const jumpToLatest = () => {
    stickToBottomRef.current = true;
    setShowJumpToLatest(false);
    bottomRef.current?.scrollIntoView({ block: "end" });
  };

  // Ước lượng context khi đổi model / chế độ (chỉ hiện cảnh báo khi vượt ngưỡng hoặc chạm ngân sách).
  useEffect(() => {
    if (!ai.model) return;
    let cancelled = false;
    api
      .contextEstimate(notebookId, { model: ai.model.id, retrieval_mode: mode, session_id: activeSession })
      .then((r) => !cancelled && setEstimate(r))
      .catch(() => !cancelled && setEstimate(null));
    return () => {
      cancelled = true;
    };
  }, [notebookId, ai.model, mode, messages.data?.length, activeSession]);

  // Có hội thoại: cuộn xuống tin mới nhất khi người dùng đang ở cuối. Chưa hỏi gì: giữ ở đầu để thấy biểu tượng, tên, mô tả.
  const hasConversation = (messages.data?.length ?? 0) > 0 || !!visibleLive;
  useEffect(() => {
    stickToBottomRef.current = true;
    setShowJumpToLatest(false);
  }, [notebookId, activeSession]);
  useEffect(() => {
    if (hasConversation && stickToBottomRef.current) {
      bottomRef.current?.scrollIntoView({ block: "end" });
    }
  }, [hasConversation, activeSession, messages.data?.length, visibleLive?.content, visibleLive?.thinking, visibleLive?.status]);

  const ask = async (question: string) => {
    const q = question.trim();
    if (!q || blocked || !ai.model) return;
    let sessionId = activeSession;
    if (!sessionId && sessions.data) {
      try {
        const created = await api.createChatSession(notebookId);
        qc.setQueryData<ChatSession[]>(keys.chatSessions(notebookId), (cur) => [created, ...(cur ?? [])]);
        writeChatDraft(chatDraftKey(notebookId, created.id), readChatDraft(draftKey));
        writeChatDraft(draftKey, "");
        setPickedSession(created.id);
        sessionId = created.id;
      } catch (e) {
        toast((e as Error).message, "error");
        restoreQuestion(q, null);
        return;
      }
    }
    stickToBottomRef.current = true;
    setShowJumpToLatest(false);
    void send({
      question: q,
      model: ai.model.id,
      reasoning_level: ai.reasoning,
      retrieval_mode: mode,
      session_id: sessionId,
    });
  };

  const submit = () => {
    if (!input.trim() || blocked || !ai.model) return;
    const q = input;
    setInput("");
    writeChatDraft(draftKey, "");
    void ask(q);
  };

  const saveNote = async (messageId: string) => {
    try {
      await api.saveMessageAsNote(messageId);
      toast(t("Đã lưu vào ghi chú"));
      await qc.invalidateQueries({ queryKey: keys.messages(notebookId) });
      await qc.invalidateQueries({ queryKey: keys.notes(notebookId) });
    } catch (e) {
      toast((e as Error).message, "error");
    }
  };

  const retry = (questionId: string, question: string, modelId: string | null) => {
    if (busy) return;
    if (!gate.ready) return toast(gate.reason ?? t("Chưa bật nguồn nào. Tích chọn ít nhất 1 nguồn để bắt đầu."), "error");
    const target = (modelId && ai.models?.models.find((x) => x.id === modelId)) || ai.model;
    if (!target) return;
    if (target.id !== ai.model?.id) ai.selectModel(target);
    stickToBottomRef.current = true;
    setShowJumpToLatest(false);
    void send({
      question,
      model: target.id,
      reasoning_level: ai.levelFor(target),
      retrieval_mode: mode,
      retry_of: questionId,
      session_id: activeSession,
    });
  };

  const refreshSessions = async () => {
    await qc.invalidateQueries({ queryKey: keys.chatSessions(notebookId) });
    await qc.invalidateQueries({ queryKey: keys.messages(notebookId) });
  };

  const clear = async () => {
    if (!activeSession) return;
    const ok = await askConfirm({
      title: t("Xoá các tin nhắn?"),
      message: t("Xoá mọi tin nhắn trong cuộc trò chuyện “{title}”? Các cuộc trò chuyện khác không bị ảnh hưởng.", {
        title: sessionLabel(sessionList.find((s) => s.id === activeSession)),
      }),
      confirmLabel: t("Xoá tin nhắn"),
      danger: true,
    });
    if (!ok) return;
    try {
      await api.clearMessages(notebookId, activeSession);
    } catch (e) {
      toast((e as Error).message, "error");
    }
    await refreshSessions();
  };

  const newSession = () => {
    if (busy) return;
    setPickedSession("");
    setInput("");
    window.setTimeout(() => inputRef.current?.focus(), 50);
  };

  const renameSession = async (id: string, title: string) => {
    try {
      await api.renameChatSession(notebookId, id, title);
      await qc.invalidateQueries({ queryKey: keys.chatSessions(notebookId) });
    } catch (e) {
      toast((e as Error).message, "error");
    }
  };

  const deleteSession = async (s: ChatSession) => {
    const ok = await askConfirm({
      title: t("Xoá cuộc trò chuyện?"),
      message: t("Xoá cuộc trò chuyện “{title}” và mọi tin nhắn trong đó? Ghi chú đã lưu từ cuộc trò chuyện này vẫn được giữ.", {
        title: sessionLabel(s),
      }),
      confirmLabel: t("Xoá cuộc trò chuyện||xoá hẳn phiên"),
      danger: true,
    });
    if (!ok) return;
    try {
      await api.deleteChatSession(notebookId, s.id);
      writeChatDraft(chatDraftKey(notebookId, s.id), "");
      if (s.id === activeSession) setPickedSession(null);
    } catch (e) {
      toast((e as Error).message, "error");
    }
    await refreshSessions();
  };

  const history = messages.data ?? [];
  const hiddenIds = new Set(
    [visibleLive?.messageId, visibleLive?.retryOf ? null : visibleLive?.userMessageId].filter(Boolean) as string[],
  );
  const shown = history.filter((m) => !hiddenIds.has(m.id));
  const questionText = new Map(history.filter((m) => m.role === "user").map((m) => [m.id, m.content]));
  const lastAnswerId = visibleLive ? null : [...shown].reverse().find((m) => m.role === "assistant")?.id;
  const latestAnswerFor = new Map<string, string>();
  for (const m of history) if (m.role === "assistant" && m.reply_to) latestAnswerFor.set(m.reply_to, m.id);

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="flex h-10 items-center justify-between border-b border-line px-4 max-lg:h-auto max-lg:justify-end max-lg:border-0 max-lg:py-1">
        <h2 className="flex items-center gap-2 text-[13px] font-semibold tracking-tight text-fg-2 max-lg:hidden">
          <MessageSquare className="size-3.5 text-accent-text" /> {t("Trò chuyện")}
        </h2>
        <div className="flex min-w-0 items-center gap-0.5">
          {sessionList.length > 0 && (
            <ChatSessionMenu
              sessions={sessionList}
              activeId={activeSession}
              disabled={busy}
              onSelect={setPickedSession}
              onNew={newSession}
              onRename={renameSession}
              onDelete={deleteSession}
            />
          )}
          <button
            type="button"
            onClick={newSession}
            disabled={busy || (activeSession === null && !visibleLive)}
            title={t("Cuộc trò chuyện mới")}
            aria-label={t("Cuộc trò chuyện mới")}
            className="cursor-pointer rounded-lg p-1.5 text-fg-3 transition hover:bg-subtle hover:text-fg disabled:opacity-40"
          >
            <MessageSquarePlus className="size-3.5" />
          </button>
          <ChatConfigButton notebookId={notebookId} disabled={busy} />
          {history.length > 0 && (
            <button
              type="button"
              onClick={clear}
              disabled={busy}
              title={t("Xoá cuộc trò chuyện")}
              aria-label={t("Xoá cuộc trò chuyện")}
              className="cursor-pointer rounded-lg p-1.5 text-fg-3 transition hover:bg-subtle hover:text-fg disabled:opacity-40"
            >
              <Trash2 className="size-3.5" />
            </button>
          )}
        </div>
      </div>

      <div ref={scrollRef} onScroll={onScroll} className="relative min-h-0 flex-1 overflow-y-auto px-4 py-5 sm:px-6">
        <div className="mx-auto flex min-h-full w-full max-w-5xl flex-col">
          {sessions.isPending || messages.isPending ? (
            <div className="my-auto flex justify-center py-10 text-fg-3" role="status" aria-label={t("Đang tải cuộc trò chuyện")}>
              <Loader2 className="size-5 animate-spin text-accent-text" />
            </div>
          ) : messages.isError ? (
            <InlineError
              className="my-auto"
              message={t("Không tải được cuộc trò chuyện. {error}", { error: messages.error.message })}
              onRetry={() => messages.refetch()}
            />
          ) : shown.length === 0 && !visibleLive ? (
            // Chưa hỏi gì: biểu tượng, tên, ngày tạo và mô tả notebook.
            notebook ? <NotebookHero nb={notebook} roomy className="pb-6 pt-2 sm:pt-6" /> : null
          ) : (
            <div className="space-y-7">
              {/* Đã có hội thoại: biểu tượng + mô tả vẫn ở đầu cuộc trò chuyện (cuộn lên là thấy). */}
              {notebook && <NotebookHero nb={notebook} className="border-b border-line/70 pb-7 pt-2 sm:pt-6" />}
              {shown.map((m) =>
                m.role === "user" ? (
                  <UserBubble key={m.id} text={m.content} />
                ) : (
                  <AssistantMessage
                    key={m.id}
                    m={m}
                    onCite={onCite}
                    onRetry={
                      m.status === "error" && m.reply_to && latestAnswerFor.get(m.reply_to) === m.id
                        ? (modelId) => retry(m.reply_to!, questionText.get(m.reply_to!) ?? "", modelId)
                        : undefined
                    }
                    alternatives={alternativesFor(ai.models, m.model_id)}
                    onSaveNote={() => saveNote(m.id)}
                    onAsk={m.id === lastAnswerId ? ask : undefined}
                    busy={blocked}
                  />
                ),
              )}
              {visibleLive && (
                <LiveView
                  live={visibleLive}
                  onCite={onCite}
                  onRetry={(modelId) =>
                    visibleLive.userMessageId && retry(visibleLive.userMessageId, visibleLive.question, modelId)
                  }
                />
              )}
            </div>
          )}
          <div ref={bottomRef} />
        </div>
      </div>

      <div className="px-4 pb-3.5 pt-1 sm:px-6">
        <div className="mx-auto w-full max-w-5xl">
          {showJumpToLatest && hasConversation && (
            <div className="mb-2 flex justify-center">
              <button
                type="button"
                onClick={jumpToLatest}
                className="cursor-pointer rounded-full border border-line-strong bg-raised px-3 py-1 text-xs font-medium text-fg-2 shadow-sm transition hover:bg-subtle hover:text-fg"
              >
                {t("Xuống tin mới nhất")}
              </button>
            </div>
          )}
          <SourceGateNotice gate={gate} onOpenSources={onOpenSources} sourcesOpen={sourcesOpen} className="mb-2" />
          {estimate?.budget?.message && (
            <div
              role="alert"
              className={`mb-2 flex items-start gap-1.5 rounded-xl border px-3 py-2 text-xs ${
                estimate.budget.blocked
                  ? "border-danger-line bg-danger-soft text-danger"
                  : "border-warn-line bg-warn-soft text-warn"
              }`}
            >
              <TriangleAlert className="mt-px size-3.5 shrink-0" />
              <span>
                {estimate.budget.message}{" "}
                <Link to="/settings?tab=usage" state={settingsFrom} className="font-medium underline">
                  {t("Xem chi phí")}
                </Link>
              </span>
            </div>
          )}
          {estimate && estimate.status !== "ok" && (
            <ContextWarning
              estimate={estimate}
              onSearch={() => setMode("search")}
              onModel={(id) => {
                const m = ai.models?.models.find((x) => x.id === id);
                if (m) ai.selectModel(m);
              }}
            />
          )}
          <div className="rb-composer rounded-2xl border border-line-strong/80 bg-raised transition focus-within:border-accent/75 focus-within:ring-3 focus-within:ring-accent-soft">
            <textarea
              ref={inputRef}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                  e.preventDefault();
                  submit();
                }
              }}
              rows={2}
              maxLength={8000}
              placeholder={gate.ready ? t("Hỏi về các nguồn của bạn…") : t("Bật ít nhất 1 nguồn để đặt câu hỏi…")}
              className="block max-h-48 min-h-[3.25rem] w-full resize-y rounded-t-2xl bg-transparent px-4 pt-3 text-[14.5px] leading-relaxed text-fg outline-none placeholder:text-fg-3"
            />
            <div className="flex items-center gap-1 px-2.5 pb-2.5 pt-1">
              {ai.models && (
                <ModelPicker
                  data={ai.models}
                  value={ai.model}
                  onChange={ai.selectModel}
                  savedDefaultId={ai.savedModelId}
                  onSaveDefault={ai.saveDefault}
                  disabled={busy}
                />
              )}
              <ReasoningPicker model={ai.model} value={ai.reasoning} onChange={ai.selectLevel} disabled={busy} />
              {mode !== "auto" && (
                <button
                  type="button"
                  onClick={() => setMode("auto")}
                  title={t("Bấm để về chế độ tự động")}
                  className="cursor-pointer rounded-lg border border-line bg-subtle px-2 py-0.5 text-[11px] text-fg-2 transition hover:bg-muted"
                >
                  {mode === "search" ? t("Chỉ đoạn liên quan") : t("Toàn bộ nguồn")} ×
                </button>
              )}
              <div className="ml-auto">
                {busy ? (
                  <button
                    type="button"
                    onClick={stop}
                    title={t("Dừng")}
                    aria-label={t("Dừng")}
                    className="flex size-8 cursor-pointer items-center justify-center rounded-xl bg-fg text-surface transition hover:opacity-90"
                  >
                    <Square className="size-3 fill-current" />
                  </button>
                ) : (
                  <button
                    type="button"
                    onClick={submit}
                    disabled={!input.trim() || !ai.model || !gate.ready || !!estimate?.budget?.blocked}
                    title={gate.ready ? t("Gửi") : (gate.reason ?? t("Gửi"))}
                    aria-label={t("Gửi")}
                    className="flex size-8 cursor-pointer items-center justify-center rounded-xl bg-accent text-accent-fg shadow-[0_1px_2px_rgba(25,24,21,0.14)] transition hover:bg-accent-hover disabled:cursor-not-allowed disabled:bg-subtle disabled:text-fg-3 disabled:shadow-none"
                  >
                    <ArrowUp className="size-4" />
                  </button>
                )}
              </div>
            </div>
          </div>
          {!ai.modelsLoading && ai.models && ai.models.models.length === 0 && (
            <p className="mt-2 text-xs text-warn">
              {t("Chưa có API key nào. Mở Cài đặt (biểu tượng bánh răng) → AI & API key và dán key của một hãng AI.")}{" "}
              <Link to="/settings" state={settingsFrom} className="font-medium underline">
                {t("Mở Cài đặt")}
              </Link>
            </p>
          )}
          {ai.modelsError && (
            <p className="mt-2 text-xs text-danger" role="alert">
              {t("Không tải được danh sách model: {error}", { error: ai.modelsError.message })}{" "}
              <button type="button" className="cursor-pointer underline" onClick={ai.reload}>
                {t("Thử lại")}
              </button>
            </p>
          )}
        </div>
      </div>
    </div>
  );
}

function alternativesFor(data: ModelsResponse | undefined, currentId: string | null) {
  if (!data) return [];
  const cur = data.models.find((m) => m.id === currentId);
  return data.models
    .filter((m) => m.id !== currentId)
    .sort((a, b) => Number(a.provider === cur?.provider) - Number(b.provider === cur?.provider) || Number(b.cheap) - Number(a.cheap))
    .slice(0, 3)
    .map((m) => ({ id: m.id, label: m.label, provider: m.provider }));
}

function UserBubble({ text }: { text: string }) {
  return (
    <div className="flex justify-end">
      <div className="max-w-[85%] whitespace-pre-wrap rounded-2xl rounded-br-md border border-line/90 bg-subtle px-4 py-2.5 font-sans text-[14.5px] leading-relaxed text-fg">
        {text}
      </div>
    </div>
  );
}

function AssistantMessage({
  m,
  onCite,
  onRetry,
  alternatives,
  onSaveNote,
  onAsk,
  busy,
}: {
  m: ChatMessage;
  onCite?: (c: Citation) => void;
  onRetry?: (modelId: string | null) => void;
  alternatives: { id: string; label: string; provider: string }[];
  onSaveNote: () => Promise<void>;
  onAsk?: (q: string) => void;
  busy: boolean;
}) {
  const errorText = typeof m.usage?.error_message === "string" ? m.usage.error_message : t("Đã xảy ra lỗi");
  return (
    <div>
      {m.thinking && <ThinkingBlock text={m.thinking} active={false} />}
      {m.content && <AnswerMarkdown content={m.content} citations={m.citations} onCite={onCite} />}
      {m.citations && m.citations.length > 0 && <CitationList citations={m.citations} onCite={onCite} />}
      {m.content && <TranslatedQueryNote query={m.usage?.translated_query} />}
      {m.status === "error" && (
        <ErrorBox message={errorText} alternatives={alternatives} canRetry onRetry={onRetry} />
      )}
      {m.status === "stopped" && !m.content ? (
        <p className="text-sm italic text-fg-3">{t("Đã dừng trước khi có câu trả lời.")}</p>
      ) : (
        <StoppedNotice status={m.status} />
      )}
      {m.content && m.status !== "error" && (
        <AnswerActions content={m.content} citations={m.citations} noteId={m.note_id} onSaveNote={onSaveNote} />
      )}
      {onAsk && m.suggestions && <Suggestions questions={m.suggestions} onAsk={onAsk} disabled={busy} />}
    </div>
  );
}

function LiveView({ live, onCite, onRetry }: { live: LiveAnswer; onCite?: (c: Citation) => void; onRetry: (id: string | null) => void }) {
  const streaming = live.status === "connecting" || live.status === "streaming";
  return (
    <>
      {!live.retryOf && <UserBubble text={live.question} />}
      <div>
        {(live.thinking || (streaming && live.supportsReasoning && !live.content)) && (
          <ThinkingBlock text={live.thinking} active={streaming && !live.content} />
        )}
        {live.content ? (
          <AnswerMarkdown content={live.content} citations={live.citations} onCite={onCite} />
        ) : (
          streaming && !live.supportsReasoning && (
            <div className="flex items-center gap-2 text-sm text-fg-3">
              <Loader2 className="size-4 animate-spin text-accent-text" /> {t("Đang tải…")}
            </div>
          )
        )}
        {live.citations && live.citations.length > 0 && <CitationList citations={live.citations} onCite={onCite} />}
        {live.error && (
          <ErrorBox
            message={live.error.message}
            alternatives={live.error.alternatives}
            canRetry={live.error.retry}
            onRetry={live.userMessageId ? onRetry : undefined}
          />
        )}
        <TranslatedQueryNote query={live.retrieval?.translated_query} />
        {live.status === "done" && live.retrieval && <RetrievalNote r={live.retrieval} />}
        <StoppedNotice status={live.status} />
        {live.status === "done" && live.suggestions.length > 0 && (
          <Suggestions questions={live.suggestions} onAsk={() => {}} disabled />
        )}
      </div>
    </>
  );
}

/** Một dòng nhỏ dưới câu trả lời: AI đã tra cứu tài liệu thế nào (minh bạch như NotebookLM). */
function RetrievalNote({
  r,
}: {
  r: { mode: string; chunk_count: number; source_count?: number; sources_used?: number; retrievers?: string[] };
}) {
  if (r.mode === "none" || !r.chunk_count) return null;
  const semantic = r.retrievers?.includes("semantic");
  const n = r.sources_used ?? r.source_count ?? 1;
  const text =
    r.mode === "full"
      ? t("AI đã đọc toàn bộ {n} nguồn để trả lời", { n: r.source_count ?? n })
      : semantic
        ? t("AI đã đọc {chunks} đoạn liên quan nhất trong {n} nguồn để trả lời", { chunks: r.chunk_count, n })
        : t("AI đã đọc {chunks} đoạn liên quan nhất trong {n} nguồn để trả lời (tìm theo từ khoá)", { chunks: r.chunk_count, n });
  return (
    <p className="mt-2 flex items-center gap-1.5 text-[11px] text-fg-3" title={r.mode === "search" ? t("Tài liệu dài nên AI chọn ra các đoạn liên quan nhất tới câu hỏi (theo ý nghĩa và từ khoá), kèm đoạn liền kề và mục lục, rồi đọc chúng để trả lời") : undefined}>
      <BrainCircuit className="size-3 shrink-0" aria-hidden /> {text}
    </p>
  );
}

function ContextWarning({
  estimate,
  onSearch,
  onModel,
}: {
  estimate: ContextEstimate;
  onSearch: () => void;
  onModel: (id: string) => void;
}) {
  const over = estimate.status === "over";
  return (
    <div
      className={`mb-2 rounded-xl border px-3 py-2 text-xs ${
        over ? "border-danger-line bg-danger-soft text-danger" : "border-warn-line bg-warn-soft text-warn"
      }`}
    >
      <div className="flex items-start gap-1.5">
        {over ? <TriangleAlert className="mt-px size-3.5 shrink-0" /> : <Info className="mt-px size-3.5 shrink-0" />}
        <span>{estimate.message}</span>
      </div>
      {estimate.suggestions.length > 0 && (
        <div className="mt-1.5 flex flex-wrap gap-1.5 pl-5">
          {estimate.suggestions.map((s) => (
            <button
              key={s.label}
              type="button"
              onClick={() => (s.action === "search" ? onSearch() : s.model_id && onModel(s.model_id))}
              className="cursor-pointer rounded-lg border border-current/25 bg-raised px-2.5 py-0.5 font-medium transition hover:bg-raised/80"
            >
              {s.label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

// ------------------------------------------------------------------ đầu khung trò chuyện

/** Mô tả là chữ thường; hỗ trợ **in đậm** cho tên riêng / ý chính (giống mẫu NotebookLM). */
function renderDescription(text: string) {
  return text.split(/(\*\*[^*\n]+\*\*)/g).map((part, i) =>
    part.startsWith("**") && part.endsWith("**") && part.length > 4 ? (
      <b key={i} className="font-semibold text-fg">
        {part.slice(2, -2)}
      </b>
    ) : (
      part
    ),
  );
}

/**
 * Đầu khung trò chuyện (theo mẫu NotebookLM), căn trái:
 *   [khung viền trong suốt: biểu tượng (bấm để đổi) / tên notebook chữ lớn / ngày tạo] / đoạn mô tả.
 * Chưa hỏi gì (roomy): mô tả hiện dài hơn. Đã có hội thoại: phần này vẫn ở đầu cuộc trò chuyện, mô tả dài
 * thu gọn (bấm "Xem thêm"). Câu hỏi gợi ý chỉ có sau mỗi câu trả lời của AI.
 */
function NotebookHero({ nb, roomy = false, className = "" }: { nb: Notebook; roomy?: boolean; className?: string }) {
  const update = useUpdateNotebook();
  const [editing, setEditing] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [clamped, setClamped] = useState(false);
  const textRef = useRef<HTMLParagraphElement>(null);
  const desc = nb.description?.trim() || "";
  const maxLines = roomy ? 14 : 6;

  // Mô tả dài bị cắt bớt dòng -> hiện nút "Xem thêm".
  useLayoutEffect(() => {
    const el = textRef.current;
    if (!el) return;
    // Chừa vài px: chữ có dấu (ặ, ỗ) làm scrollHeight lớn hơn clientHeight một chút dù không bị cắt dòng.
    const measure = () => setClamped(!expanded && el.scrollHeight - el.clientHeight > 6);
    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    return () => ro.disconnect();
  }, [desc, maxLines, expanded]);

  return (
    <section aria-label={t("Giới thiệu notebook")} className={`group/hero w-full px-1 text-left ${className}`}>
      {/* Khung viền trong suốt bao quanh biểu tượng + tiêu đề + ngày tạo. */}
      <div className="rounded-2xl border border-line/80 bg-subtle/20 px-5 pb-4 pt-4 sm:px-6">
        <EmojiButton
          value={nb.emoji}
          onChange={(emoji) => update.mutate({ id: nb.id, emoji }, { onError: (e) => toast(e.message, "error") })}
          title={t("Đổi biểu tượng")}
          className="-ml-2 flex size-[56px] items-center justify-center rounded-2xl text-[40px] leading-none"
        />

        <h2 className="mt-3 break-words font-serif text-[28px] font-medium leading-[1.2] tracking-tight text-fg sm:text-[34px]">
          {nbTitle(nb.title)}
        </h2>
        <div className="mt-1.5 flex items-center gap-1.5 text-[13px] font-medium text-fg-3">
          <span title={t("Ngày tạo")}>{fmtDate(nb.created_at, { dateStyle: "medium" })}</span>
          <button
            type="button"
            onClick={() => setEditing(true)}
            className="ml-1.5 inline-flex cursor-pointer items-center gap-1 rounded-md px-1.5 py-0.5 text-xs font-medium text-fg-3 transition hover:bg-subtle hover:text-fg sm:opacity-0 sm:group-hover/hero:opacity-100 sm:focus-visible:opacity-100"
          >
            {desc ? <Pencil className="size-3" /> : <Plus className="size-3.5" />}
            {desc ? t("Sửa mô tả") : t("Thêm mô tả")}
          </button>
        </div>
      </div>

      {desc && (
        <div className="mt-5 max-w-3xl px-1">
          <p
            ref={textRef}
            style={
              expanded
                ? undefined
                : { WebkitLineClamp: maxLines, display: "-webkit-box", WebkitBoxOrient: "vertical", overflow: "hidden" }
            }
            className="rb-reader whitespace-pre-line break-words text-[14.5px] leading-[1.75] text-fg-2"
          >
            {renderDescription(desc)}
          </p>
          {(clamped || expanded) && (
            <button
              type="button"
              onClick={() => setExpanded((v) => !v)}
              className="-ml-1.5 mt-1 cursor-pointer rounded-md px-1.5 py-0.5 text-[13px] font-medium text-accent-text transition hover:bg-subtle"
            >
              {expanded ? t("Thu gọn") : t("Xem thêm")}
            </button>
          )}
        </div>
      )}

      {editing && <DescriptionDialog nb={nb} onClose={() => setEditing(false)} />}
    </section>
  );
}
