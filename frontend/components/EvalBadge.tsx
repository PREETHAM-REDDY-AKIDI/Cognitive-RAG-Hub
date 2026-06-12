"use client";

import { useState } from "react";
import { BarChart2, X } from "lucide-react";
import { Source, API_BASE } from "@/lib/types";

interface Props {
  question: string;
  answer: string;
  sources: Source[];
}

const METRIC_LABELS: Record<string, string> = {
  faithfulness:      "Faithfulness",
  answer_relevancy:  "Answer Relevancy",
  context_precision: "Context Precision",
};

function scoreClass(v: number): "good" | "medium" | "bad" {
  if (v >= 0.7) return "good";
  if (v >= 0.4) return "medium";
  return "bad";
}

export default function EvalBadge({ question, answer, sources }: Props) {
  const [loading, setLoading]   = useState(false);
  const [scores, setScores]     = useState<Record<string, number> | null>(null);
  const [open, setOpen]         = useState(false);
  const [error, setError]       = useState<string | null>(null);

  const evaluate = async () => {
    if (loading) return;
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`${API_BASE}/api/evaluate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question,
          answer,
          contexts: sources.map((s) => s.content),
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Evaluation failed");
      setScores(data.scores);
      setOpen(true);
    } catch (e: unknown) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <>
      <button
        className={`eval-btn ${loading ? "loading" : ""}`}
        onClick={scores ? () => setOpen(true) : evaluate}
        title="Evaluate answer quality with RAGAS"
      >
        <BarChart2 size={12} />
        {loading ? "Evaluating…" : scores ? "📊 View Scores" : "📊 Evaluate"}
      </button>

      {error && (
        <span style={{ fontSize: "0.72rem", color: "#f87171", marginLeft: 6 }}>
          {error}
        </span>
      )}

      {open && scores && (
        <div className="eval-overlay" onClick={() => setOpen(false)}>
          <div className="eval-card" onClick={(e) => e.stopPropagation()}>
            <div className="eval-card-title">
              📊 RAGAS Quality Scores
            </div>

            {Object.entries(scores).map(([key, val]) => {
              if (val === null) return null;
              const cls = scoreClass(val);
              return (
                <div className="eval-metric" key={key}>
                  <div className="eval-metric-header">
                    <span className="eval-metric-name">
                      {METRIC_LABELS[key] || key}
                    </span>
                    <span className={`eval-metric-score ${cls}`}>
                      {(val * 100).toFixed(0)}%
                    </span>
                  </div>
                  <div className="eval-bar-track">
                    <div
                      className={`eval-bar-fill ${cls}`}
                      style={{ width: `${val * 100}%` }}
                    />
                  </div>
                </div>
              );
            })}

            <div style={{ fontSize: "0.75rem", color: "var(--text-muted)", marginTop: 12, lineHeight: 1.5 }}>
              <strong style={{ color: "var(--text-secondary)" }}>Faithfulness</strong> — Is the answer grounded in the retrieved context?<br />
              <strong style={{ color: "var(--text-secondary)" }}>Answer Relevancy</strong> — Does the answer address the question?<br />
              <strong style={{ color: "var(--text-secondary)" }}>Context Precision</strong> — Are retrieved chunks relevant? (requires ground truth)
            </div>

            <button className="eval-card-close" onClick={() => setOpen(false)}>
              <X size={13} style={{ display: "inline", marginRight: 4 }} /> Close
            </button>
          </div>
        </div>
      )}
    </>
  );
}
