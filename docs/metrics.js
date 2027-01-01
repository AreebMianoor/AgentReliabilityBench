async function refreshCounts(){
  try {
    const response=await fetch("https://api.github.com/repos/AreebMianoor/AgentReliabilityBench",{credentials:"omit",referrerPolicy:"no-referrer"})
    if(!response.ok)return
    const repo=await response.json()
    const fields=["stargazers_count","forks_count","subscribers_count"]
    if(repo.full_name!=="AreebMianoor/AgentReliabilityBench" || !fields.every(k=>Number.isSafeInteger(repo[k])&&repo[k]>=0))return
    for(const k of fields)document.getElementById(k).textContent=repo[k]
    document.getElementById("observed").textContent="GitHub counts retrieved "+new Date().toISOString().slice(0,10)
  }catch{}
}
refreshCounts()
