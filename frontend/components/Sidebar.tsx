"use client";

import { RagSettings, PROVIDERS, SEARCH_TYPES } from "@/lib/types";
import UploadPanel from "./UploadPanel";
import DocumentManager from "./DocumentManager";
import ConversationList from "./ConversationList";

interface Props {
  settings: RagSettings;
  onChange: (s: Partial<RagSettings>) => void;
  onUploadSuccess: (msg: string) => void;
  onUploadError: (msg: string) => void;
  docRefreshTrigger: number;
  onDocUploaded: () => void;
  // Conversation props
  activeConvId: string | null;
  convRefreshTrigger: number;
  onConvSelect: (id: string, title: string) => void;
  onNewConv: () => void;
}

export default function Sidebar({
  settings,
  onChange,
  onUploadSuccess,
  onUploadError,
  docRefreshTrigger,
  onDocUploaded,
  activeConvId,
  convRefreshTrigger,
  onConvSelect,
  onNewConv,
}: Props) {
  const providers = Object.keys(PROVIDERS);
  const models    = PROVIDERS[settings.provider] || [];
  const isMMR     = settings.searchType === "mmr";

  return (
    <aside className="sidebar">
      {/* Logo */}
      <div className="sidebar-header">
        <div className="sidebar-logo">
          <div className="sidebar-logo-icon">🧠</div>
          <span className="sidebar-logo-text">Cognitive RAG Hub</span>
        </div>
      </div>

      {/* Conversations */}
      <div className="sidebar-section">
        <div className="sidebar-section-title">🕘 Conversations</div>
        <ConversationList
          activeId={activeConvId}
          refreshTrigger={convRefreshTrigger}
          onSelect={onConvSelect}
          onNew={onNewConv}
          provider={settings.provider}
          modelName={settings.modelName}
          searchType={settings.searchType}
        />
      </div>

      {/* LLM Settings */}
      <div className="sidebar-section">
        <div className="sidebar-section-title">🤖 LLM Settings</div>

        <div className="control-group">
          <label className="control-label">Provider</label>
          <div className="control-select-wrapper">
            <select
              className="control-select"
              value={settings.provider}
              onChange={(e) =>
                onChange({ provider: e.target.value, modelName: PROVIDERS[e.target.value][0] })
              }
            >
              {providers.map((p) => <option key={p} value={p}>{p}</option>)}
            </select>
          </div>
        </div>

        <div className="control-group">
          <label className="control-label">Model</label>
          <div className="control-select-wrapper">
            <select
              className="control-select"
              value={settings.modelName}
              onChange={(e) => onChange({ modelName: e.target.value })}
            >
              {models.map((m) => <option key={m} value={m}>{m}</option>)}
            </select>
          </div>
        </div>

        <div className="control-group">
          <label className="control-label">
            Memory Depth ({settings.memoryDepth} turn{settings.memoryDepth !== 1 ? "s" : ""})
          </label>
          <div className="range-row">
            <input
              type="range"
              className="control-range"
              min={0}
              max={10}
              value={settings.memoryDepth}
              onChange={(e) => onChange({ memoryDepth: parseInt(e.target.value) })}
            />
            <span className="range-value">{settings.memoryDepth}</span>
          </div>
        </div>
      </div>

      {/* Retrieval Settings */}
      <div className="sidebar-section">
        <div className="sidebar-section-title">🔍 Retrieval Settings</div>

        <div className="control-group">
          <label className="control-label">Search Type</label>
          <div className="control-select-wrapper">
            <select
              className="control-select"
              value={settings.searchType}
              onChange={(e) => onChange({ searchType: e.target.value })}
            >
              {SEARCH_TYPES.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
            </select>
          </div>
        </div>

        <div className="control-group">
          <label className="control-label">Retrieve (k)</label>
          <div className="range-row">
            <input
              type="range"
              className="control-range"
              min={1}
              max={10}
              value={settings.k}
              onChange={(e) => onChange({ k: parseInt(e.target.value) })}
            />
            <span className="range-value">{settings.k}</span>
          </div>
        </div>

        {isMMR && (
          <>
            <div className="control-group">
              <label className="control-label">Fetch Pool (fetch_k)</label>
              <div className="range-row">
                <input
                  type="range"
                  className="control-range"
                  min={settings.k}
                  max={30}
                  value={settings.fetchK}
                  onChange={(e) => onChange({ fetchK: parseInt(e.target.value) })}
                />
                <span className="range-value">{settings.fetchK}</span>
              </div>
            </div>

            <div className="control-group">
              <label className="control-label">
                Diversity (λ = {settings.lambdaMult.toFixed(1)})
              </label>
              <div className="range-row">
                <input
                  type="range"
                  className="control-range"
                  min={0}
                  max={1}
                  step={0.1}
                  value={settings.lambdaMult}
                  onChange={(e) => onChange({ lambdaMult: parseFloat(e.target.value) })}
                />
                <span className="range-value">{settings.lambdaMult.toFixed(1)}</span>
              </div>
            </div>
          </>
        )}
      </div>

      {/* Upload */}
      <div className="sidebar-section">
        <div className="sidebar-section-title">📤 Upload Documents</div>
        <UploadPanel
          onSuccess={onUploadSuccess}
          onError={onUploadError}
          onUploaded={onDocUploaded}
        />
      </div>

      {/* Document Manager */}
      <div className="sidebar-section">
        <div className="sidebar-section-title">📂 Document Library</div>
        <DocumentManager
          refreshTrigger={docRefreshTrigger}
          onSuccess={onUploadSuccess}
          onError={onUploadError}
        />
      </div>
    </aside>
  );
}
