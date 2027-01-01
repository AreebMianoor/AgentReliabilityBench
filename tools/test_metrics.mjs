import {readFileSync} from "node:fs"
import {runInNewContext} from "node:vm"
import assert from "node:assert/strict"

const script = readFileSync("docs/metrics.js", "utf8")
for (const mode of ["offline", "invalid", "wrong repo", "limited", "ok"]) {
  const cells = {}
  const document = {getElementById(k){return cells[k] ??= {textContent:"saved"}}}
  async function fetch(){
    if (mode === "offline") throw Error()
    return {ok:mode !== "limited", json:async()=>({
      full_name:mode === "wrong repo" ? "other/project" : "AreebMianoor/AgentReliabilityBench",
      stargazers_count:mode === "invalid" ? -1 : 4, forks_count:2, subscribers_count:3
    })}
  }
  await runInNewContext(script, {document,fetch})
  const values = ["stargazers_count","forks_count","subscribers_count","observed"].map(k=>document.getElementById(k).textContent)
  if (mode === "ok") {
    assert.deepEqual(values.slice(0,3),[4,2,3])
    assert.match(values[3],/^GitHub counts retrieved /)
  } else assert.deepEqual(values,Array(4).fill("saved"))
}
