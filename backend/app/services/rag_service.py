import math
import re
from collections import Counter
from typing import Iterable, List
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter


class RAGService:
    """Lightweight chunking and TF-IDF similarity search over knowledge base documents."""

    def __init__(self):
        self.chunks: List[Document] = []
        self._chunk_tfs: List[Counter] = []
        self._idf: dict[str, float] = {}

    @staticmethod
    def _tokenize(text: str) -> List[str]:
        return re.findall(r"[a-z0-9]+", (text or "").lower())

    def load_knowledge_base(self, documents: Iterable[Document | str]) -> int:
        normalized_docs: List[Document] = []
        for item in documents:
            if isinstance(item, Document):
                normalized_docs.append(item)
            elif isinstance(item, str) and item.strip():
                normalized_docs.append(Document(page_content=item))

        text_splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50)
        self.chunks = text_splitter.split_documents(normalized_docs)
        self._chunk_tfs = [Counter(self._tokenize(doc.page_content)) for doc in self.chunks]

        doc_freq: Counter = Counter()
        for tf in self._chunk_tfs:
            for term in tf.keys():
                doc_freq[term] += 1

        n_docs = len(self.chunks)
        self._idf = {
            term: math.log((n_docs + 1) / (freq + 1)) + 1.0
            for term, freq in doc_freq.items()
        }
        return len(self.chunks)

    def search(self, query: str, k: int = 3) -> List[str]:
        if not self.chunks or not query or not query.strip():
            return []

        q_tf = Counter(self._tokenize(query))
        if not q_tf:
            return []

        scored = []
        for idx, doc_tf in enumerate(self._chunk_tfs):
            dot = sum(
                q_tf[term] * doc_tf[term] * (self._idf.get(term, 1.0) ** 2)
                for term in q_tf
                if term in doc_tf
            )
            if dot <= 0:
                continue
            q_norm = math.sqrt(sum((cnt * self._idf.get(t, 1.0)) ** 2 for t, cnt in q_tf.items()))
            d_norm = math.sqrt(sum((cnt * self._idf.get(t, 1.0)) ** 2 for t, cnt in doc_tf.items()))
            score = dot / (q_norm * d_norm) if q_norm and d_norm else 0.0
            scored.append((score, idx))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [self.chunks[idx].page_content for _, idx in scored[:k]]