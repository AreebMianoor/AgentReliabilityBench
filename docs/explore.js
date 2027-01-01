async function loadStudy() {
  const get = id => document.getElementById(id)
  const response = await fetch("bookings.jsonl")
  if (!response.ok) throw Error()
  const rows = (await response.text()).trim().split("\n").map(line=>JSON.parse(line))
  const paths = [...new Set(rows.map(r=>r.path))]
  if (rows.length!==6800 || paths.length!==680) throw Error()
  const select = get("path")
  const examples = {AaBCcb:"Delayed move",ABCbaca:"Late retry",AaBbCc:"In order",ABCabc:"All issued first"}
  for(const path of [...Object.keys(examples),...paths.filter(p=>!examples[p])]){
    select.add(new Option(examples[path] ? examples[path]+" · "+path : path,path))
  }
  function update(){
    const row = rows.find(r=>r.path===select.value && r.policy===get("policy").value && r.ending===get("ending").value)
    const labels = {a:"09:00", b:"11:00", c:row.ending==="cancel"?"cancel":"15:00"}
    const seen = new Set()
    get("steps").replaceChildren(...row.events.map(([token,result,slot,lost])=>{
      const tr = document.createElement("tr")
      const verb = token===token.toUpperCase()?"Request":seen.has(token)?"Retry":"Deliver"
      seen.add(token)
      for(const value of [verb+" "+labels[token.toLowerCase()],result+(lost?" · reply lost":""),slot]){
        tr.insertCell().textContent=value
      }
      return tr
    }))
    get("verdict").textContent=(row.wrong?"Wrong final booking":"Correct final booking")+" · Outdated writes "+row.stale+" · Repeated writes "+row.repeats
  }
  get("explorer").addEventListener("change",update)
  update()
  get("explorer").hidden=false
  get("load").hidden=true
}
loadStudy().catch(()=>{document.getElementById("load").textContent="Could not load the interactive table. Download the histories below."})
