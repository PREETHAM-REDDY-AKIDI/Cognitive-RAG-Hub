"use client";

import { useCallback, useState } from "react";
import { useDropzone } from "react-dropzone";
import { Upload, X, Loader2 } from "lucide-react";
import { API_BASE } from "@/lib/types";

interface Props {
  onSuccess: (msg: string) => void;
  onError: (msg: string) => void;
  onUploaded: () => void;
}

export default function UploadPanel({ onSuccess, onError, onUploaded }: Props) {
  const [files, setFiles] = useState<File[]>([]);
  const [loading, setLoading] = useState(false);

  const onDrop = useCallback((accepted: File[]) => {
    setFiles((prev) => {
      const names = new Set(prev.map((f) => f.name));
      return [...prev, ...accepted.filter((f) => !names.has(f.name))];
    });
  }, []);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      "application/pdf": [".pdf"],
      "text/plain": [".txt"],
      "application/vnd.openxmlformats-officedocument.wordprocessingml.document": [".docx"],
    },
    multiple: true,
  });

  const removeFile = (name: string) =>
    setFiles((f) => f.filter((x) => x.name !== name));

  const upload = async () => {
    if (!files.length) return;
    setLoading(true);
    try {
      const form = new FormData();
      files.forEach((f) => form.append("files", f));
      const res = await fetch(`${API_BASE}/api/upload`, { method: "POST", body: form });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Upload failed");
      onSuccess(`✅ ${data.chunks_stored} chunks indexed from ${data.files.length} file(s).`);
      setFiles([]);
      onUploaded();
    } catch (e: unknown) {
      onError((e as Error).message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div>
      <div {...getRootProps()} className={`dropzone ${isDragActive ? "active" : ""}`}>
        <input {...getInputProps()} />
        <div className="dropzone-icon">📂</div>
        <div className="dropzone-text">
          {isDragActive ? "Drop files here…" : "Drop files or click to browse"}
        </div>
        <div className="dropzone-hint">PDF, TXT, DOCX supported</div>
      </div>

      {files.length > 0 && (
        <>
          <div className="file-list">
            {files.map((f) => (
              <div className="file-chip" key={f.name}>
                <span className="file-chip-name">📄 {f.name}</span>
                <button
                  className="btn btn-icon"
                  onClick={() => removeFile(f.name)}
                  title="Remove"
                >
                  <X size={12} />
                </button>
              </div>
            ))}
          </div>

          <button className="btn btn-primary" style={{ marginTop: 10 }} onClick={upload} disabled={loading}>
            {loading ? <><span className="spinner" style={{width:14,height:14}} /> Indexing…</> : <><Upload size={14} /> Index {files.length} file{files.length > 1 ? "s" : ""}</>}
          </button>
        </>
      )}
    </div>
  );
}
