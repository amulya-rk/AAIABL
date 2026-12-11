import os
import glob
import math
import uuid
import re
import hashlib
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.logging import logger
from app.db.models import KnowledgeDocument

_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "can", "could",
    "do", "does", "for", "from", "had", "has", "have", "he", "her", "here",
    "him", "his", "how", "i", "if", "in", "into", "is", "it", "its", "just",
    "me", "my", "no", "not", "of", "on", "or", "our", "out", "she", "so",
    "some", "that", "the", "their", "them", "then", "there", "these", "they",
    "this", "to", "too", "up", "us", "was", "we", "were", "what", "when",
    "where", "which", "who", "why", "will", "with", "would", "you", "your",
}


class LocalHashEmbeddingFunction:
    """100% offline, deterministic local embedding function implementing ChromaDB's EmbeddingFunction interface."""

    def __init__(self, dim: int = 256):
        self.dim = dim

    @staticmethod
    def name() -> str:
        return "LocalHashEmbeddingFunctionV2"

    def get_config(self) -> Dict[str, Any]:
        return {"dim": self.dim}

    @staticmethod
    def build_from_config(config: Dict[str, Any]) -> "LocalHashEmbeddingFunction":
        return LocalHashEmbeddingFunction(dim=int(config.get("dim", 256)))

    def is_legacy(self) -> bool:
        return False

    def default_space(self) -> str:
        return "cosine"

    def supported_spaces(self) -> List[str]:
        return ["cosine", "l2", "ip"]

    @staticmethod
    def validate_config(config: Dict[str, Any]) -> None:
        return

    def validate_config_update(self, old_config: Dict[str, Any], new_config: Dict[str, Any]) -> None:
        return

    @staticmethod
    def _token_bucket(token: str, dim: int) -> int:
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=4).digest()
        return int.from_bytes(digest, "little") % dim

    def __call__(self, input: List[str]) -> List[List[float]]:
        embeddings = []
        for text in input:
            vec = [0.0] * self.dim
            words = [w for w in re.findall(r"\b\w+\b", text.lower()) if w not in _STOPWORDS and len(w) > 1]
            if not words:
                words = re.findall(r"\b\w+\b", text.lower())
            for i, w in enumerate(words):
                vec[self._token_bucket(f"u:{w}", self.dim)] += 1.0
                if i + 1 < len(words):
                    vec[self._token_bucket(f"b:{w}_{words[i + 1]}", self.dim)] += 0.7
            norm = math.sqrt(sum(x * x for x in vec)) or 1.0
            embeddings.append([x / norm for x in vec])
        return embeddings

    def embed_query(self, input: List[str]) -> List[List[float]]:
        return self.__call__(input)


