import os
import shutil
import hashlib
from dotenv import load_dotenv

import streamlit as st
from langchain_chroma import Chroma
from langchain_mistralai import ChatMistralAI
from langchain_openai import ChatOpenAI
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_core.documents import Document
from langchain_community.retrievers import BM25Retriever
try:
    from langchain.retrievers import EnsembleRetriever
except ImportError:
    from langchain_classic.retrievers import EnsembleRetriever

from langchain_community.document_loaders import (
    PyPDFLoader,
    TextLoader,
    Docx2txtLoader
)

from langchain_text_splitters import RecursiveCharacterTextSplitter

# Load environment variables
load_dotenv()

UPLOAD_DIR = "uploads"
DB_DIR = "chroma_db_hf"

os.makedirs(UPLOAD_DIR, exist_ok=True)

# -------------------------
# PAGE CONFIG
# -------------------------
st.set_page_config(
    page_title="Cognitive RAG Hub",
    page_icon="🧠",
    layout="wide"
)

# -------------------------
# CUSTOM CSS (Premium Dark Theme & Glassmorphism)
# -------------------------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700&display=swap');

/* Main Container Styling */
.stApp {
    background-color: #0b0f19;
    color: #e2e8f0;
    font-family: 'Outfit', sans-serif;
}

/* Sidebar Custom Styling */
[data-testid="stSidebar"] {
    background: rgba(15, 23, 42, 0.9) !important;
    backdrop-filter: blur(16px);
    border-right: 1px solid rgba(255, 255, 255, 0.08);
}

/* Titles and Headers */
h1, h2, h3 {
    font-family: 'Outfit', sans-serif;
    font-weight: 700;
}

