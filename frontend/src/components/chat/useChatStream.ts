import { useCallback, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { ApiError, api } from "../../api/client";
import { keys } from "../../api/hooks";
import { addSessionCost } from "../../lib/cost";
import { postSSE } from "../../api/sse";
import { t } from "../../i18n";
import type { Alternative, ChatRequestBody, Citation, ContextEstimate, ReasoningLevel, Usage } from "../../api/types";

/** Câu trả lời đang stream (hiển thị trước khi lưu xong vào lịch sử). */
export interface LiveAnswer {
  sessionId: string | null;
  question: string;
  userMessageId: string | null;
  retryOf: string | null;
  messageId: string | null;
  modelId: string | null;
  modelLabel: string | null;
  reasoningLevel: ReasoningLevel | null;
  supportsReasoning: boolean;
  thinking: string;
  content: string;
  citations: Citation[] | null;
  suggestions: string[];
  usage: Usage | null;
  context: ContextEstimate | null;
  retrieval: {
    mode: string;
    reason: string;
    chunk_count: number;
    source_count?: number;
    sources_used?: number;
    retrievers?: string[];
    /** Câu hỏi đã dịch sang ngôn ngữ của tài liệu để tìm kèm (khi hỏi khác ngôn ngữ tài liệu). */
    translated_query?: string | null;
  } | null;
  status: "connecting" | "streaming" | "done" | "error" | "stopped";
  error: { code: string; message: string; retry: boolean; alternatives: Alternative[] } | null;
}

export function useChatStream(
  notebookId: string,
  onSession?: (sessionId: string) => void,
  onRejected?: (question: string, sessionId: string | null) => void,
) {
  const qc = useQueryClient();
  const [live, setLive] = useState<LiveAnswer | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const requestRef = useRef(0);
  const onSessionRef = useRef(onSession);
  onSessionRef.current = onSession;
  const onRejectedRef = useRef(onRejected);
  onRejectedRef.current = onRejected;

  const refresh = useCallback(async () => {
    await qc.invalidateQueries({ queryKey: keys.messages(notebookId) });
    await qc.invalidateQueries({ queryKey: keys.chatSessions(notebookId) });
  }, [qc, notebookId]);

  const send = useCallback(
    async (body: ChatRequestBody & { question: string }) => {
      abortRef.current?.abort();
      const controller = new AbortController();
      abortRef.current = controller;
      const reqId = ++requestRef.current;
      const isCurrent = () => requestRef.current === reqId;
      const patch = (p: Partial<LiveAnswer>) => {
        if (!isCurrent()) return;
        setLive((cur) => (cur ? { ...cur, ...p } : cur));
      };

      setLive({
        sessionId: body.session_id ?? null,
        question: body.question,
        userMessageId: body.retry_of ?? null,
        retryOf: body.retry_of ?? null,
        messageId: null,
        modelId: body.model ?? null,
        modelLabel: null,
        reasoningLevel: body.reasoning_level ?? null,
        supportsReasoning: false,
        thinking: "",
        content: "",
        citations: null,
        suggestions: [],
        usage: null,
        context: null,
        retrieval: null,
        status: "connecting",
        error: null,
      });

      let thinking = "";
      let content = "";
      let started = false;
      let rejected = false;
      try {
        for await (const ev of postSSE(api.chatUrl(notebookId), body, controller.signal)) {
          switch (ev.type) {
            case "start":
              started = true;
              if (ev.session_id) onSessionRef.current?.(ev.session_id);
              patch({
                status: "streaming",
                sessionId: ev.session_id ?? body.session_id ?? null,
                messageId: ev.message_id,
                userMessageId: ev.user_message_id,
                modelId: ev.model_id,
                modelLabel: ev.model_label,
                reasoningLevel: ev.reasoning_level,
                supportsReasoning: ev.supports_reasoning,
                context: ev.context,
                retrieval: ev.retrieval,
              });
              break;
            case "thinking":
              thinking += ev.text;
              patch({ thinking });
              break;
            case "token":
              content += ev.text;
              patch({ content });
              break;
            case "citations":
              patch({ citations: ev.citations });
              break;
            case "suggestions":
              patch({ suggestions: ev.questions });
              break;
            case "usage": {
              const { type: _t, ...usage } = ev;
              addSessionCost(usage.cost_usd);
              patch({ usage });
              break;
            }
            case "done":
              patch({ status: "done" });
              // Số đã dùng thay đổi: thanh "Hạn mức sử dụng" và trang Chi phí cập nhật.
              void qc.invalidateQueries({ queryKey: keys.budget });
              void qc.invalidateQueries({ queryKey: ["usage"] });
              break;
            case "error":
              if (!started) rejected = true;
              patch({
                status: "error",
                userMessageId: ev.user_message_id ?? null,
                error: {
                  code: ev.code,
                  message: ev.message,
                  retry: ev.retry_with_other_model,
                  alternatives: ev.alternatives ?? [],
                },
              });
              break;
          }
        }
        if (controller.signal.aborted) patch({ status: "stopped" });
      } catch (e) {
        if (!started && !controller.signal.aborted) rejected = true;
        const message = e instanceof ApiError ? e.message : t("Đã xảy ra lỗi.");
        patch({ status: "error", error: { code: "request", message, retry: false, alternatives: [] } });
      } finally {
        if (abortRef.current === controller) abortRef.current = null;
        if (isCurrent() && rejected && !body.retry_of) {
          onRejectedRef.current?.(body.question, body.session_id ?? null);
        }
        await refresh();
        // Giữ khối lỗi (có nút thử lại) cho đến lượt gửi tiếp theo; còn lại thì bỏ bản tạm,
        // vì lịch sử từ server đã có tin nhắn đầy đủ. Chỉ đụng tới state khi vẫn là request hiện tại.
        if (isCurrent()) {
          setLive((cur) => (cur && cur.status === "error" && !cur.messageId ? cur : null));
        }
      }
    },
    [notebookId, refresh],
  );

  const stop = useCallback(() => {
    abortRef.current?.abort();
  }, []);

  return { live, send, stop, busy: live?.status === "connecting" || live?.status === "streaming" };
}
