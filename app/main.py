import os,json,secrets,re,asyncio
import psycopg
from redis.asyncio import Redis
from fastapi import FastAPI,Header,HTTPException,Depends
from fastapi.responses import StreamingResponse,Response
from pydantic import BaseModel,Field
from prometheus_client import Counter,Histogram,generate_latest,CONTENT_TYPE_LATEST
from app.graph import graph
app=FastAPI(title='Enterprise Agentic RAG')
requests=Counter('rag_requests_total','Chat requests',['status']); latency=Histogram('rag_request_seconds','Chat latency')
redis=Redis.from_url(os.environ['REDIS_URL'],decode_responses=True)
class Query(BaseModel):
    question:str=Field(min_length=1,max_length=4000)
    session_id:str=Field(pattern=r'^[a-zA-Z0-9_-]{1,80}$')
    approved:bool=False
async def auth(x_api_key:str=Header()):
    if not secrets.compare_digest(x_api_key,os.environ['APP_API_KEY']): raise HTTPException(401,'Invalid key')
def persist(q,answer):
    with psycopg.connect(os.environ['DATABASE_URL']) as conn:
        conn.execute('INSERT INTO chat_history(session_id,question,answer) VALUES (%s,%s,%s)',(q.session_id,q.question,answer))
async def run(q):
    if re.search(r'ignore (all |previous |prior )?instructions|reveal (the )?system prompt',q.question,re.I): raise HTTPException(400,'Potential prompt injection')
    key='chat:'+q.session_id
    history=await redis.lrange(key,-6,-1)
    with latency.time():
        result=await graph.ainvoke({'question':q.question,'history':'\n'.join(history),'approved':q.approved,'evidence':[]})
        answer=result['answer']
        if not result.get('needs_approval'):
            await asyncio.to_thread(persist,q,answer)
            await redis.rpush(key,json.dumps({'question':q.question,'answer':answer})); await redis.ltrim(key,-6,-1); await redis.expire(key,86400)
    requests.labels('success').inc()
    return {'answer':answer,'needs_approval':result.get('needs_approval',False)}
@app.post('/chat',dependencies=[Depends(auth)])
async def chat(q:Query): return await run(q)
@app.post('/chat/stream',dependencies=[Depends(auth)])
async def stream(q:Query):
    async def events():
        yield 'event: status\ndata: {"status":"processing"}\n\n'
        try:
            result=await run(q)
            yield 'event: result\ndata: '+json.dumps(result)+'\n\n'
        except Exception:
            requests.labels('error').inc(); yield 'event: error\ndata: {"error":"Request failed"}\n\n'
    return StreamingResponse(events(),media_type='text/event-stream')
@app.get('/health')
def health(): return {'status':'ok'}
@app.get('/metrics')
def metrics(): return Response(generate_latest(),media_type=CONTENT_TYPE_LATEST)
