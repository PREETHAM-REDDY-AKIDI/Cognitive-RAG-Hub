"use client";

import ReactMarkdown from "react-markdown";
import { Message } from "@/lib/types";
import SourcesPanel from "./SourcesPanel";
import EvalBadge from "./EvalBadge";

interface Props {
  message: Message;
}

function formatTime(d: Date): string {
  return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

export default function MessageBubble({ message }: Props) {
  const isUser = message.role === "user";

  return (
    <div className={`message-row ${isUser ? "user" : ""}`}>
      {/* Avatar */}
      <div className={`message-avatar ${isUser ? "user" : "ai"}`}>
        {isUser ? "👤" : "🧠"}
      </div>

      {/* Content */}
      <div className="message-content">
        <div className={`message-bubble ${isUser ? "user" : "ai"}`}>
          {isUser ? (
            <span>{message.content}</span>
          ) : (
            <>
              <ReactMarkdown>{message.content}</ReactMarkdown>
              {message.streaming && <span className="streaming-cursor" />}
            </>
          )}
        </div>

        {/* Sources + Eval (only for completed AI messages) */}
        {!isUser && !message.streaming && (
          <>
            {message.sources && message.sources.length > 0 && (
              <SourcesPanel sources={message.sources} />
            )}
            {message.sources && message.sources.length > 0 && (
              <EvalBadge
                question={message.question || ""}
                answer={message.content}
                sources={message.sources}
              />
            )}
          </>
        )}

        <span className="message-time">{formatTime(message.timestamp)}</span>
      </div>
    </div>
  );
}
