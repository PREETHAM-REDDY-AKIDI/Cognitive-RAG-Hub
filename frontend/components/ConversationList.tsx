"use client";

import { useEffect, useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import { API_BASE } from "@/lib/types";

interface Conversation {
  id: string;
  title: string;
  created_at: string;
  provider: string;
  model: string;
}

interface Props {
  activeId: string | null;
  refreshTrigger: number;
  onSelect: (id: string, title: string) => void;
  onNew: () => void;
  provider: string;
  modelName: string;
  searchType: string;
}

function relativeDate(iso: string): string {
  const d = new Date(iso + "Z");
  const diff = (Date.now() - d.getTime()) / 1000;
  if (diff < 60)        return "just now";
  if (diff < 3600)      return `${Math.floor(diff / 60)}m ago`;
  if (diff < 86400)     return `${Math.floor(diff / 3600)}h ago`;
  return `${Math.floor(diff / 86400)}d ago`;
}

export default function ConversationList({
  activeId,
  refreshTrigger,
  onSelect,
  onNew,
  provider,
  modelName,
  searchType,
}: Props) {
  const [convs, setConvs]       = useState<Conversation[]>([]);
  const [deleting, setDeleting] = useState<string | null>(null);

  const fetchConvs = async () => {
    try {
      const res  = await fetch(`${API_BASE}/api/conversations`);
      const data = await res.json();
      setConvs(data.conversations || []);
    } catch { /* silent */ }
  };

  useEffect(() => { fetchConvs(); }, [refreshTrigger]);

  const deleteConv = async (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    setDeleting(id);
    try {
      await fetch(`${API_BASE}/api/conversations/${id}`, { method: "DELETE" });
      setConvs((c) => c.filter((x) => x.id !== id));
    } finally {
      setDeleting(null);
    }
  };

  return (
    <>
      <button className="new-conv-btn" onClick={onNew}>
        <Plus size={13} /> New Conversation
      </button>

      {convs.length === 0 ? (
        <div className="doc-empty">No conversations yet.</div>
      ) : (
        <div className="conv-list">
          {convs.map((c) => (
            <div
              key={c.id}
              className={`conv-item ${activeId === c.id ? "active" : ""}`}
              onClick={() => onSelect(c.id, c.title)}
            >
              <span className="conv-item-icon">💬</span>
              <div className="conv-item-text">
                <div className="conv-item-title" title={c.title}>{c.title}</div>
                <div className="conv-item-date">{relativeDate(c.created_at)} · {c.model.split("-")[0]}</div>
              </div>
              <button
                className="btn btn-icon"
                onClick={(e) => deleteConv(c.id, e)}
                title="Delete conversation"
              >
                {deleting === c.id
                  ? <span className="spinner" style={{ width: 12, height: 12 }} />
                  : <Trash2 size={12} />}
              </button>
            </div>
          ))}
        </div>
      )}
    </>
  );
}
