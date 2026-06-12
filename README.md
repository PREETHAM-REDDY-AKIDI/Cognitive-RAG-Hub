# Cognitive RAG Hub

A production-grade **Retrieval-Augmented Generation (RAG)** application with a **Next.js** frontend and **FastAPI** backend.

## ✨ Features

- 🌊 **Streaming responses** — tokens stream live into the chat using Server-Sent Events
- 🧠 **Conversation memory** — configurable turn-depth context passed to the LLM
- 🤖 **Multi-model support** — Mistral AI, OpenAI GPT-4o, Google Gemini
- 🔍 **Advanced retrieval** — Similarity, MMR, and Hybrid (Vector + BM25) search
- 📊 **RAGAS evaluation** — per-answer quality scoring (Faithfulness, Relevancy, Precision)
- 💾 **SQLite history** — conversations persist across sessions, loadable from sidebar
- 📂 **Document manager** — upload PDFs/TXTs/DOCX, delete individual files, reset DB

## 🏗️ Architecture

```
├── backend/
│   ├── rag.py       # Core RAG logic (embeddings, retrieval, streaming, eval)
│   ├── main.py      # FastAPI REST API
│   └── db.py        # SQLite persistence layer
├── frontend/        # Next.js 16 app
│   ├── app/
│   │   ├── globals.css   # Full dark glassmorphic design system
│   │   └── page.tsx      # Main chat interface
│   └── components/
│       ├── Sidebar.tsx
│       ├── MessageBubble.tsx
│       ├── SourcesPanel.tsx
│       ├── UploadPanel.tsx
│       ├── DocumentManager.tsx
│       ├── EvalBadge.tsx       # RAGAS score modal
│       └── ConversationList.tsx
```

## 🚀 Getting Started

### 1. Clone & set up environment

```bash
git clone https://github.com/PREETHAM-REDDY-AKIDI/Cognitive-RAG-Hub.git
cd Cognitive-RAG-Hub

python -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure API keys

```bash
cp .env.example .env
# Edit .env and fill in your keys
```

### 3. Run the backend

```bash
cd backend
../.venv/bin/uvicorn main:app --reload --port 8000
```

### 4. Run the frontend

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:3000** 🎉

## 🔑 API Keys Required

| Provider | Key Name | Get it at |
|---|---|---|
| Mistral AI | `MISTRAL_API_KEY` | [console.mistral.ai](https://console.mistral.ai) |
| OpenAI | `OPENAI_API_KEY` | [platform.openai.com](https://platform.openai.com) |
| Google Gemini | `GOOGLE_API_KEY` | [aistudio.google.com](https://aistudio.google.com) |

## 📡 API Endpoints

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/chat/stream` | Streaming RAG chat (SSE) |
| `POST` | `/api/evaluate` | RAGAS quality evaluation |
| `POST` | `/api/upload` | Upload & index documents |
| `GET` | `/api/documents` | List indexed files |
| `DELETE` | `/api/documents/{name}` | Delete a file |
| `DELETE` | `/api/reset` | Wipe vector store |
| `GET` | `/api/conversations` | List past conversations |
| `POST` | `/api/conversations` | Create conversation |
| `GET` | `/api/conversations/{id}/messages` | Load conversation |
| `DELETE` | `/api/conversations/{id}` | Delete conversation |
