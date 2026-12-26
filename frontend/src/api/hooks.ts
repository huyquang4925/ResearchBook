import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./client";
import type { AISettings, AnswerLang, Notebook, NotebookUpdate } from "./types";
import { toast } from "../components/common/ui";
import { t } from "../i18n";

export const keys = {
  notebooks: ["notebooks"] as const,
  notebook: (id: string) => ["notebooks", id] as const,
  models: ["models"] as const,
  aiSettings: (id: string) => ["notebooks", id, "ai-settings"] as const,
  autoTemplate: (id: string) => ["notebooks", id, "auto-template"] as const,
  chatConfig: (id: string) => ["notebooks", id, "chat-config"] as const,
  messages: (id: string) => ["notebooks", id, "messages"] as const,
  sessionMessages: (id: string, sessionId: string | null) => ["notebooks", id, "messages", sessionId] as const,
  chatSessions: (id: string) => ["notebooks", id, "chat-sessions"] as const,
  sources: (id: string) => ["notebooks", id, "sources"] as const,
  folders: (id: string) => ["notebooks", id, "folders"] as const,
  notes: (id: string) => ["notebooks", id, "notes"] as const,
  sourceContent: (id: string) => ["sources", id, "content"] as const,
  indexStatus: (id: string) => ["notebooks", id, "index-status"] as const,
  embeddings: (id: string) => ["notebooks", id, "embeddings"] as const,
  budget: ["budget"] as const,
};

/** Danh sách nguồn; tự hỏi lại mỗi 1,5 giây khi còn nguồn đang xử lý. */
export function useSources(notebookId: string, enabled = true) {
  return useQuery({
    queryKey: keys.sources(notebookId),
    queryFn: () => api.listSources(notebookId),
    enabled,
    refetchInterval: (q) =>
      q.state.data?.some((s) => s.status === "processing" || s.status === "pending") ? 1500 : false,
  });
}

export interface SourceGate {
  /** Có ít nhất 1 nguồn đang bật và đã xử lý xong: chat được gửi, Studio được chạy. */
  ready: boolean;
  /** Lời nhắc khi đang khoá (null khi danh sách nguồn còn đang tải). */
  reason: string | null;
  processing: boolean;
}

/** Chat & Studio chỉ mở khoá khi có ít nhất 1 nguồn đang bật và đã xử lý xong. */
export function useSourceGate(notebookId: string): SourceGate {
  const sources = useSources(notebookId);
  const list = sources.data;
  const locked = (reason: string | null, processing = false) => ({ ready: false, reason, processing });
  if (!list) return locked(sources.isError ? t("Không tải được danh sách nguồn.") : null);
  const on = list.filter((s) => s.enabled);
  if (on.some((s) => s.status === "ready")) return { ready: true, reason: null, processing: false };
  if (!list.length) return locked(t("Chưa có nguồn nào. Thêm ít nhất 1 nguồn để bắt đầu."));
  if (!on.length) return locked(t("Chưa bật nguồn nào. Tích chọn ít nhất 1 nguồn để bắt đầu."));
  return on.some((s) => s.status === "pending" || s.status === "processing")
    ? locked(t("Nguồn đang được xử lý, chờ một chút…"), true)
    : locked(t("Các nguồn đang bật đều bị lỗi. Bật nguồn khác hoặc xử lý lại."));
}

/** Tiến độ mã hoá nguồn (tìm theo ý nghĩa). Hỏi lại thường xuyên khi đang tải model / đang mã hoá. */
export function useIndexStatus(notebookId: string, enabled = true) {
  return useQuery({
    queryKey: keys.indexStatus(notebookId),
    queryFn: () => api.indexStatus(notebookId),
    enabled,
    retry: false,
    refetchInterval: (q) => {
      const phase = q.state.data?.phase;
      return phase === "downloading" || phase === "indexing" ? 2000 : 30_000;
    },
  });
}

export function useSourceContent(sourceId: string | null) {
  return useQuery({
    queryKey: keys.sourceContent(sourceId ?? ""),
    queryFn: () => api.sourceContent(sourceId!),
    enabled: !!sourceId,
    staleTime: 5 * 60_000,
  });
}

export function useNotes(notebookId: string) {
  return useQuery({ queryKey: keys.notes(notebookId), queryFn: () => api.listNotes(notebookId) });
}

export function useModels() {
  return useQuery({ queryKey: keys.models, queryFn: api.listModels, staleTime: 60_000 });
}

