import os
import shutil
from typing import Optional, AsyncIterator

from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_mistralai import ChatMistralAI
from langchain_openai import ChatOpenAI
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.messages import HumanMessage, AIMessage
from langchain_core.documents import Document
from langchain_community.retrievers import BM25Retriever
from langchain_community.document_loaders import PyPDFLoader, TextLoader, Docx2txtLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter

try:
    from langchain.retrievers import EnsembleRetriever
except ImportError:
    from langchain_classic.retrievers import EnsembleRetriever

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "..", ".env"))

UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "..", "uploads")
DB_DIR     = os.path.join(os.path.dirname(__file__), "..", "chroma_db_hf")

os.makedirs(UPLOAD_DIR, exist_ok=True)

# ── Embeddings ────────────────────────────────────────────────────────────────
_embedding_model: Optional[HuggingFaceEmbeddings] = None

def get_embeddings() -> HuggingFaceEmbeddings:
    global _embedding_model
    if _embedding_model is None:
        _embedding_model = HuggingFaceEmbeddings(
            model_name="sentence-transformers/all-MiniLM-L6-v2"
        )
    return _embedding_model


# ── Vector Store ──────────────────────────────────────────────────────────────
def get_vectorstore() -> Chroma:
    return Chroma(persist_directory=DB_DIR, embedding_function=get_embeddings())


def is_db_empty() -> bool:
    try:
        data = get_vectorstore().get()
        return not bool(data and data.get("ids"))
    except Exception:
        return True


# ── LLM ──────────────────────────────────────────────────────────────────────
def get_llm(provider: str, model_name: str):
    if provider == "Mistral AI":
        return ChatMistralAI(model=model_name)
    elif provider == "OpenAI":
        return ChatOpenAI(model=model_name)
    elif provider == "Google Gemini":
        return ChatGoogleGenerativeAI(
            model=model_name,
            google_api_key=os.environ.get("GOOGLE_API_KEY"),
        )
    raise ValueError(f"Unknown provider: {provider}")


# ── Document Ingestion ────────────────────────────────────────────────────────
def process_documents(file_paths: list[str]) -> int:
    docs = []
    for path in file_paths:
        name = os.path.basename(path).lower()
        if name.endswith(".pdf"):
            loader = PyPDFLoader(path)
        elif name.endswith(".txt"):
            loader = TextLoader(path)
        elif name.endswith(".docx"):
            loader = Docx2txtLoader(path)
        else:
            continue
        docs.extend(loader.load())

    if not docs:
        return 0

    splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
    chunks = splitter.split_documents(docs)
    Chroma.from_documents(documents=chunks, embedding=get_embeddings(), persist_directory=DB_DIR)
    return len(chunks)


# ── Document Management ───────────────────────────────────────────────────────
def get_indexed_files() -> list[str]:
    try:
        data = get_vectorstore().get()
        if not data or not data.get("metadatas"):
            return []
        sources: set[str] = set()
        for meta in data["metadatas"]:
            if meta and "source" in meta:
                sources.add(os.path.basename(meta["source"]))
        return sorted(sources)
    except Exception:
        return []


def delete_file(filename: str) -> bool:
    try:
        vs = get_vectorstore()
        file_path = os.path.join(UPLOAD_DIR, filename)
        vs.delete(where={"source": file_path})
        if os.path.exists(file_path):
            os.remove(file_path)
        return True
    except Exception as e:
        print(f"Error deleting {filename}: {e}")
        return False


def wipe_database() -> bool:
    try:
        if os.path.exists(DB_DIR):
            shutil.rmtree(DB_DIR)
        if os.path.exists(UPLOAD_DIR):
            shutil.rmtree(UPLOAD_DIR)
        os.makedirs(UPLOAD_DIR, exist_ok=True)
        return True
    except Exception as e:
        print(f"Error wiping database: {e}")
        return False


# ── Shared retrieval helper ───────────────────────────────────────────────────
def _retrieve(
    question: str,
    search_type: str,
    k: int,
    fetch_k: int,
    lambda_mult: float,
) -> list[Document]:
    vs = get_vectorstore()

    if search_type == "similarity":
        return vs.as_retriever(search_type="similarity", search_kwargs={"k": k}).invoke(question)

    if search_type == "mmr":
        return vs.as_retriever(
            search_type="mmr",
            search_kwargs={"k": k, "fetch_k": fetch_k, "lambda_mult": lambda_mult},
        ).invoke(question)

    # hybrid
    chroma_ret = vs.as_retriever(search_type="similarity", search_kwargs={"k": k})
    raw = vs.get()
    bm25_docs = [
        Document(page_content=t, metadata=m or {})
        for t, m in zip(raw.get("documents", []), raw.get("metadatas") or [{}] * len(raw.get("documents", [])))
    ] if raw and raw.get("documents") else []

    if bm25_docs:
        bm25_ret = BM25Retriever.from_documents(bm25_docs)
        bm25_ret.k = k
        return EnsembleRetriever(retrievers=[chroma_ret, bm25_ret], weights=[0.5, 0.5]).invoke(question)
    return chroma_ret.invoke(question)


