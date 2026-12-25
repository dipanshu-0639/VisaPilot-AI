"""Both encoders run on CPU. Only MiniLM setup requires downloading weights."""
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

MODEL = "sentence-transformers/all-MiniLM-L6-v2"


class Encoder:
    def __init__(self, texts, semantic=False):
        self.mode = "TF-IDF"
        self.model = None
        self.lexical = TfidfVectorizer(ngram_range=(1,2), stop_words="english",
                                       max_features=8192, dtype=np.float32)
        self.lexical.fit(texts)
        if semantic:
            try:
                from fastembed import TextEmbedding
                self.model = TextEmbedding(model_name=MODEL, threads=2)
                self.mode = "MiniLM + TF-IDF"
            except Exception:
                print("MiniLM unavailable. Using local TF-IDF.")

    def encode(self, texts):
        tokens = self.lexical.transform(texts).toarray()
        if self.model is None:
            return tokens
        dense = np.asarray(list(self.model.embed(texts)),dtype=np.float32)
        return np.hstack((dense, .6*tokens))
