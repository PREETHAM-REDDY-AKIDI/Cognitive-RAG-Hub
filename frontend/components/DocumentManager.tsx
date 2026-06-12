"use client";

import { useEffect, useState } from "react";
import { Trash2, RefreshCw } from "lucide-react";
import { API_BASE } from "@/lib/types";

interface Props {
  refreshTrigger: number;
  onSuccess: (msg: string) => void;
  onError: (msg: string) => void;
}

export default function DocumentManager({ refreshTrigger, onSuccess, onError }: Props) {
  const [docs, setDocs] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);
  const [deleting, setDeleting] = useState<string | null>(null);
  const [resetting, setResetting] = useState(false);

  const fetchDocs = async () => {
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/api/documents`);
      const data = await res.json();
      setDocs(data.documents || []);
    } catch {
      /* silent */
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchDocs(); }, [refreshTrigger]);

  const deleteDoc = async (name: string) => {
    setDeleting(name);
    try {
      const res = await fetch(`${API_BASE}/api/documents/${encodeURIComponent(name)}`, { method: "DELETE" });
      if (!res.ok) throw new Error("Delete failed");
      onSuccess(`🗑️ Deleted ${name}`);
      fetchDocs();
    } catch (e: unknown) {
      onError((e as Error).message);
    } finally {
      setDeleting(null);
    }
  };

  const resetDB = async () => {
    if (!confirm("This will wipe all indexed documents. Are you sure?")) return;
    setResetting(true);
    try {
      const res = await fetch(`${API_BASE}/api/reset`, { method: "DELETE" });
      if (!res.ok) throw new Error("Reset failed");
      onSuccess("🗑️ Database wiped successfully.");
      setDocs([]);
    } catch (e: unknown) {
      onError((e as Error).message);
    } finally {
      setResetting(false);
    }
  };

  if (loading) {
    return (
      <div style={{ display: "flex", alignItems: "center", gap: 8, color: "var(--text-muted)", fontSize: "0.8rem", padding: "8px 0" }}>
        <span className="spinner" style={{ width: 14, height: 14 }} /> Loading…
      </div>
    );
  }

  if (docs.length === 0) {
    return (
      <div className="doc-empty">No documents indexed yet.<br />Upload files above to get started.</div>
    );
  }

  return (
    <>
      <div className="doc-list">
        {docs.map((doc) => (
          <div className="doc-item" key={doc}>
            <span className="doc-item-name" title={doc}>📄 {doc}</span>
            <button
              className="btn btn-icon"
              title={`Delete ${doc}`}
              onClick={() => deleteDoc(doc)}
              disabled={deleting === doc}
            >
              {deleting === doc
                ? <span className="spinner" style={{ width: 12, height: 12 }} />
                : <Trash2 size={13} />}
            </button>
          </div>
        ))}
      </div>
      <button className="btn btn-danger" onClick={resetDB} disabled={resetting}>
        {resetting ? <><span className="spinner" style={{ width: 13, height: 13 }} /> Resetting…</> : <><Trash2 size={13} /> Reset All Documents</>}
      </button>
    </>
  );
}
