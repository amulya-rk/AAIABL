import re
import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.db.models import User, KnowledgeDocument
from app.schemas import KnowledgeDocCreate, KnowledgeDocOut, KBSearchRequest, KBSearchResult
from app.api.deps import get_current_user, get_current_staff
from app.services.rag_service import rag_service

router = APIRouter(prefix="/kb", tags=["Knowledge Base & RAG"])

@router.post("/documents", response_model=KnowledgeDocOut)
def upload_knowledge_document(
    doc_in: KnowledgeDocCreate,
    current_user: User = Depends(get_current_staff),
    db: Session = Depends(get_db)
):
    """Upload and ingest a new policy document into ChromaDB and relational metadata (Staff only)."""
    slug = re.sub(r"[^a-z0-9]+", "_", doc_in.title.lower()).strip("_")[:30] or "doc"
    source_file = f"kb_{slug}_{uuid.uuid4().hex[:6]}.md"
    doc = rag_service.ingest_document(
        title=doc_in.title,
        content=doc_in.content,
        category=doc_in.category,
        source_file=source_file,
        uploaded_by=current_user.id,
        db=db
    )
    return KnowledgeDocOut.model_validate(doc)

@router.get("/documents", response_model=List[KnowledgeDocOut])
def list_knowledge_documents(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """List all ingested knowledge documents."""
    docs = db.query(KnowledgeDocument).order_by(KnowledgeDocument.created_at.desc()).all()
    return [KnowledgeDocOut.model_validate(d) for d in docs]

@router.delete("/documents/{id}")
def delete_knowledge_document(
    id: str,
    current_user: User = Depends(get_current_staff),
    db: Session = Depends(get_db)
):
    """Delete a knowledge document and its vector embeddings (Staff only)."""
    doc = db.query(KnowledgeDocument).filter(KnowledgeDocument.id == id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    # Remove from Chroma collection if exists
    if rag_service.collection:
        try:
            # Query and delete chunks
            rag_service.collection.delete(where={"document_id": id})
        except Exception:
            pass

    # Remove from in-memory cache
    rag_service._in_memory_chunks = [c for c in rag_service._in_memory_chunks if c["document_id"] != id]

    db.delete(doc)
    db.commit()
    return {"message": f"Document '{doc.title}' deleted successfully"}

@router.post("/search", response_model=List[KBSearchResult])
def test_search_kb(
    search_req: KBSearchRequest,
    current_user: User = Depends(get_current_user)
):
    """Test semantic retrieval quality against ChromaDB vector index."""
    chunks = rag_service.search(
        query=search_req.query,
        top_k=search_req.top_k,
        category=search_req.category
    )
    return [
        KBSearchResult(
            document_id=c.get("document_id") or "doc-kb",
            title=c.get("title", "Policy Document"),
            category=c.get("category", "General"),
            snippet=c.get("snippet", ""),
            score=c.get("score", 0.0)
        )
        for c in chunks
    ]
