"""In-memory exact cosine search. Never deserialize third-party indexes."""
import faiss
import numpy as np
from .embedding_service import Encoder


class Store:
    def __init__(self, docs, semantic=False):
        self.docs = docs
        texts = [d.metadata["topic"]+" "+d.page_content for d in docs]
        if len(texts)>1500:
            raise ValueError("Too many chunks. Reduce reference folder size.")
        self.encoder = Encoder(texts,semantic)
        vectors = self.unit(texts)
        self.index = faiss.IndexFlatIP(vectors.shape[1])
        self.index.add(vectors)

    def unit(self, values):
        a = np.ascontiguousarray(self.encoder.encode(values),dtype=np.float32)
        faiss.normalize_L2(a)
        return a

    def search(self, question, topics):
        q = question + " " + " ".join(topics)
        scores, ids = self.index.search(self.unit([q]),len(self.docs))
        ranked = [(self.docs[i],float(s)) for i,s in zip(ids[0],scores[0]) if i>=0]
        # Retain a matched structured rule even for short, noisy questions.
        picked = []
        for topic in topics:
            best = next((d for d,s in ranked if d.metadata["topic"]==topic),None)
            if best is not None:
                picked.append(best)
        floor = .32 if self.encoder.model is not None else .09
        refs = [d for d,s in ranked if s>=floor and d.metadata["topic"]=="reference"]
        if self.encoder.model is not None and picked and ranked[0][1] >= .43:
            top = ranked[0][0]
            if top.metadata["cloud"] and top not in picked:
                picked.append(top)
        if not picked and not refs and ranked[0][1]>=floor:
            picked = [ranked[0][0]]
        return picked + refs[:2]
