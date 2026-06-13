"""知识库 RAG API 路由"""
from fastapi import APIRouter, HTTPException
from services.knowledge_base import get_knowledge_base
from config import AGENT_DIR
from schemas import KnowledgeAddRequest, KnowledgeSearchRequest

router = APIRouter(prefix="/api/knowledge", tags=["knowledge"])

@router.get("")
async def list_knowledge():
    kb = get_knowledge_base(str(AGENT_DIR))
    return {"documents": kb.list_documents()}

@router.post("")
async def add_knowledge_doc(body: KnowledgeAddRequest):
    kb = get_knowledge_base(str(AGENT_DIR))
    if not body.file_path or not body.content:
        raise HTTPException(status_code=400, detail="file_path and content required")
    count = kb.add_document(body.file_path, body.content, body.metadata)
    return {"status": "ok", "chunks_indexed": count}

@router.delete("/{file_path:path}")
async def remove_knowledge_doc(file_path: str):
    kb = get_knowledge_base(str(AGENT_DIR))
    kb.remove_document(file_path)
    return {"status": "ok"}

@router.delete("/conversation/{conv_id}")
async def clear_conversation_memory(conv_id: str):
    """清除指定对话的所有记忆"""
    kb = get_knowledge_base(str(AGENT_DIR))
    removed = kb.remove_by_conversation(conv_id)
    return {"status": "ok", "removed": removed}

@router.post("/search")
async def search_knowledge(body: KnowledgeSearchRequest):
    kb = get_knowledge_base(str(AGENT_DIR))
    results = kb.search(body.query, top_k=body.top_k)
    return {"results": results}
