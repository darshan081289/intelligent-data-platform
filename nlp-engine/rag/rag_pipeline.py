"""
RAG (Retrieval-Augmented Generation) Pipeline.
Components: Document Loader → Chunking → Embedding → Vector Store → LLM Answer.
"""

from dataclasses import dataclass, field
from typing import Any

import structlog

logger = structlog.get_logger(__name__)


@dataclass
class Document:
    content: str
    metadata: dict = field(default_factory=dict)
    doc_id: str = ""


@dataclass
class RAGResult:
    question: str
    answer: str
    source_documents: list[Document]
    retrieval_scores: list[float]


class DocumentLoader:
    """Load documents from various sources into Document objects."""

    def load_text(self, text: str, metadata: dict | None = None) -> Document:
        return Document(content=text, metadata=metadata or {})

    def load_file(self, path: str) -> list[Document]:
        """Load a text/PDF/Markdown file."""
        import pathlib
        p = pathlib.Path(path)
        suffix = p.suffix.lower()
        if suffix == ".pdf":
            return self._load_pdf(path)
        return [Document(content=p.read_text(encoding="utf-8"), metadata={"source": path})]

    def _load_pdf(self, path: str) -> list[Document]:
        try:
            import pdfplumber
            docs = []
            with pdfplumber.open(path) as pdf:
                for i, page in enumerate(pdf.pages):
                    text = page.extract_text() or ""
                    docs.append(Document(content=text, metadata={"source": path, "page": i + 1}))
            return docs
        except ImportError:
            logger.warning("pdfplumber not installed, returning empty")
            return []


class TextChunker:
    """Split documents into overlapping chunks for embedding."""

    def __init__(self, chunk_size: int = 500, chunk_overlap: int = 50) -> None:
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def chunk(self, document: Document) -> list[Document]:
        text = document.content
        chunks = []
        step = self.chunk_size - self.chunk_overlap
        for start in range(0, len(text), step):
            chunk_text = text[start : start + self.chunk_size]
            if chunk_text.strip():
                chunks.append(Document(content=chunk_text, metadata={**document.metadata, "chunk_start": start}))
        return chunks


class EmbeddingEngine:
    """Generate dense embeddings for text using sentence-transformers."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2") -> None:
        self.model_name = model_name
        self._model = None

    def _load(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(self.model_name)
        return self._model

    def embed(self, texts: list[str]) -> list[list[float]]:
        model = self._load()
        embeddings = model.encode(texts, normalize_embeddings=True)
        return embeddings.tolist()


class VectorStore:
    """
    In-memory vector store with cosine similarity retrieval.
    For production, replace with Weaviate, Pinecone or pgvector.
    """

    def __init__(self) -> None:
        self._documents: list[Document] = []
        self._embeddings: list[list[float]] = []

    def add_documents(self, documents: list[Document], embeddings: list[list[float]]) -> None:
        self._documents.extend(documents)
        self._embeddings.extend(embeddings)
        logger.info("Documents added to vector store", count=len(documents))

    def search(self, query_embedding: list[float], top_k: int = 5) -> list[tuple[Document, float]]:
        import numpy as np
        if not self._embeddings:
            return []
        matrix = np.array(self._embeddings)
        query = np.array(query_embedding)
        scores = (matrix @ query) / (np.linalg.norm(matrix, axis=1) * np.linalg.norm(query) + 1e-8)
        top_indices = scores.argsort()[::-1][:top_k]
        return [(self._documents[i], float(scores[i])) for i in top_indices]


class RAGPipeline:
    """End-to-end RAG pipeline for question answering over documents."""

    def __init__(
        self,
        embedding_model: str = "all-MiniLM-L6-v2",
        llm_model: str | None = None,
        chunk_size: int = 500,
    ) -> None:
        self.loader = DocumentLoader()
        self.chunker = TextChunker(chunk_size=chunk_size)
        self.embedder = EmbeddingEngine(embedding_model)
        self.store = VectorStore()
        self.llm_model = llm_model

    def ingest(self, documents: list[Document]) -> int:
        """Chunk, embed, and index a list of documents."""
        all_chunks: list[Document] = []
        for doc in documents:
            all_chunks.extend(self.chunker.chunk(doc))

        texts = [c.content for c in all_chunks]
        embeddings = self.embedder.embed(texts)
        self.store.add_documents(all_chunks, embeddings)
        logger.info("RAG pipeline ingested chunks", total_chunks=len(all_chunks))
        return len(all_chunks)

    def query(self, question: str, top_k: int = 5) -> RAGResult:
        """Retrieve relevant chunks and generate an answer with an LLM."""
        q_embedding = self.embedder.embed([question])[0]
        results = self.store.search(q_embedding, top_k=top_k)
        source_docs = [r[0] for r in results]
        scores = [r[1] for r in results]
        context = "\n\n".join([d.content for d in source_docs])

        answer = self._generate_answer(question, context)
        return RAGResult(
            question=question,
            answer=answer,
            source_documents=source_docs,
            retrieval_scores=scores,
        )

    def _generate_answer(self, question: str, context: str) -> str:
        """Generate an answer using an LLM if available."""
        try:
            from langchain_openai import ChatOpenAI
            from langchain.prompts import PromptTemplate
            from core.config import settings

            llm = ChatOpenAI(model=self.llm_model or settings.LLM_MODEL, temperature=0.1,
                             openai_api_key=settings.OPENAI_API_KEY)
            prompt = PromptTemplate.from_template(
                "Use the following context to answer the question.\n\nContext:\n{context}\n\nQuestion: {question}\n\nAnswer:"
            )
            chain = prompt | llm
            response = chain.invoke({"context": context[:3000], "question": question})
            return response.content
        except Exception as exc:
            logger.warning("LLM answer generation fallback", error=str(exc))
            # Return best matching chunk as fallback
            return context[:500] if context else "No relevant information found."
