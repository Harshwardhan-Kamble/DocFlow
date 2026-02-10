from qdrant_client import QdrantClient
from qdrant_client.models import VectorParams, Distance, PointStruct, SearchRequest


class QdrantStorage:
    def __init__(self, url="http://127.0.0.1:6333", collection="docs", dim=384):
        try:
            # Try to connect to a running Qdrant instance
            self.client = QdrantClient(url=url, timeout=5)
            # Just a simple call to see if it's alive
            self.client.get_collections()
        except Exception:
            # Fallback to in-memory storage for session-only context
            print("Qdrant connection failed, falling back to ephemeral in-memory storage (path=':memory:')")
            self.client = QdrantClient(":memory:")
        
        self.collection = collection
        self.dim = dim
        
        if not self.client.collection_exists(self.collection):
            self.client.create_collection(
                collection_name=self.collection,
                vectors_config=VectorParams(size=self.dim, distance=Distance.COSINE),
            )

    def upsert(self, ids, vectors, payloads):
        points = [
            PointStruct(id=ids[i], vector=vectors[i], payload=payloads[i])
            for i in range(len(ids))
        ]
        self.client.upsert(collection_name=self.collection, points=points)

    def search(self, query_vector, top_k: int = 5):
        response = self.client.query_points(
            collection_name=self.collection,
            query=query_vector,
            limit=top_k,
            with_payload=True
        )

        contexts = []
        sources = set()

        # response.points contains the actual results
        for point in response.points:
            payload = point.payload or {}
            text = payload.get("text", "")
            source = payload.get("source", "")
            if text:
                contexts.append(text)
                if source:
                    sources.add(source)

        return {
            "contexts": contexts,
            "sources": list(sources)
        }

    def clear_all(self):
        """Drops and recreates the collection to clear all data."""
        if self.client.collection_exists(self.collection):
            self.client.delete_collection(self.collection)
        
        self.client.create_collection(
            collection_name=self.collection,
            vectors_config=VectorParams(size=self.dim, distance=Distance.COSINE),
        )
        print(f"Collection '{self.collection}' has been reset.")