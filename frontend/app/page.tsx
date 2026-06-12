"use client";

import { useEffect, useRef, useState } from "react";
import { Send, Trash2 } from "lucide-react";
import { Message, RagSettings, API_BASE } from "@/lib/types";
import Sidebar from "@/components/Sidebar";
import MessageBubble from "@/components/MessageBubble";

function uuid() {
  return Math.random().toString(36).slice(2) + Date.now().toString(36);
}

type ToastType = "success" | "error" | "info";
interface Toast { id: string; msg: string; type: ToastType; }

export default function Home() {
  const [messages, setMessages]       = useState<Message[]>([]);
  const [input, setInput]             = useState("");
  const [loading, setLoading]         = useState(false);
  const [toasts, setToasts]           = useState<Toast[]>([]);
  const [docRefresh, setDocRefresh]   = useState(0);
  const [convRefresh, setConvRefresh] = useState(0);
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [activeConvTitle, setActiveConvTitle] = useState<string>("");

  const [settings, setSettings] = useState<RagSettings>({
    provider:    "Mistral AI",
    modelName:   "mistral-small-2506",
    searchType:  "similarity",
    k:           4,
    fetchK:      10,
    lambdaMult:  0.5,
    memoryDepth: 6,
  });

  const bottomRef    = useRef<HTMLDivElement>(null);
  const textareaRef  = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  const showToast = (msg: string, type: ToastType = "info") => {
    const id = uuid();
    setToasts((t) => [...t, { id, msg, type }]);
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 4000);
  };

  const updateSettings = (patch: Partial<RagSettings>) =>
    setSettings((s) => ({ ...s, ...patch }));

  const handleInputChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    setInput(e.target.value);
    const el = textareaRef.current;
    if (el) { el.style.height = "auto"; el.style.height = Math.min(el.scrollHeight, 160) + "px"; }
  };

  // ── Build history for memory ──────────────────────────────────────────────
  const buildHistory = (): { role: string; content: string }[] => {
    const depth = settings.memoryDepth;
    if (depth === 0) return [];
    const relevant = messages
      .filter((m) => !m.streaming)
      .slice(-depth * 2)
      .map((m) => ({ role: m.role === "user" ? "user" : "ai", content: m.content }));
    return relevant;
  };

  // ── Ensure a conversation exists ─────────────────────────────────────────
  const ensureConversation = async (firstQuestion: string): Promise<string> => {
    if (activeConvId) return activeConvId;
    const title = firstQuestion.slice(0, 60) + (firstQuestion.length > 60 ? "…" : "");
    const res = await fetch(`${API_BASE}/api/conversations`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        title,
        provider: settings.provider,
        model: settings.modelName,
        search_type: settings.searchType,
      }),
    });
    const data = await res.json();
    setActiveConvId(data.id);
    setActiveConvTitle(data.title);
    setConvRefresh((n) => n + 1);
    return data.id;
  };

  // ── Streaming send ────────────────────────────────────────────────────────
  const sendMessage = async () => {
    const q = input.trim();
    if (!q || loading) return;

    const userMsg: Message = { id: uuid(), role: "user", content: q, timestamp: new Date() };
    setMessages((m) => [...m, userMsg]);
    setInput("");
    if (textareaRef.current) textareaRef.current.style.height = "auto";
    setLoading(true);

    // Placeholder AI message (will be updated token by token)
    const aiId = uuid();
    const aiPlaceholder: Message = {
      id: aiId,
      role: "ai",
      content: "",
      timestamp: new Date(),
      streaming: true,
      question: q,
    };
    setMessages((m) => [...m, aiPlaceholder]);

    try {
      const convId = await ensureConversation(q);

      const res = await fetch(`${API_BASE}/api/chat/stream`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question:        q,
          search_type:     settings.searchType,
          k:               settings.k,
          fetch_k:         settings.fetchK,
          lambda_mult:     settings.lambdaMult,
          provider:        settings.provider,
          model_name:      settings.modelName,
          history:         buildHistory(),
          conversation_id: convId,
        }),
      });

      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail || "Stream failed");
      }

      const reader  = res.body!.getReader();
      const decoder = new TextDecoder();
      let buffer    = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() || "";

        for (const line of lines) {
          if (!line.startsWith("data: ")) continue;
          try {
            const payload = JSON.parse(line.slice(6));

            if (payload.type === "token") {
              setMessages((prev) =>
                prev.map((m) =>
                  m.id === aiId ? { ...m, content: m.content + payload.value } : m
                )
              );
            } else if (payload.type === "sources") {
              setMessages((prev) =>
                prev.map((m) =>
                  m.id === aiId ? { ...m, sources: payload.value } : m
                )
              );
            } else if (payload.type === "done") {
              setMessages((prev) =>
                prev.map((m) => m.id === aiId ? { ...m, streaming: false } : m)
              );
            } else if (payload.type === "error") {
              throw new Error(payload.value);
            }
          } catch { /* skip malformed line */ }
        }
      }
    } catch (e: unknown) {
      // Remove placeholder on error
      setMessages((prev) => prev.filter((m) => m.id !== aiId));
      showToast((e as Error).message, "error");
    } finally {
      setLoading(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendMessage(); }
  };

  const clearChat = () => {
    setMessages([]);
    setActiveConvId(null);
    setActiveConvTitle("");
  };

  // ── Load a past conversation ──────────────────────────────────────────────
  const loadConversation = async (id: string, title: string) => {
    try {
      const res  = await fetch(`${API_BASE}/api/conversations/${id}/messages`);
      const data = await res.json();
      const loaded: Message[] = data.messages.map((m: {
        id: string; role: string; content: string;
        sources?: unknown[]; timestamp: string;
      }) => ({
        id:        m.id,
        role:      m.role as "user" | "ai",
        content:   m.content,
        sources:   m.sources || [],
        timestamp: new Date(m.timestamp + "Z"),
        streaming: false,
      }));
      setMessages(loaded);
      setActiveConvId(id);
      setActiveConvTitle(title);
    } catch (e: unknown) {
      showToast((e as Error).message, "error");
    }
  };

  const startNewConv = () => {
    setMessages([]);
    setActiveConvId(null);
    setActiveConvTitle("");
  };

  const hasMessages = messages.length > 0;

  return (
    <div className="layout">
      <Sidebar
        settings={settings}
        onChange={updateSettings}
        onUploadSuccess={(msg) => showToast(msg, "success")}
        onUploadError={(msg) => showToast(msg, "error")}
        docRefreshTrigger={docRefresh}
        onDocUploaded={() => setDocRefresh((n) => n + 1)}
        activeConvId={activeConvId}
        convRefreshTrigger={convRefresh}
        onConvSelect={loadConversation}
        onNewConv={startNewConv}
      />

      <div className="main">
        {/* Top Bar */}
        <header className="topbar">
          <div>
            <div className="topbar-title">
              {activeConvTitle ? `💬 ${activeConvTitle}` : "💬 Chat with Your Documents"}
            </div>
            <div className="topbar-subtitle">
              {settings.provider} · {settings.modelName} · {settings.searchType}
              {settings.memoryDepth > 0 && ` · memory ${settings.memoryDepth} turns`}
            </div>
          </div>
          <div className="topbar-actions">
            {hasMessages && (
              <button className="topbar-btn" onClick={clearChat}>
                <Trash2 size={14} /> Clear
              </button>
            )}
          </div>
        </header>

        {/* Chat Window */}
        <div className="chat-window">
          {!hasMessages ? (
            <div className="empty-state">
              <div className="empty-state-icon">🧠</div>
              <div className="empty-state-title">Cognitive RAG Hub</div>
              <div className="empty-state-desc">
                Upload your PDFs, TXT, or DOCX files in the sidebar,
                then ask anything — the AI will answer using only your documents,
                with streaming responses and conversation memory.
              </div>
            </div>
          ) : (
            messages.map((msg) => <MessageBubble key={msg.id} message={msg} />)
          )}
          <div ref={bottomRef} />
        </div>

        {/* Input */}
        <div className="chat-input-area">
          <div className="chat-input-wrapper">
            <textarea
              ref={textareaRef}
              className="chat-textarea"
              placeholder="Ask a question… (Enter to send, Shift+Enter for new line)"
              value={input}
              onChange={handleInputChange}
              onKeyDown={handleKeyDown}
              rows={1}
              disabled={loading}
            />
            <button
              className="chat-send-btn"
              onClick={sendMessage}
              disabled={!input.trim() || loading}
            >
              <Send size={15} />
            </button>
          </div>
          <div className="chat-input-hint">
            Streaming · Memory {settings.memoryDepth} turns · {settings.provider} · {settings.searchType}
          </div>
        </div>
      </div>

      {/* Toasts */}
      <div style={{ position: "fixed", bottom: 24, right: 24, display: "flex", flexDirection: "column", gap: 8, zIndex: 1000 }}>
        {toasts.map((t) => (
          <div key={t.id} className={`toast toast-${t.type}`}>{t.msg}</div>
        ))}
      </div>
    </div>
  );
}
