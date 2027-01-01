const articles = [...document.querySelectorAll("article")]
const query = document.getElementById("query")
function filter(){
  const words = query.value.trim().toLowerCase().split(/\s+/)
  for(const article of articles){
    article.hidden=!words.every(word=>article.textContent.toLowerCase().includes(word))
  }
  document.getElementById("matches").textContent = articles.filter(x=>!x.hidden).length+" of "+articles.length+" files"
}
query.oninput=filter
filter()
document.getElementById("search").hidden=false
