import numpy


class SentenceTransformer:
    def __init__(self, name, **_options):
        self.name = name

    def encode(self, texts, **_options):
        return numpy.array([[float(len(text)), float(sum(map(ord, text[:8])))] for text in texts])
