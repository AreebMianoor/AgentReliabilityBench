import { registerHooks } from "node:module";
import { appendFileSync } from "node:fs";
let nextId = 0;
globalThis.arb = (event, id) =>
  appendFileSync(
    process.env.ARB_TRACE,
    JSON.stringify({ event, id, ms: Date.now(), pid: process.pid }) + "\n",
  );
globalThis.arbId = () => ++nextId;
registerHooks({
  load(url, context, next) {
    const r = next(url, context);
    if (!url.includes("/openclaw/dist/") || !url.endsWith(".mjs")) return r;
    let s = String(r.source);
    function inject(a, b) {
      if (s.split(a).length !== 2) throw Error("Unexpected bundle " + url);
      s = s.replace(a, () => b);
    }
    if (url.endsWith("/prepared-model-runtime.plugin-lifetime-lUqJ5klq.mjs")) {
      inject(
        "releaseGeneration=()=>releaseRuntimePluginWork(e,o.release)",
        'const arbLease=arbId();arb("lease+",arbLease);releaseGeneration=()=>releaseRuntimePluginWork(e,o.release).then(x=>{arb("lease-",arbLease);return x},err=>{arb("lease-error",arbLease);throw err})',
      );
    }
    if (url.endsWith("/service-DjjCRqLI.mjs")) {
      inject(
        "await e.deps.runIsolatedAgentJob({",
        'await (async()=>{arb("runner+");r?.addEventListener("abort",()=>arb("deadline"),{once:true});try{return await e.deps.runIsolatedAgentJob({',
      );
      inject(
        "executionIdentity:i?.executionIdentity});if(r?.aborted)",
        'executionIdentity:i?.executionIdentity})}finally{arb("runner-")}})();if(r?.aborted)',
      );
    }
    if (url.endsWith("/server-cron-CzPTfGZq.mjs")) {
      inject(
        "if(!o){t.warn({jobId:n.id,sessionId:r.sessionId",
        'arb("drain",o&&[o.aborted,o.drained,o.forceCleared]);if(!o){t.warn({jobId:n.id,sessionId:r.sessionId',
      );
    }
    r.source = s;
    return r;
  },
});
