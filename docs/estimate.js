const form = document.getElementById("estimate")
function estimate(){
  const [incidents,minutes,reduction] = [...form.querySelectorAll("input")].map(x=>x.valueAsNumber)
  const hours = incidents*minutes/60
  document.getElementById("hours").textContent = form.checkValidity()
    ? hours.toFixed(2)+" hours of rework per month. Estimated time saved "+(hours*reduction/100).toFixed(2)+" hours."
    : "Enter valid nonnegative figures and a percentage up to 100."
}
form.onsubmit = event=>event.preventDefault()
form.oninput=estimate
estimate()
form.hidden=false
