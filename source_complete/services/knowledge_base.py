"""
Agent X - Knowledge Base (BM25 + Jieba Chinese Segmentation + Semantic Relevance).

Upgrade from pure TF-IDF:
- Jieba segmentation for accurate Chinese tokenization
- BM25 scoring (k1=1.5, b=0.75) with configurable parameters
- Semantic relevance boost via bigram overlap
- Conjunction boosting for multi-term queries
- Document freshness decay
- TC-014 Fix: stopword filtering + exact substring match boost
"""
import hashlib
import json
import math
import os
import re
from collections import Counter
from datetime import datetime
from typing import Optional

# BM25 parameters
_K1 = 1.5   # Term frequency saturation
_B = 0.75   # Document length normalization
_AVG_CHUNK_LEN = 250  # Default average chunk length

# Chinese stopwords for query filtering (TC-014 fix)
_STOPWORDS = frozenset([
    "我", "你", "他", "她", "它", "我们", "你们", "他们", "的", "了", "在", "是",
    "有", "和", "就", "不", "人", "都", "一", "一个", "上", "也", "很", "到", "说",
    "要", "去", "会", "着", "没有", "看", "好", "自己", "这", "那",
    "么", "吗", "吧", "呢", "啊", "哦", "嗯", "呀", "什么", "怎么", "如何",
    "哪", "哪里", "哪个", "为什么", "多少", "几", "这个", "那个", "这些", "那些",
    "最", "比较", "更", "还", "又", "再", "把", "被", "让", "给", "从", "向",
    "对", "与", "及", "等", "能", "可以", "可", "想", "知道", "请", "帮", "用",
    "来", "过", "做", "为", "之", "其", "以", "于", "但", "而", "或", "如",
    "不是", "没", "别", "只", "才", "已", "已经", "时候", "现在",
    "应该", "需要", "所以", "因为", "如果", "虽然", "但是", "就是",
    "觉得", "认为", "希望", "想要",
    "些", "种", "个", "位", "次", "件", "条", "项", "本", "篇",
    "非常", "特别", "真", "太", "挺", "较", "十分",
])

# Tokenizers
_TOKEN_RE = re.compile(r'[a-zA-Z0-9]+|[一-鿿]')

def _tokenize_jieba(text: str) -> list[str]:
    """Tokenize using jieba (Chinese-aware segmentation)."""
    import jieba
    tokens = []
    for word in jieba.cut(text):
        word = word.strip()
        if len(word) >= 2:
            tokens.append(word.lower())
    return tokens

def _tokenize_jieba_filtered(text: str) -> list[str]:
    """Tokenize and filter stopwords for queries (TC-014 fix)."""
    import jieba
    tokens = []
    for word in jieba.cut(text):
        word = word.strip()
        if len(word) >= 2 and word not in _STOPWORDS:
            tokens.append(word.lower())
    return tokens

def _extract_key_phrases(text: str) -> list[str]:
    """Extract key phrases from query: remove stopwords, keep meaningful terms."""
    import jieba
    filtered = _tokenize_jieba_filtered(text)
    if filtered:
        return filtered
    segments = re.split(r'[\s,，。？！？!；;、]+', text)
    result = []
    for seg in segments:
        seg = seg.strip()
        if len(seg) >= 2 and seg not in _STOPWORDS:
            result.append(seg.lower())
    return result

def _tokenize_regex(text: str) -> list[str]:
    """Fallback regex tokenizer (no jieba dependency)."""
    return _TOKEN_RE.findall(text.lower())

def _bigrams(tokens: list[str]) -> set[str]:
    """Extract bigram pairs for semantic matching."""
    return {tokens[i] + tokens[i+1] for i in range(len(tokens) - 1)}

