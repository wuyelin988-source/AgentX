"""
Agent X - 知识库 RAG (Retrieval-Augmented Generation)
本地文件索引 + 向量检索 + 上下文增强

使用 SQLite FTS5 做轻量全文检索（无需额外向量数据库）
生产环境可升级为 chromadb / faiss
"""
import hashlib
import json
import os
import re
from datetime import datetime
from typing import Optional


class KnowledgeBase:
    """本地知识库：基于文件索引的全文检索"""

    def __init__(self, data_dir: str):
        self.data_dir = data_dir
        self.index_file = os.path.join(data_dir, 'knowledge_index.json')
        self.index = self._load_index()

    def _load_index(self) -> dict:
        if os.path.exists(self.index_file):
            with open(self.index_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {'documents': {}, 'last_updated': None}

    def _save_index(self):
        os.makedirs(self.data_dir, exist_ok=True)
        with open(self.index_file, 'w', encoding='utf-8') as f:
            json.dump(self.index, f, ensure_ascii=False, indent=2)

    def _hash_content(self, content: str) -> str:
        return hashlib.md5(content.encode('utf-8')).hexdigest()

    def _chunk_text(self, text: str, chunk_size: int = 500, overlap: int = 50) -> list[dict]:
        """将文本分割为重叠片段"""
        chunks = []
        NEWLINE = chr(10)
        lines = text.split(NEWLINE)
        current = []
        current_len = 0

        for line in lines:
            current.append(line)
            current_len += len(line) + 1
            if current_len >= chunk_size:
                chunk_text = NEWLINE.join(current).strip()
                if chunk_text:
                    chunks.append({'text': chunk_text, 'start': len(chunks)})
                current = current[-overlap:] if overlap else []
                current_len = sum(len(l) + 1 for l in current)

        if current:
            chunk_text = NEWLINE.join(current).strip()
            if chunk_text:
                chunks.append({'text': chunk_text, 'start': len(chunks)})

        return chunks

    def add_document(self, file_path: str, content: str, metadata: dict | None = None) -> int:
        """添加文档到知识库，返回索引的片段数"""
        content_hash = self._hash_content(content)

        if file_path in self.index['documents']:
            existing = self.index['documents'][file_path]
            if existing.get('content_hash') == content_hash:
                return len(existing.get('chunks', []))

        chunks = self._chunk_text(content)
        doc_entry = {
            'content_hash': content_hash,
            'indexed_at': datetime.now().isoformat(),
            'metadata': metadata or {},
            'chunks': chunks,
        }
        self.index['documents'][file_path] = doc_entry
        self.index['last_updated'] = datetime.now().isoformat()
        self._save_index()
        return len(chunks)

    def remove_document(self, file_path: str):
        """从知识库移除文档"""
        self.index['documents'].pop(file_path, None)
        self.index['last_updated'] = datetime.now().isoformat()
        self._save_index()

    def remove_by_conversation(self, conv_id: str) -> int:
        """清除指定对话的所有记忆，返回清除数量"""
        removed = 0
        to_remove = [p for p in self.index['documents'] if p.startswith(f"memory/conversations/{conv_id}/")]
        for p in to_remove:
            self.index['documents'].pop(p, None)
            removed += 1
        if removed:
            self.index['last_updated'] = datetime.now().isoformat()
            self._save_index()
        return removed

    def search(self, query: str, top_k: int = 5, min_score: float = 0.1) -> list[dict]:
        """基于 TF-IDF 加权的关键词检索"""
        B = chr(92)  # backslash
        pattern = re.compile('[a-zA-Z0-9]+|[' + B + 'u4e00-' + B + 'u9fff]')
        query_terms = list(pattern.findall(query.lower()))
        if not query_terms:
            return []

        # IDF：包含该词的文档数越少，权重越高
        total_docs = max(1, len(self.index['documents']))
        term_doc_count = {}
        for term in query_terms:
            count = 0
            for doc in self.index['documents'].values():
                chunk_texts = ' '.join(c['text'].lower() for c in doc.get('chunks', []))
                if term in pattern.findall(chunk_texts):
                    count += 1
            term_doc_count[term] = count

        import math as _math
        idf = {}
        for term, count in term_doc_count.items():
            idf[term] = _math.log(1 + (total_docs - count + 0.5) / (count + 0.5))

        results = []
        for file_path, doc in self.index['documents'].items():
            for chunk in doc.get('chunks', []):
                chunk_text = chunk['text'].lower()
                chunk_terms = set(pattern.findall(chunk_text))
                chunk_terms_list = pattern.findall(chunk_text)
                chunk_len = max(1, len(chunk_terms_list))

                score = 0.0
                matched = []
                for term in set(query_terms):
                    tf = chunk_terms_list.count(term) / chunk_len
                    if tf > 0:
                        score += tf * idf.get(term, 1.0)
                        matched.append(term)

                if matched and score >= min_score:
                    results.append({
                            'file': file_path,
                            'chunk': chunk['text'],
                        'score': round(score, 4),
                        'matched_terms': matched,
                            'metadata': doc.get('metadata', {}),
                        })

        results.sort(key=lambda x: x['score'], reverse=True)
        return results[:top_k]

    def list_documents(self) -> list[dict]:
        """列出所有已索引文档"""
        result = []
        for path, doc in self.index['documents'].items():
            result.append({
                'file': path,
                'chunks': len(doc.get('chunks', [])),
                'indexed_at': doc.get('indexed_at'),
                'metadata': doc.get('metadata', {}),
            })
        return result

    def build_context(self, query: str, top_k: int = 3) -> str:
        """为查询构建增强上下文"""
        results = self.search(query, top_k=top_k)
        if not results:
            return ''
        parts = []
        NL = chr(10)
        for r in results:
            header = '--- 来源: ' + r['file'] + ' (相关度: ' + str(round(r['score'] * 100)) + '%) ---'
            parts.append(header + NL + r['chunk'])
        return (NL * 2).join(parts)


# 全局实例（延迟初始化）
_knowledge_base: Optional[KnowledgeBase] = None


def get_knowledge_base(data_dir: str) -> KnowledgeBase:
    global _knowledge_base
    if _knowledge_base is None:
        _knowledge_base = KnowledgeBase(data_dir)
    return _knowledge_base