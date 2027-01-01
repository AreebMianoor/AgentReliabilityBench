"""Read public GitHub metrics. Never modify GitHub or classify search hits as citations."""
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import urlopen
import json

with urlopen("https://api.github.com/repos/AreebMianoor/AgentReliabilityBench", timeout=15) as response:
    data = json.load(response)
if data["private"] or data["full_name"] != "AreebMianoor/AgentReliabilityBench":
    raise ValueError("Unexpected source")
stats = {k: data[k] for k in ("stargazers_count", "forks_count", "subscribers_count")}
if any(type(v) is not int or v < 0 for v in stats.values()):
    raise ValueError("Invalid data")
stats["date"] = datetime.now(timezone.utc).date().isoformat()
Path(__file__).with_name("metrics.json").write_text(json.dumps(stats, indent=2)+"\n")
