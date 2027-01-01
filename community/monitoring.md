# Evidence maintenance

Run `python community/refresh.py` for public GitHub counts. No credentials are used. The dashboard also requests public counts at page load, keeping the dated snapshot if the request fails. Stars, forks and watchers measure interest. No install or usage estimate is derived from them.

Review [public GitHub mentions](https://github.com/search?q=%22AgentReliabilityBench%22+-user%3AAreebMianoor&type=issues) and publications reported by contributors. Require a public document that explicitly references this project by repository URL or unmistakable study details. Exclude self-citations, unrelated projects with similar names, copied mirrors and multiple versions of one work. Add one record per work to citations.json with title, public HTTPS url and date (YYYY-MM-DD) of verification. These are manually checked references, not a global citation index. Do not list personal contact details.

Update ledger.json following the [credit policy](README.md). Rebuild from the repository root with Python 3.12 and Markdown 3.8.2 installed.

```sh
python community/build.py
python tools/pages.py
python -m unittest discover -s community
git diff --check
```

Review the generated diff before publication. No automatic posting or external messages are involved.
