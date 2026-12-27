"""Run a small RAGAS evaluation after indexing demo documents."""
import asyncio
from ragas import EvaluationDataset,evaluate
from ragas.metrics import Faithfulness,ResponseRelevancy,LLMContextRecall
from app.graph import graph,llm
from langchain_openai import OpenAIEmbeddings
async def main():
    q='How many annual leave days do full-time employees receive?'
    r=await graph.ainvoke({'question':q,'approved':False,'evidence':[]})
    dataset=EvaluationDataset.from_list([{'user_input':q,'response':r['answer'],'retrieved_contexts':[d['text'] for d in r['evidence']],'reference':'Full-time employees receive 20 days of annual leave per calendar year.'}])
    print(evaluate(dataset,metrics=[Faithfulness(),ResponseRelevancy(),LLMContextRecall()],llm=llm(),embeddings=OpenAIEmbeddings(model='text-embedding-3-small')))
if __name__=='__main__': asyncio.run(main())
