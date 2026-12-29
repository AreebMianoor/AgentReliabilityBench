import asyncio,json
from langchain.agents import create_agent
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage,ToolMessage
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver

def missing(messages):
    return sorted({c['id'] for m in messages if isinstance(m,AIMessage) for c in m.tool_calls}
                  -{m.tool_call_id for m in messages if isinstance(m,ToolMessage)})

class Validator(GenericFakeChatModel):
    def bind_tools(self,*a,**kw):return self
    def _generate(self,messages,*a,**kw):
        pending=[]
        for m in messages:
            if isinstance(m,ToolMessage): pending.remove(m.tool_call_id)
            elif pending: raise ValueError("unanswered calls")
            if isinstance(m,AIMessage):pending.extend(c['id'] for c in m.tool_calls)
        if pending:raise ValueError("unanswered calls")
        return super()._generate(messages,*a,**kw)

async def test(mode,path):
    log=[]
    entered,release,done=[asyncio.Event() for _ in range(3)]
    @tool
    async def fast()->str:
        """Record one completed action."""
        log.append('fast')
        done.set()
        return 'ok'
    @tool
    async def slow()->str:
        """Wait at a deterministic barrier."""
        log.append('slow')
        entered.set()
        try:await release.wait()
        except asyncio.CancelledError:
            log.append('cancel')
            raise
        log.append('commit')
        return 'ok'
    model=Validator(messages=iter([AIMessage(content='',tool_calls=[dict(name=n,id=n,args={}) for n in ('fast','slow')]),AIMessage(content='ok'),AIMessage(content='next')]))
    g=create_agent(model,tools=[fast,slow],checkpointer=InMemorySaver())
    cfg={'configurable':{'thread_id':'one'}}
    def run(x):return g.ainvoke(x,cfg,durability=mode)
    task=asyncio.create_task(run({'messages':[('user','start')]}))
    await asyncio.gather(entered.wait(),done.wait())
    if path!='control':
        task.cancel()
        try:await task
        except asyncio.CancelledError:pass
        else:raise AssertionError('missing cancellation')
    release.set()
    if path=='control':await task
    state=await g.aget_state(cfg)
    before=missing(state.values.get('messages',[]))
    status='ok'
    try:
        if path=='resume':await run(None)
        result=await run({'messages':[('user','continue')]})
        assert not missing(result['messages'])
    except ValueError as e:
        if 'unanswered calls' not in str(e) and 'tool_calls' not in str(e):raise
        status='invalid_history'
    print(json.dumps(dict(mode=mode,path=path,missing=before,next=state.next,status=status,log=log)))
    if path=='control':assert status=='ok' and log.count('commit')==1
async def main():
    for mode in ['sync','async','exit']:
        for path in ['control','fresh','resume']:
            await asyncio.wait_for(test(mode,path),10)
if __name__=='__main__':asyncio.run(main())