export function useAISettings(notebookId: string) {
  return useQuery({ queryKey: keys.aiSettings(notebookId), queryFn: () => api.getAISettings(notebookId) });
}

export function useUpdateAISettings(notebookId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: Partial<AISettings>) => api.updateAISettings(notebookId, body),
    onSuccess: (data) => qc.setQueryData(keys.aiSettings(notebookId), data),
  });
}

export function useMessages(notebookId: string, sessionId: string | null, enabled = true) {
  return useQuery({
    queryKey: keys.sessionMessages(notebookId, sessionId),
    queryFn: () => (sessionId ? api.listMessages(notebookId, sessionId) : Promise.resolve([])),
    enabled,
  });
}

export function useChatSessions(notebookId: string) {
  return useQuery({ queryKey: keys.chatSessions(notebookId), queryFn: () => api.listChatSessions(notebookId) });
}

export function useNotebooks() {
  return useQuery({ queryKey: keys.notebooks, queryFn: api.listNotebooks });
}

export function useNotebook(id: string) {
  return useQuery({ queryKey: keys.notebook(id), queryFn: () => api.getNotebook(id) });
}

export function useCreateNotebook() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: api.createNotebook,
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.notebooks }),
  });
}

export function useUpdateNotebook() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, ...body }: NotebookUpdate & { id: string }) => api.updateNotebook(id, body),
    onError: (e) => toast((e as Error).message, "error"),
    onSuccess: (nb) => {
      qc.setQueryData(keys.notebook(nb.id), nb);
      return qc.invalidateQueries({ queryKey: keys.notebooks });
    },
  });
}

/** Ngôn ngữ trả lời của notebook: đổi ngay trên giao diện, lỗi thì trả lại như cũ. */
export function useSetAnswerLang() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, lang }: { id: string; lang: AnswerLang }) => api.setAnswerLang(id, lang),
    onMutate: async ({ id, lang }) => {
      await qc.cancelQueries({ queryKey: keys.notebook(id) });
      const before = qc.getQueryData<Notebook>(keys.notebook(id));
      if (before) qc.setQueryData(keys.notebook(id), { ...before, answer_lang: lang });
      return { before };
    },
    onError: (e, { id }, ctx) => {
      if (ctx?.before) qc.setQueryData(keys.notebook(id), ctx.before);
      toast((e as Error).message, "error");
    },
    onSuccess: (nb) => qc.setQueryData(keys.notebook(nb.id), nb),
  });
}

/** Ghim / bỏ ghim: cập nhật ngay trên giao diện (notebook ghim nhảy lên đầu), lỗi thì trả lại như cũ. */
export function usePinNotebook() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, pinned }: { id: string; pinned: boolean }) => api.pinNotebook(id, pinned),
    onMutate: async ({ id, pinned }) => {
      await qc.cancelQueries({ queryKey: keys.notebooks });
      const before = qc.getQueryData<Notebook[]>(keys.notebooks);
      if (before) {
        const next = before.map((n) => (n.id === id ? { ...n, pinned } : n));
        // Giống thứ tự máy chủ: đã ghim trước, rồi theo lần sửa gần nhất.
        next.sort((a, b) => Number(!!b.pinned) - Number(!!a.pinned) || b.updated_at.localeCompare(a.updated_at));
        qc.setQueryData(keys.notebooks, next);
      }
      return { before };
    },
    onError: (e, _v, ctx) => {
      if (ctx?.before) qc.setQueryData(keys.notebooks, ctx.before);
      toast((e as Error).message, "error");
    },
    onSettled: () => qc.invalidateQueries({ queryKey: keys.notebooks }),
  });
}

/** Ngân sách / hạn mức sử dụng (USD + token). Tự làm mới 60 giây một lần khi đang hiện. */
export function useBudget(enabled = true) {
  return useQuery({ queryKey: keys.budget, queryFn: api.budget, enabled, staleTime: 15_000, refetchInterval: 60_000 });
}

export function useChatConfig(notebookId: string) {
  return useQuery({ queryKey: keys.chatConfig(notebookId), queryFn: () => api.getChatConfig(notebookId) });
}

export function useDeleteNotebook() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: api.deleteNotebook,
    onSuccess: (_d, id) => {
      qc.removeQueries({ queryKey: keys.notebook(id) });
      // Chi phí của notebook vừa xoá chuyển sang dòng "Không rõ/Đã xóa" trong trang Chi phí.
      void qc.invalidateQueries({ queryKey: ["usage"] });
      return qc.invalidateQueries({ queryKey: keys.notebooks });
    },
  });
}
