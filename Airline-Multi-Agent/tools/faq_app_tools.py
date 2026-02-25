from langchain_chroma import Chroma
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain.chains import RetrievalQA
from langchain_core.tools import tool
from pydantic import BaseModel, Field
import logging
logging.getLogger("chromadb").setLevel(logging.ERROR)      
logging.getLogger("chromadb.telemetry").setLevel(logging.CRITICAL) 

import chromadb

try:
    chromadb.telemetry.capture = lambda *args, **kwargs: None
except Exception:
    pass

try:
    if hasattr(chromadb.telemetry, "Telemetry"):
        chromadb.telemetry.Telemetry.capture = staticmethod(lambda *a, **k: None)
except Exception:
    pass

try:
    from types import SimpleNamespace
    if hasattr(chromadb.telemetry, "posthog"):
        chromadb.telemetry.posthog = SimpleNamespace(
            capture=lambda *a, **k: None,
            identify=lambda *a, **k: None,
        )
except Exception:
    pass

embedding = OpenAIEmbeddings(model="text-embedding-3-small")
vectorstore = Chroma(persist_directory="./chroma_faq_db", embedding_function=embedding)
retriever = vectorstore.as_retriever(search_kwargs={"k": 3})
llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)

qa_chain = RetrievalQA.from_chain_type(
    llm=llm,
    chain_type="stuff",
    retriever=retriever,
    return_source_documents=True
)

class FAQSchema(BaseModel):
    question: str = Field(..., description="客户提出的问题")

@tool(args_schema=FAQSchema)
def faq_lookup(question: str) -> str:
    """调用南航FAQ RAG问答系统。"""
    try:
        result = qa_chain.invoke(question)
        answer = result["result"]
        sources = {doc.metadata.get("source", "未知来源") for doc in result["source_documents"]}
        return f"{answer}\n\n参考来源：{', '.join(sources)}"
    except Exception as e:
        return f"抱歉，查询时发生错误：{str(e)}"