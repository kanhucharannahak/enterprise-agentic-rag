import os, re, uuid
from pathlib import Path
from functools import lru_cache
from qdrant_client import QdrantClient, models
from sentence_transformers import SentenceTransformer, CrossEncoder
from rank_bm25 import BM25Okapi
from pypdf import PdfReader

COLLECTION = 'enterprise_docs'
def tokens(s): return re.findall(r'\w+', s.lower())
@lru_cache
def encoder(): return SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')
@lru_cache
def reranker(): return CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2')
def client(): return QdrantClient(url=os.getenv('QDRANT_URL','http://localhost:6333'))
def ingest(folder='data'):
    q = client()
    if not q.collection_exists(COLLECTION):
        q.create_collection(COLLECTION, vectors_config=models.VectorParams(size=384,distance=models.Distance.COSINE))
    points=[]
    for p in sorted(Path(folder).glob('*')):
        if p.suffix.lower() not in ('.txt','.md','.pdf'): continue
        pages = [x.extract_text() or '' for x in PdfReader(p).pages] if p.suffix.lower()=='.pdf' else [p.read_text(encoding='utf8')]
        for page,text in enumerate(pages,1):
            words=text.split()
            for i in range(0,len(words),180):
                chunk=' '.join(words[i:i+220]); source=f'{p.name}:page {page}:chunk {i//180+1}'
                points.append(models.PointStruct(id=str(uuid.uuid5(uuid.NAMESPACE_URL,source)),vector=encoder().encode(chunk,normalize_embeddings=True).tolist(),payload={'text':chunk,'source':source}))
    if points: q.upsert(COLLECTION,points=points,wait=True)
    return len(points)
def retrieve(query,k=4):
    q=client()
    if not q.collection_exists(COLLECTION): return []
    dense=q.query_points(COLLECTION,query=encoder().encode(query,normalize_embeddings=True).tolist(),limit=12).points
    docs=[]; offset=None
    while True:
        batch,offset=q.scroll(COLLECTION,limit=256,offset=offset,with_payload=True)
        docs.extend(batch)
        if offset is None: break
    if not docs: return []
    bm=BM25Okapi([tokens(d.payload['text']) for d in docs]); scores=bm.get_scores(tokens(query))
    sparse=[docs[i] for i in sorted(range(len(docs)),key=lambda i:scores[i],reverse=True)[:12]]
    fused={}; payload={}
    for ranking in (dense,sparse):
        for rank,d in enumerate(ranking,1):
            fused[d.id]=fused.get(d.id,0)+1/(60+rank); payload[d.id]=d.payload
    candidates=[payload[i] for i in sorted(fused,key=fused.get,reverse=True)[:16]]
    scores=reranker().predict([(query,d['text']) for d in candidates])
    return [d for _,d in sorted(zip(scores,candidates),key=lambda x:float(x[0]),reverse=True)[:k]]
if __name__=='__main__': print('Indexed',ingest(),'chunks')
