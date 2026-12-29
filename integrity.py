import json
from graph import Validator,AIMessage,ToolMessage,missing
from langchain_core.messages import HumanMessage
from deepagents.middleware.summarization import _DeepAgentsSummarizationMiddleware as Summary
from deepagents.backends import StateBackend
from llama_index.core import VectorStoreIndex,Document
from llama_index.core.embeddings import MockEmbedding
def deep():
    for completed in [0,1,2]:
        messages=[HumanMessage(content='old'),AIMessage(content='old'),HumanMessage(content='start'),AIMessage(content='',tool_calls=[dict(name='tool',id=str(i),args={}) for i in range(2)])]
        messages.extend(ToolMessage(content='ok',tool_call_id=str(i)) for i in range(completed))
        for keep in [1,2,3]:
            s=Summary(Validator(messages=iter([])),backend=StateBackend(),trigger=('messages',3),keep=('messages',keep))
            cut=s._determine_cutoff_index(messages)
            old,new=s._partition_messages(messages,cut)
            print(json.dumps(dict(completed=completed,keep=keep,cut=cut,missing_before=missing(messages),missing_after=missing(new),orphan_replies=[m.tool_call_id for m in new if isinstance(m,ToolMessage) and not any(c['id']==m.tool_call_id for a in new if isinstance(a,AIMessage) for c in a.tool_calls)])))
def ingestion():
    def doc(text,version):return Document(id_='source',text=text,metadata={'revision':version})
    index=VectorStoreIndex.from_documents([doc('original',1)],embed_model=MockEmbedding(embed_dim=8))
    retriever=index.as_retriever(similarity_top_k=10)
    def read(r):return [[n.node.ref_doc_id,n.node.text,n.node.metadata['revision']] for n in r.retrieve('query')]
    print(json.dumps(dict(initial=read(retriever))))
    for text,v in [('original',2),('revised',3),('revised',3)]:
        changes=index.refresh_ref_docs([doc(text,v)])
        print(json.dumps(dict(changed=changes,existing=read(retriever),rebuilt=read(index.as_retriever()))))
        assert read(index.as_retriever())==[['source',text,v]]
if __name__=='__main__':
    ingestion()
    deep()
