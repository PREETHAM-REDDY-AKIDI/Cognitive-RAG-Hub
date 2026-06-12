"use client";

import { useState } from "react";
import { Source } from "@/lib/types";
import { ChevronDown, ChevronUp, BookOpen } from "lucide-react";

interface Props {
  sources: Source[];
}

export default function SourcesPanel({ sources }: Props) {
  const [open, setOpen] = useState(false);

  if (!sources || sources.length === 0) return null;

  return (
    <div>
      <button className="sources-toggle" onClick={() => setOpen((o) => !o)}>
        <BookOpen size={13} />
        {open ? "Hide" : "View"} {sources.length} source{sources.length > 1 ? "s" : ""}
        {open ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
      </button>

      {open && (
        <div className="sources-panel">
          {sources.map((src, i) => (
            <div className="source-card" key={i}>
              <div className="source-card-header">
                <span className="source-card-badge">#{i + 1}</span>
                <span className="source-card-filename">📄 {src.source}</span>
                {src.page !== null && (
                  <span className="source-card-page">p.{(src.page ?? 0) + 1}</span>
                )}
              </div>
              <div className="source-card-text">{src.content}</div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
