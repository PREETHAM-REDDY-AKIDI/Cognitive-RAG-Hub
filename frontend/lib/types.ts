// Shared types used across the frontend

export interface Source {
  content: string;
  source: string;
  page: number | null;
}

export interface Message {
  id: string;
  role: "user" | "ai";
  content: string;
  sources?: Source[];
  timestamp: Date;
  streaming?: boolean;   // true while tokens are still arriving
  question?: string;     // the user question this AI msg answers (for eval)
}

export interface RagSettings {
  provider: string;
  modelName: string;
  searchType: string;
  k: number;
  fetchK: number;
  lambdaMult: number;
  memoryDepth: number;   // how many past turns to include
}

export const PROVIDERS: Record<string, string[]> = {
  "Mistral AI":    ["mistral-small-2506", "mistral-large-latest"],
  "OpenAI":        ["gpt-4o-mini", "gpt-4o"],
  "Google Gemini": ["gemini-1.5-flash", "gemini-1.5-pro"],
};

export const SEARCH_TYPES = [
  { value: "similarity", label: "Similarity Search" },
  { value: "mmr",        label: "MMR — Diverse Results" },
  { value: "hybrid",     label: "Hybrid (Vector + BM25)" },
];

export const API_BASE = "http://localhost:8000";
