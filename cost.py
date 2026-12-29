import json
from graph import AIMessage,tool,create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware,ModelRetryMiddleware,SummarizationMiddleware
from langchain_core.language_models import BaseChatModel
from langchain_core.outputs import ChatGeneration,ChatResult
@tool
def tick()->str:
    """One harmless step."""
    return 'ok'
class Model(BaseChatModel):
    summary:bool=False
    failures:int=0
    @property
    def _llm_type(self):return 'meter'
    def bind_tools(self,*args,**kwargs):return self
    def _generate(self,messages,**kwargs):
        if self.summary:
            events.append('summary')
            msg=AIMessage(content='previous steps')
        else:
            if len(events)%(self.failures+1)<self.failures:
                events.append('failed')
                raise ConnectionError('fixture')
            events.append('step')
            msg=AIMessage(content='',tool_calls=[dict(name='tick',args={},id=str(len(events)))])
        return ChatResult(generations=[ChatGeneration(message=msg)])
for kind in ('control','retry','summary'):
    for reverse in (False,True):
        events=[]
        limit=4 if kind=='summary' else 2
        chain=[ModelCallLimitMiddleware(run_limit=limit)]
        if kind=='retry':chain.append(ModelRetryMiddleware(max_retries=2,initial_delay=0,jitter=False))
        if kind=='summary':chain.append(SummarizationMiddleware(model=Model(summary=True),trigger=('messages',3),keep=('messages',2)))
        if reverse:chain.reverse()
        g=create_agent(Model(failures=2 if kind=='retry' else 0),tools=[tick],middleware=chain)
        result=g.invoke({'messages':[('user','begin')]})
        print(json.dumps(dict(kind=kind,reverse=reverse,limit=limit,events=events,last=result['messages'][-1].content)))
        assert events.count('step')==limit