# ── Prompt builder (with memory) ─────────────────────────────────────────────
def _build_prompt(history: list[dict]) -> ChatPromptTemplate:
    if history:
        return ChatPromptTemplate.from_messages([
            ("system",
             "You are a helpful assistant that answers questions based strictly on the "
             "provided context. Be thorough and precise. If the answer is not in the "
             "context, say so clearly.\n\nContext:\n{context}"),
            MessagesPlaceholder(variable_name="history"),
            ("human", "{question}"),
        ])
    return ChatPromptTemplate.from_messages([
        ("system",
         "You are a helpful assistant that answers questions based strictly on the "
         "provided context. Be thorough and precise.\n\nContext:\n{context}"),
        ("human", "{question}"),
    ])


def _history_to_messages(history: list[dict]):
    msgs = []
    for h in history:
        if h["role"] == "user":
            msgs.append(HumanMessage(content=h["content"]))
        else:
            msgs.append(AIMessage(content=h["content"]))
    return msgs


# ── Standard (non-streaming) RAG ─────────────────────────────────────────────
def query_rag(
    question: str,
    search_type: str = "similarity",
    k: int = 4,
    fetch_k: int = 10,
    lambda_mult: float = 0.5,
    provider: str = "Mistral AI",
    model_name: str = "mistral-small-2506",
    history: Optional[list[dict]] = None,
) -> dict:
    history = history or []
    docs = _retrieve(question, search_type, k, fetch_k, lambda_mult)
    context = "\n\n".join(d.page_content for d in docs)

    prompt = _build_prompt(history)
    prompt_vars: dict = {"context": context, "question": question}
    if history:
        prompt_vars["history"] = _history_to_messages(history)

    llm = get_llm(provider, model_name)
    response = llm.invoke(prompt.invoke(prompt_vars))

    return {
        "answer": response.content,
        "sources": [
            {
                "content": d.page_content,
                "source": os.path.basename(d.metadata.get("source", "Unknown")),
                "page": d.metadata.get("page"),
            }
            for d in docs
        ],
    }


# ── Streaming RAG ─────────────────────────────────────────────────────────────
async def stream_rag(
    question: str,
    search_type: str = "similarity",
    k: int = 4,
    fetch_k: int = 10,
    lambda_mult: float = 0.5,
    provider: str = "Mistral AI",
    model_name: str = "mistral-small-2506",
    history: Optional[list[dict]] = None,
) -> AsyncIterator[str]:
    """
    Async generator yielding SSE-formatted chunks:
      data: {"type":"token","value":"..."}
      data: {"type":"sources","value":[...]}
      data: {"type":"done"}
    """
    import json
    history = history or []
    docs = _retrieve(question, search_type, k, fetch_k, lambda_mult)
    context = "\n\n".join(d.page_content for d in docs)

    prompt = _build_prompt(history)
    prompt_vars: dict = {"context": context, "question": question}
    if history:
        prompt_vars["history"] = _history_to_messages(history)

    llm = get_llm(provider, model_name)
    final_prompt = prompt.invoke(prompt_vars)

    async for chunk in llm.astream(final_prompt):
        token = chunk.content
        if token:
            yield f"data: {json.dumps({'type': 'token', 'value': token})}\n\n"

    sources = [
        {
            "content": d.page_content,
            "source": os.path.basename(d.metadata.get("source", "Unknown")),
            "page": d.metadata.get("page"),
        }
        for d in docs
    ]
    yield f"data: {json.dumps({'type': 'sources', 'value': sources})}\n\n"
    yield f"data: {json.dumps({'type': 'done'})}\n\n"


# ── RAGAS Evaluation ──────────────────────────────────────────────────────────
def evaluate_answer(
    question: str,
    answer: str,
    contexts: list[str],
    ground_truth: Optional[str] = None,
) -> dict:
    """
    Run RAGAS metrics synchronously.
    Returns a dict of metric_name -> float score (0–1).
    """
    from datasets import Dataset
    from ragas import evaluate as ragas_evaluate
    from ragas.metrics import faithfulness, answer_relevancy, context_precision

    data: dict = {
        "question":  [question],
        "answer":    [answer],
        "contexts":  [contexts],
    }
    if ground_truth:
        data["ground_truth"] = [ground_truth]

    metrics = [faithfulness, answer_relevancy]
    if ground_truth:
        metrics.append(context_precision)

    dataset = Dataset.from_dict(data)
    result  = ragas_evaluate(dataset, metrics=metrics)

    scores: dict[str, float] = {}
    for metric in metrics:
        val = result[metric.name]
        scores[metric.name] = round(float(val), 3) if val is not None else None

    return scores
