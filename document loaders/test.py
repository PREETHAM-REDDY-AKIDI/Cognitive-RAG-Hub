from langchain_community.document_loaders import TextLoader
from langchain_text_splitters import CharacterTextSplitter

loader = TextLoader("document loaders/notes.txt")
docs = loader.load()

splitter = CharacterTextSplitter(
    separator="",
    chunk_size=10,
    chunk_overlap=0
)

chunks = splitter.split_documents(docs)
for i in chunks:
    print(i.page_content)
    print()
    print()