.main-title {
    background: linear-gradient(135deg, #a78bfa 0%, #818cf8 50%, #6366f1 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    font-size: 2.8rem !important;
    margin-bottom: 0.5rem;
    font-weight: 700;
}

.subtitle {
    color: #94a3b8;
    font-size: 1.1rem;
    margin-bottom: 2rem;
}

/* Card Containers */
.glass-card {
    background: rgba(30, 41, 59, 0.45);
    border: 1px solid rgba(255, 255, 255, 0.06);
    border-radius: 12px;
    padding: 1.25rem;
    margin-bottom: 1rem;
    backdrop-filter: blur(10px);
}

/* Sidebar Sections styling */
.sidebar-header {
    font-size: 1.2rem;
    font-weight: 600;
    color: #f1f5f9;
    margin-top: 1rem;
    margin-bottom: 0.5rem;
    border-bottom: 1px solid rgba(255, 255, 255, 0.1);
    padding-bottom: 0.25rem;
}

/* Custom Scrollbar */
::-webkit-scrollbar {
    width: 8px;
    height: 8px;
}
::-webkit-scrollbar-track {
    background: #0f172a;
}
::-webkit-scrollbar-thumb {
    background: #1e293b;
    border-radius: 4px;
}
::-webkit-scrollbar-thumb:hover {
    background: #334155;
}

/* Clean Info boxes */
div.stAlert {
    background-color: rgba(30, 41, 59, 0.6) !important;
    color: #e2e8f0 !important;
    border: 1px solid rgba(99, 102, 241, 0.2) !important;
    border-radius: 8px !important;
}

</style>
""", unsafe_allow_html=True)

# -------------------------
# EMBEDDINGS
# -------------------------
@st.cache_resource
def get_embeddings():
    return HuggingFaceEmbeddings(
        model_name="sentence-transformers/all-MiniLM-L6-v2"
    )

embedding_model = get_embeddings()

# -------------------------
# VECTOR STORE LOADING
# -------------------------
@st.cache_resource
def get_vectorstore():
    return Chroma(
        persist_directory=DB_DIR,
        embedding_function=embedding_model
    )

# -------------------------
# BM25 RETRIEVER CACHING
# -------------------------
@st.cache_resource
def get_bm25_retriever(_vectorstore):
    try:
        data = _vectorstore.get()
        if not data or not data.get("documents"):
            return None
        
        docs = []
        # Reconstruct standard Langchain Documents
        for text, meta in zip(data["documents"], data["metadatas"] or [{}] * len(data["documents"])):
            docs.append(Document(page_content=text, metadata=meta))
            
        if not docs:
            return None
            
        return BM25Retriever.from_documents(docs)
    except Exception:
        return None

# -------------------------
# SYSTEM DETAILS & MANAGEMENT
# -------------------------
def get_indexed_files(vectorstore):
    try:
        data = vectorstore.get()
        if not data or not data.get("metadatas"):
            return []
        sources = set()
        for meta in data["metadatas"]:
            if meta and "source" in meta:
                sources.add(os.path.basename(meta["source"]))
        return sorted(list(sources))
    except Exception:
        return []

def is_db_empty(vectorstore):
    try:
        data = vectorstore.get()
        return not (data and data.get("ids"))
    except Exception:
        return True

def delete_file_from_db(vectorstore, filename):
    file_path = os.path.join(UPLOAD_DIR, filename)
    try:
        # Chroma expects exact matching dictionary for where clause
        vectorstore.delete(where={"source": file_path})
        if os.path.exists(file_path):
            os.remove(file_path)
        # Clear Streamlit cache so retrievers rebuild
        st.cache_resource.clear()
        return True
    except Exception as e:
        st.error(f"Error deleting file: {e}")
        return False

def wipe_database():
    try:
        if os.path.exists(DB_DIR):
            shutil.rmtree(DB_DIR)
        if os.path.exists(UPLOAD_DIR):
            shutil.rmtree(UPLOAD_DIR)
        os.makedirs(UPLOAD_DIR, exist_ok=True)
        st.cache_resource.clear()
        return True
    except Exception as e:
        st.error(f"Error wiping database: {e}")
        return False

# -------------------------
# DOCUMENT INGESTION
# -------------------------
def process_documents(files):
    docs = []
    for file in files:
        path = os.path.join(UPLOAD_DIR, file.name)
        with open(path, "wb") as f:
            f.write(file.getbuffer())

        if file.name.endswith(".pdf"):
            loader = PyPDFLoader(path)
        elif file.name.endswith(".txt"):
            loader = TextLoader(path)
        elif file.name.endswith(".docx"):
            loader = Docx2txtLoader(path)
        else:
            continue
        docs.extend(loader.load())

    if not docs:
        return 0

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=200
    )
    chunks = splitter.split_documents(docs)

    Chroma.from_documents(
        documents=chunks,
        embedding=embedding_model,
        persist_directory=DB_DIR
    )
    
    # Clear cache so next operations get the updated database
    st.cache_resource.clear()
    return len(chunks)

# -------------------------
# LLM INFERENCE UTILITIES
# -------------------------
def get_key_hash(key):
    return hashlib.sha256(key.encode('utf-8')).hexdigest() if key else ""

@st.cache_resource
def get_llm(provider, model_name, api_key_hash):
    if provider == "Mistral AI":
        return ChatMistralAI(model=model_name)
    elif provider == "OpenAI":
        return ChatOpenAI(model=model_name)
    elif provider == "Google Gemini":
        return ChatGoogleGenerativeAI(model=model_name, google_api_key=os.environ.get("GOOGLE_API_KEY"))

# -------------------------
# SIDEBAR CONTROLS
# -------------------------
with st.sidebar:
    st.markdown('<div style="text-align: center; margin-bottom: 20px;"><span style="font-size: 3rem;">🧠</span></div>', unsafe_allow_html=True)
    st.title("Cognitive RAG Hub")
    
    # 1. API Configuration & Fallbacks
    st.markdown('<div class="sidebar-header">🔑 API Keys</div>', unsafe_allow_html=True)
    
    # Read or request Mistral key
    env_mistral = os.environ.get("MISTRAL_API_KEY")
    if not env_mistral:
        mistral_key = st.text_input("Mistral API Key", type="password", help="Enter Mistral API Key if not configured in .env")
        if mistral_key:
            os.environ["MISTRAL_API_KEY"] = mistral_key
            
    # Read or request OpenAI key
    env_openai = os.environ.get("OPENAI_API_KEY")
    if not env_openai:
        openai_key = st.text_input("OpenAI API Key", type="password", help="Enter OpenAI API Key if not configured in .env")
        if openai_key:
            os.environ["OPENAI_API_KEY"] = openai_key

    # Read or request Google key
    env_google = os.environ.get("GOOGLE_API_KEY")
    if not env_google:
        google_key = st.text_input("Google API Key", type="password", help="Enter Google API Key if not configured in .env")
        if google_key:
            os.environ["GOOGLE_API_KEY"] = google_key

    # 2. LLM Model Settings
    st.markdown('<div class="sidebar-header">🤖 LLM Model Settings</div>', unsafe_allow_html=True)
    
    provider = st.selectbox(
        "LLM Provider",
        options=["Mistral AI", "OpenAI", "Google Gemini"]
    )
    
    if provider == "Mistral AI":
        model_name = st.selectbox("Model Name", options=["mistral-small-2506", "mistral-large-latest"])
        api_key = os.environ.get("MISTRAL_API_KEY")
    elif provider == "OpenAI":
        model_name = st.selectbox("Model Name", options=["gpt-4o-mini", "gpt-4o"])
        api_key = os.environ.get("OPENAI_API_KEY")
    elif provider == "Google Gemini":
        model_name = st.selectbox("Model Name", options=["gemini-1.5-flash", "gemini-1.5-pro"])
        api_key = os.environ.get("GOOGLE_API_KEY")
        
    # Check key presence
    if not api_key:
        st.warning(f"⚠️ {provider} API Key is missing! Set it above or in your .env file.")
        
    # 3. Retrieval Parameters
    st.markdown('<div class="sidebar-header">🔍 Retrieval Settings</div>', unsafe_allow_html=True)
    
    search_type = st.selectbox(
        "Search Type",
        options=["Similarity Search", "MMR (Maximal Marginal Relevance)", "Hybrid Search (Vector + BM25)"]
    )
    
    k = st.slider("Retrieve Chunks (k)", min_value=1, max_value=10, value=4)
    
    fetch_k = 10
    lambda_mult = 0.5
    if search_type == "MMR (Maximal Marginal Relevance)":
        fetch_k = st.slider("Fetch Chunks (fetch_k)", min_value=k, max_value=30, value=max(k*2, 10))
        lambda_mult = st.slider("Diversity (lambda)", min_value=0.0, max_value=1.0, value=0.5, step=0.1, help="Higher values represent more relevance, lower values represent more diversity.")

    # 4. Upload Documents
    st.markdown('<div class="sidebar-header">📤 Upload Documents</div>', unsafe_allow_html=True)
    
    uploaded_files = st.file_uploader(
        "Drop your files",
        type=["pdf", "txt", "docx"],
        accept_multiple_files=True,
        label_visibility="collapsed"
    )
    
    if st.button("Ingest Files", use_container_width=True):
        if uploaded_files:
            with st.spinner("Extracting & embedding documents..."):
                count = process_documents(uploaded_files)
            if count > 0:
                st.success(f"Successfully processed {count} text chunks!")
                st.rerun()
            else:
                st.error("No valid text extracted.")
        else:
            st.warning("Please upload files first.")

    # 5. Document Management
    st.markdown('<div class="sidebar-header">📂 Document Manager</div>', unsafe_allow_html=True)
    
    vstore = get_vectorstore()
    indexed_files = get_indexed_files(vstore)
    
    if indexed_files:
        for idx_file in indexed_files:
            col_name, col_del = st.columns([5, 1])
            with col_name:
                st.markdown(f"<span style='font-size:0.9rem;'>📄 {idx_file}</span>", unsafe_allow_html=True)
            with col_del:
                # Unique key for delete buttons
                if st.button("🗑️", key=f"del_{idx_file}", help=f"Delete {idx_file}"):
                    if delete_file_from_db(vstore, idx_file):
                        st.success(f"Deleted {idx_file}")
                        st.rerun()
        
        st.markdown("<div style='margin-top: 15px;'></div>", unsafe_allow_html=True)
        if st.button("Reset Database", type="secondary", use_container_width=True):
            if wipe_database():
                st.success("Database reset successfully.")
                st.rerun()
    else:
        st.info("No documents indexed yet.")

# -------------------------
# MAIN APP BODY
# -------------------------
st.markdown('<h1 class="main-title">Cognitive RAG Hub</h1>', unsafe_allow_html=True)
st.markdown('<p class="subtitle">An advanced multi-model RAG interface with similarity, MMR, and BM25 hybrid search.</p>', unsafe_allow_html=True)

# Chat History Setup
if "messages" not in st.session_state:
    st.session_state.messages = []

# Clear Chat UI option
col_title, col_clear = st.columns([6, 1])
with col_clear:
    if st.button("Clear Chat", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

# Empty State
vstore = get_vectorstore()
db_empty = is_db_empty(vstore)

if db_empty:
    st.info("👋 Welcome! Ingest documents in the sidebar first to construct the knowledge base, then start asking questions.")
elif not st.session_state.messages:
    st.success("✅ Knowledge base loaded. Type a query below to start exploring your documents!")

# Display Conversation History
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# User Chat Input
query = st.chat_input("Ask about your documents...")

if query:
    if db_empty:
        st.error("Please upload and process some documents in the sidebar first!")
    elif not api_key:
        st.error(f"Cannot process request. Please configure the API Key for {provider} in the sidebar.")
    else:
        # Append User Message
        st.session_state.messages.append({"role": "user", "content": query})
        with st.chat_message("user"):
            st.markdown(query)
            
        # Generate AI response
        with st.chat_message("assistant"):
            with st.spinner("Retrieving facts & reasoning..."):
                # 1. Retrieval
                if search_type == "Similarity Search":
                    retriever = vstore.as_retriever(
                        search_type="similarity",
                        search_kwargs={"k": k}
                    )
                    docs = retriever.invoke(query)
                elif search_type == "MMR (Maximal Marginal Relevance)":
                    retriever = vstore.as_retriever(
                        search_type="mmr",
                        search_kwargs={
                            "k": k,
                            "fetch_k": fetch_k,
                            "lambda_mult": lambda_mult
                        }
                    )
                    docs = retriever.invoke(query)
                elif search_type == "Hybrid Search (Vector + BM25)":
                    chroma_retriever = vstore.as_retriever(
                        search_type="similarity",
                        search_kwargs={"k": k}
                    )
                    bm25_retriever = get_bm25_retriever(vstore)
                    if bm25_retriever:
                        bm25_retriever.k = k
                        retriever = EnsembleRetriever(
                            retrievers=[chroma_retriever, bm25_retriever],
                            weights=[0.5, 0.5]
                        )
                        docs = retriever.invoke(query)
                    else:
                        docs = chroma_retriever.invoke(query)
                
                # Combine source chunks
                context = "\n\n".join(doc.page_content for doc in docs)
                
                # 2. Build Prompt
                prompt_template = ChatPromptTemplate.from_messages([
                    ("system", "You answer questions based on the provided context. Be thorough, clear, and refer to specific sources where possible."),
                    ("human", "Context:\n{context}\n\nQuestion:\n{question}")
                ])
                final_prompt = prompt_template.invoke({
                    "context": context,
                    "question": query
                })
                
                # 3. Model Inference
                try:
                    llm = get_llm(provider, model_name, get_key_hash(api_key))
                    response = llm.invoke(final_prompt)
                    answer = response.content
                    st.markdown(answer)
                    
                    # Store response
                    st.session_state.messages.append({"role": "assistant", "content": answer})
                    
                    # 4. Display Sources
                    if docs:
                        with st.expander("📖 View Sources"):
                            for i, doc in enumerate(docs):
                                source_name = os.path.basename(doc.metadata.get("source", "Unknown"))
                                page_num = doc.metadata.get("page", None)
                                page_info = f" (Page {page_num+1})" if page_num is not None else ""
                                st.markdown(f"**Source {i+1}:** `{source_name}`{page_info}")
                                st.write(doc.page_content)
                                st.markdown("---")
                except Exception as e:
                    st.error(f"Inference error: {e}")