class KnowledgeBase:
    def __init__(self, data_dir: str, use_jieba: bool = True):
        self.data_dir = data_dir
        self.index_file = os.path.join(data_dir, 'knowledge_index.json')
        self.index = self._load_index()
        self._term_doc_freq: dict[str, int] = {}
        self._use_jieba = use_jieba
        self._tokenize = _tokenize_jieba if use_jieba else _tokenize_regex
        self._rebuild_term_index()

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
        chunks = []
        NL = chr(10)
        lines = text.split(NL)
        current = []
        current_len = 0
        for line in lines:
            current.append(line)
            current_len += len(line) + 1
            if current_len >= chunk_size:
                chunk_text = NL.join(current).strip()
                if chunk_text:
                    chunks.append({'text': chunk_text, 'start': len(chunks)})
                current = current[-overlap:] if overlap else []
                current_len = sum(len(l) + 1 for l in current)
        if current:
            chunk_text = NL.join(current).strip()
            if chunk_text:
                chunks.append({'text': chunk_text, 'start': len(chunks)})
        return chunks

    def add_document(self, file_path: str, content: str, metadata: dict | None = None) -> int:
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
        self._rebuild_term_index()
        return len(chunks)

    def _rebuild_term_index(self):
        self._term_doc_freq.clear()
        self._avg_chunk_len = _AVG_CHUNK_LEN
        total_chunks = 0
        for doc in self.index.get('documents', {}).values():
            seen_terms = set()
            for chunk in doc.get('chunks', []):
                total_chunks += 1
                for term in self._tokenize(chunk.get('text', '')):
                    seen_terms.add(term)
            for term in seen_terms:
                self._term_doc_freq[term] = self._term_doc_freq.get(term, 0) + 1
        if total_chunks > 0:
            total_len = sum(
                len(self._tokenize(c.get('text', '')))
                for doc in self.index.get('documents', {}).values()
                for c in doc.get('chunks', [])
            )
            self._avg_chunk_len = max(1, total_len / total_chunks)

    def remove_document(self, file_path: str):
        self.index['documents'].pop(file_path, None)
        self.index['last_updated'] = datetime.now().isoformat()
        self._save_index()
        self._rebuild_term_index()

    def remove_by_conversation(self, conv_id: str) -> int:
        removed = 0
        prefix = f"memory/conversations/{conv_id}/"
        to_remove = [p for p in self.index['documents'] if p.startswith(prefix)]
        for p in to_remove:
            self.index['documents'].pop(p, None)
            removed += 1
        if removed:
            self.index['last_updated'] = datetime.now().isoformat()
            self._save_index()
        return removed

    def search(self, query: str, top_k: int = 5, min_score: float = 0.01) -> list[dict]:
        """BM25 + bigram semantic boost + exact substring match (TC-014 fix)."""
        # Use stopword-filtered tokens for query
        query_terms = _tokenize_jieba_filtered(query)
        if not query_terms:
            query_terms = self._tokenize(query)
        if not query_terms:
            return []

        # Extract key phrases for exact substring matching
        key_phrases = _extract_key_phrases(query)

        query_bigrams = _bigrams(query_terms)
        N = max(1, len(self.index.get('documents', {})))
        idf = {}
        for term in set(query_terms):
            df = self._term_doc_freq.get(term, 0)
            idf[term] = math.log(1 + (N - df + 0.5) / (df + 0.5))

        results = []
        for file_path, doc in self.index.get('documents', {}).items():
            indexed_at = doc.get('indexed_at', '')
            for chunk in doc.get('chunks', []):
                chunk_text = chunk['text']
                chunk_terms = self._tokenize(chunk_text)
                chunk_len = max(1, len(chunk_terms))
                chunk_bigrams = _bigrams(chunk_terms)

                # BM25 scoring
                bm25_score = 0.0
                matched = []
                term_freqs = Counter(chunk_terms)
                for term in set(query_terms):
                    tf = term_freqs.get(term, 0)
                    if tf > 0:
                        tf_norm = (tf * (_K1 + 1)) / (tf + _K1 * (1 - _B + _B * chunk_len / self._avg_chunk_len))
                        bm25_score += tf_norm * idf.get(term, 1.0)
                        matched.append(term)

                # Semantic bigram boost (up to 30% of BM25 score)
                bigram_overlap = len(query_bigrams & chunk_bigrams)
                if query_bigrams and bigram_overlap > 0:
                    boost = 0.3 * (bigram_overlap / len(query_bigrams))
                    bm25_score *= (1 + boost)

                # Conjunction boost: more matched terms = higher score
                if len(query_terms) > 1 and matched:
                    coverage = len(matched) / len(set(query_terms))
                    if coverage >= 0.8:
                        bm25_score *= 1.15

                # Freshness decay: newer docs get slight boost
                if indexed_at:
                    try:
                        age_days = (datetime.now() - datetime.fromisoformat(indexed_at)).days
                        freshness = max(0.9, 1.0 - age_days * 0.001)
                        bm25_score *= freshness
                    except (ValueError, TypeError):
                        pass

                # TC-014 Fix: Exact substring match boost
                # If a key phrase from the query appears verbatim in chunk text, big score boost
                exact_boost = 0.0
                for phrase in key_phrases:
                    if phrase in chunk_text:
                        exact_boost += 0.8
                if exact_boost > 0:
                    bm25_score += exact_boost

                # Also try unfiltered tokenization if no matches yet
                if not matched:
                    unfiltered_terms = self._tokenize(query)
                    for term in set(unfiltered_terms):
                        if term in chunk_terms and term not in matched:
                            matched.append(term)
                            # Small partial score for unfiltered matches
                            tf = chunk_terms.count(term)
                            tf_norm = (tf * (_K1 + 1)) / (tf + _K1 * (1 - _B + _B * chunk_len / self._avg_chunk_len))
                            bm25_score += tf_norm * idf.get(term, 0.5) * 0.3

                if bm25_score >= min_score:
                    results.append({
                        'file': file_path,
                        'chunk': chunk_text,
                        'score': round(bm25_score, 4),
                        'matched_terms': matched,
                        'metadata': doc.get('metadata', {}),
                    })

        results.sort(key=lambda x: x['score'], reverse=True)
        return results[:top_k]

    def list_documents(self) -> list[dict]:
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
        results = self.search(query, top_k=top_k)
        if not results:
            return ''
        parts = []
        NL = chr(10)
        for r in results:
            header = '--- 来源: ' + r['file'] + ' (相关度: ' + str(round(r['score'] * 100)) + '%) ---'
            parts.append(header + NL + r['chunk'])
        return (NL * 2).join(parts)

_knowledge_base: Optional[KnowledgeBase] = None

def get_knowledge_base(data_dir: str = "", use_jieba: bool = True) -> KnowledgeBase:
    global _knowledge_base
    if _knowledge_base is None:
        from config import AGENT_DIR
        kb_dir = data_dir or str(AGENT_DIR)
        _knowledge_base = KnowledgeBase(kb_dir, use_jieba=use_jieba)
    return _knowledge_base
