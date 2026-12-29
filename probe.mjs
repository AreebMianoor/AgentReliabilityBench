import {registerHooks} from 'node:module'
import {performance} from 'node:perf_hooks'
import assert from 'node:assert/strict'
registerHooks({load(url,ctx,next){
 const result=next(url,ctx)
 if(url.endsWith('/service-DjjCRqLI.mjs'))result.source+='\nexport {executeJobCoreWithTimeoutUnfinalized as runProbe};'
 return result
}})
const root='./node_modules/openclaw/dist/'
const {runProbe}=await import(root+'service-DjjCRqLI.mjs')
const {a:wrap}=await import(root+'agent-tools.abort-BGtGcxhe.mjs')
const {s:retain,r:own}=await import(root+'prepared-model-runtime.plugin-lifetime-lUqJ5klq.mjs')
async function trial(mode){
 const events=[],start=performance.now(),mark=(name,data)=>events.push([name,Math.round(performance.now()-start),data])
 const gen={},life=own(gen),release=retain(gen)
 const gate=Promise.withResolvers(),finished=Promise.withResolvers()
 const log={info(){},debug(){},warn(o,m){mark(m)},error(o,m){mark(m)}}
 const deps={nowMs:Date.now,log,cleanupTimedOutAgentRun:async()=>mark('cleanup',life.referenced),
 async runIsolatedAgentJob({abortSignal:s,onExecutionStarted}){
 mark('entered');onExecutionStarted?.({sessionId:'test',sessionKey:'agent:x:cron:test:run:1'})
 s.addEventListener('abort',()=>{mark('abort',life.referenced);setTimeout(gate.resolve,40)})
 if(mode==='control')gate.resolve()
 const tool=(name,execute)=>wrap({name,execute},mode==='disconnected'?undefined:s)
 const first=tool('first',async()=>{mark('A');await gate.promise;mark('A finished')})
 const second=tool('second',async()=>mark('B'))
 try{
 await first.execute('a',{}).catch(()=>mark('A rejected'))
 await gate.promise
 mark('attempt B',s.aborted)
 await second.execute('b',{}).catch(e=>mark('B rejected',e.name))
 return {status:'ok'}
 }finally{mark('before release',life.referenced);await release();mark('released',life.referenced);finished.resolve()}
 }}
 const job={id:'test',name:'test',enabled:true,state:{},schedule:{kind:'every',everyMs:100000},sessionTarget:'isolated',delivery:{mode:'none'},payload:{kind:'agentTurn',message:'probe',timeoutSeconds:1}}
 const result=await runProbe({deps,lifecycleGeneration:1},job)
 mark('result',result.status??result.error??Object.keys(result))

 assert(events.some(([x])=>x==='entered'))
 await finished.promise
 console.log(JSON.stringify({mode,events}))
 assert(events.some(([x])=>x==="A finished"))
 if(mode!=="control")assert(events.some(([x])=>x==="abort"))
 assert.equal(events.some(([x])=>x==='B'),mode!=='wired')
 assert.equal(life.referenced,false)
}
const timer=setTimeout(()=>process.exit(2),20000)
try{for(const mode of ['control','wired','disconnected'])await trial(mode)}finally{clearTimeout(timer)}
