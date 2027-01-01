import assert from "node:assert/strict"
import {readFileSync} from "node:fs"
import {runInNewContext} from "node:vm"

const read = f=>readFileSync("docs/"+f,"utf8")
const cells = {path:{add(o){this.value??=o.value}},ending:{value:"cancel"},policy:{value:"delete"},
  explorer:{addEventListener(_,fn){this.update=fn}},steps:{replaceChildren(...rows){this.rows=rows}}}
const document = {getElementById(id){return cells[id]??={}},
 createElement(){return {insertCell(){return {}}}}}
const fetch = async f=>({ok:true,text:async()=>read(f)})
class Option {constructor(_,value){this.value=value}}
await runInNewContext(read("explore.js"),{document,fetch,Option})
assert.equal(cells.path.value,"AaBCcb")
assert.match(cells.verdict.textContent,/Wrong/)
assert.equal(cells.steps.rows.length,6)
cells.policy.value="watermark"
cells.explorer.update()
assert.match(cells.verdict.textContent,/Correct/)
cells.ending.value="move"
cells.path.value="ABCbaca"
cells.explorer.update()
assert.match(cells.verdict.textContent,/Correct/)
cells.estimate={checkValidity:()=>true,querySelectorAll:()=>[30,12,50].map(valueAsNumber=>({valueAsNumber}))}
runInNewContext(read("estimate.js"),{document})
assert.match(cells.hours.textContent,/6.00.*3.00/)
cells.estimate.checkValidity=()=>false
cells.estimate.oninput()
assert.match(cells.hours.textContent,/Enter valid/)
document.querySelectorAll=()=>JSON.parse(read("catalog.json")).map(r=>({textContent:r.name}))
cells.query={value:"pipecat"}
runInNewContext(read("filter.js"),{document})
assert.equal(cells.matches.textContent,"2 of 19 files")