class RAGService:
    def __init__(self):
        self.persist_dir = settings.CHROMA_PERSIST_DIR
        os.makedirs(self.persist_dir, exist_ok=True)
        self.client = None
        self.collection = None
        self._in_memory_chunks: List[Dict[str, Any]] = []
        self._init_chroma()

    def _init_chroma(self):
        try:
            import chromadb
            from chromadb.config import Settings as ChromaSettings
            self.client = chromadb.PersistentClient(
                path=self.persist_dir,
                settings=ChromaSettings(anonymized_telemetry=False, is_persistent=True),
            )
            self.embedding_fn = LocalHashEmbeddingFunction(dim=256)
            self.collection = self.client.get_or_create_collection(
                name="support_knowledge_base_v2",
                embedding_function=self.embedding_fn,
                metadata={"hnsw:space": "cosine"},
            )
            logger.info("ChromaDB vector collection 'support_knowledge_base_v2' initialized with deterministic local embeddings.")
        except Exception as e:
            logger.warning(f"ChromaDB client initialization warning: {e}. Using resilient in-memory index.")

    @staticmethod
    def _default_kb_folder() -> Optional[str]:
        base_dir = os.path.dirname(os.path.abspath(__file__))
        candidates = [
            os.path.abspath(os.path.join(base_dir, "..", "..", "..", "data", "kb_docs")),
            os.path.abspath(os.path.join(base_dir, "..", "..", "data", "kb_docs")),
        ]
        for kb_path in candidates:
            if os.path.exists(kb_path):
                return kb_path
        return None

    def _auto_ingest_default_kb(self, db: Optional[Session] = None):
        """Auto-ingests data/kb_docs on initialization or DB sync."""
        kb_path = self._default_kb_folder()
        if kb_path:
            self.ingest_kb_folder(kb_path, db=db)

    def sync_default_kb(self, db: Session):
        """Synchronize default data/kb_docs files with relational KnowledgeDocument records and ChromaDB."""
        self._auto_ingest_default_kb(db=db)

    def chunk_text(self, text: str, chunk_size: int = 700, chunk_overlap: int = 100) -> List[str]:
        """Split text into manageable chunks with overlap."""
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
        chunks = []
        current_chunk = ""

        for p in paragraphs:
            if len(current_chunk) + len(p) <= chunk_size:
                current_chunk += ("\n\n" + p if current_chunk else p)
            else:
                if current_chunk:
                    chunks.append(current_chunk)
                    overlap_text = current_chunk[-chunk_overlap:] if len(current_chunk) > chunk_overlap else current_chunk
                    current_chunk = overlap_text + "\n\n" + p
                else:
                    sentences = re.split(r'(?<=[.!?])\s+', p)
                    sub_chunk = ""
                    for s in sentences:
                        if len(sub_chunk) + len(s) <= chunk_size:
                            sub_chunk += (" " + s if sub_chunk else s)
                        else:
                            if sub_chunk:
                                chunks.append(sub_chunk)
                            sub_chunk = s
                    if sub_chunk:
                        current_chunk = sub_chunk

        if current_chunk:
            chunks.append(current_chunk)
        return chunks if chunks else [text]

    def ingest_document(
        self,
        title: str,
        content: str,
        category: str,
        source_file: str,
        uploaded_by: Optional[str] = None,
        db: Optional[Session] = None
    ) -> KnowledgeDocument:
        doc_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"resolveai:{source_file}"))
        chunks = self.chunk_text(content)

        db_doc = None
        if db:
            existing = db.query(KnowledgeDocument).filter(KnowledgeDocument.source_file == source_file).first()
            if existing:
                existing.title = title
                existing.category = category
                existing.chunk_count = len(chunks)
                db_doc = existing
            else:
                db_doc = KnowledgeDocument(
                    id=doc_id,
                    title=title,
                    source_file=source_file,
                    category=category,
                    chunk_count=len(chunks),
                    uploaded_by=uploaded_by
                )
                db.add(db_doc)
            db.commit()
            db.refresh(db_doc)
            doc_id = db_doc.id

        if self.collection:
            try:
                ids = [f"{doc_id}_chunk_{i}" for i in range(len(chunks))]
                metadatas = [
                    {"document_id": doc_id, "title": title, "category": category, "chunk_index": i}
                    for i in range(len(chunks))
                ]
                self.collection.upsert(
                    ids=ids,
                    documents=chunks,
                    metadatas=metadatas
                )
            except Exception as e:
                logger.error(f"Failed to upsert chunks into ChromaDB: {e}")

        # In-memory registration
        self._in_memory_chunks = [c for c in self._in_memory_chunks if c["source_file"] != source_file]
        for i, chunk in enumerate(chunks):
            self._in_memory_chunks.append({
                "id": f"{doc_id}_chunk_{i}",
                "document_id": doc_id,
                "title": title,
                "source_file": source_file,
                "category": category,
                "chunk": chunk
            })

        logger.info(f"Ingested document '{title}' ({len(chunks)} chunks).")
        return db_doc or KnowledgeDocument(id=doc_id, title=title, source_file=source_file, category=category, chunk_count=len(chunks))

    def ingest_kb_folder(self, folder_path: str, db: Optional[Session] = None):
        if not os.path.exists(folder_path):
            return

        category_map = {
            "payment": "Payment",
            "refund": "Payment",
            "shipping": "Order",
            "order": "Order",
            "password": "Account",
            "account": "Account",
            "warranty": "Technical",
            "damaged": "Order",
            "contact": "General",
            "subscription": "Payment"
        }

        files = glob.glob(os.path.join(folder_path, "*.*"))
        for fpath in files:
            ext = os.path.splitext(fpath)[1].lower()
            if ext in [".md", ".txt"]:
                basename = os.path.basename(fpath)
                try:
                    with open(fpath, "r", encoding="utf-8") as f:
                        text = f.read()
                    first_line = text.strip().split("\n")[0].lstrip("#").strip()
                    title = first_line if first_line else basename

                    cat = "General"
                    lower_base = basename.lower()
                    for k, v in category_map.items():
                        if k in lower_base:
                            cat = v
                            break

                    self.ingest_document(
                        title=title,
                        content=text,
                        category=cat,
                        source_file=basename,
                        db=db
                    )
                except Exception as e:
                    logger.error(f"Error reading file {fpath}: {e}")

    def _query_chroma(
        self,
        query: str,
        top_k: int,
        category: Optional[str],
        min_score: float,
    ) -> List[Dict[str, Any]]:
        if not self.collection:
            return []
        try:
            where_filter = {"category": category} if (category and category not in ["Other", "General", "all"]) else None
            chroma_res = self.collection.query(
                query_texts=[query],
                n_results=top_k,
                where=where_filter,
            )
            results: List[Dict[str, Any]] = []
            if chroma_res and chroma_res.get("documents") and chroma_res["documents"][0]:
                docs = chroma_res["documents"][0]
                metas = chroma_res["metadatas"][0]
                distances = chroma_res["distances"][0] if chroma_res.get("distances") else [0.2] * len(docs)

                for doc_text, meta, dist in zip(docs, metas, distances):
                    score = max(0.0, min(1.0, 1.0 - (dist if dist is not None else 0.2)))
                    if score >= min_score:
                        results.append({
                            "document_id": meta.get("document_id"),
                            "title": meta.get("title", "Policy Document"),
                            "category": meta.get("category", "General"),
                            "snippet": doc_text,
                            "score": round(score, 3),
                        })
            return results
        except Exception as e:
            logger.warning(f"ChromaDB search query note: {e}")
            return []

    def search(
        self,
        query: str,
        top_k: int = 4,
        category: Optional[str] = None,
        min_score: float = 0.22,
    ) -> List[Dict[str, Any]]:
        # 1. Try ChromaDB with category filter first, then fallback to unfiltered ChromaDB
        results = self._query_chroma(query, top_k, category, min_score)
        if not results and category and category not in ["Other", "General", "all"]:
            results = self._query_chroma(query, top_k, None, min_score)

        # Combine or enrich with keyword matcher when Chroma yields nothing above threshold
        keyword_results = self._fallback_keyword_search(query, top_k, category)
        if results:
            # Boost score if non-stopword keyword overlap also confirms relevance
            query_terms = {
                w for w in re.findall(r"\b\w{3,}\b", query.lower())
                if w not in _STOPWORDS
            }
            if query_terms:
                verified = []
                for item in results:
                    haystack = (item["snippet"] + " " + item["title"]).lower()
                    overlap = sum(1 for t in query_terms if t in haystack)
                    if overlap > 0 or item["score"] >= 0.45:
                        verified.append(item)
                if verified:
                    return verified
                # If no query terms overlapped at all, fall back to keyword search check
                return keyword_results
            return results

        # 2. Resilient keyword & semantic matcher
        return keyword_results

    def _fallback_keyword_search(self, query: str, top_k: int = 4, category: Optional[str] = None) -> List[Dict[str, Any]]:
        query_words = {
            w for w in re.findall(r"\b\w{3,}\b", query.lower())
            if w not in _STOPWORDS
        }
        if not query_words:
            query_words = {w for w in re.findall(r"\b\w+\b", query.lower()) if w not in _STOPWORDS}
        if not query_words:
            return []

        scored_chunks = []
        for item in self._in_memory_chunks:
            cat_boost = 1.0
            if category and category not in ["Other", "General", "all"] and item["category"] != category:
                cat_boost = 0.88

            text = item["chunk"].lower()
            title = item["title"].lower()

            matches = sum(1 for w in query_words if w in text or w in title)
            title_matches = sum(1 for w in query_words if w in title)

            if matches > 0:
                ratio = matches / max(len(query_words), 1)
                if title_matches >= 1 and ratio >= 0.35:
                    norm_score = min(0.95, 0.72 + ratio * 0.22) * cat_boost
                elif matches >= 2 and ratio >= 0.50:
                    norm_score = min(0.90, 0.68 + ratio * 0.20) * cat_boost
                else:
                    norm_score = min(0.58, 0.25 + ratio * 0.45) * cat_boost
                scored_chunks.append({
                    "document_id": item["document_id"],
                    "title": item["title"],
                    "category": item["category"],
                    "snippet": item["chunk"],
                    "score": round(norm_score, 3),
                })

        scored_chunks.sort(key=lambda x: x["score"], reverse=True)
        return scored_chunks[:top_k]

rag_service = RAGService()
