# Engineering contributions

[Areeb Mianoor](https://github.com/AreebMianoor) · [Research](README.md) · [Live pull requests](https://github.com/pulls?q=is%3Apr+author%3AAreebMianoor+is%3Apublic)

This index separates submitted patches, public reproductions and local verification. Follow the linked threads for review and merge status. Measurements below use synthetic inputs.

## Submitted patches

| Project | What changes | Evidence |
|---|---|---|
| [OpenCode #77066](https://github.com/anomalyco/opencode/pull/77066) | Compaction rebuilds the request and budget for the retry hook's selected model. Explicit pins and a shared retry ceiling survive the switch. | [Reproduction](https://github.com/anomalyco/opencode/issues/68457#issuecomment-8195557297) observed the old model receiving both requests. After integrating upstream default retries, 364 tests passed across three session suites at 1a0dd62. |
| [Pipecat #7754](https://github.com/pipecat-ai/pipecat/pull/7754) | Avoid sending a partial answer to speech synthesis twice after a Responses WebSocket disconnect. | Three simulated turns distinguish a pre-text retry, an interrupted stream and recovery on the next turn. No audio quality claim. |
| [CodeWiki #174](https://github.com/FSoft-AI4Code/CodeWiki/pull/174) | Reuse reverse edges to find callers of untracked edits. | Median report construction fell from 325 ms to 9.7 ms over three runs on a synthetic 10,000-node graph with 300 untracked edits and one interface change. The measurement excludes generation. |
| [LlamaIndex #25241](https://github.com/run-llama/llama_index/pull/25241) | Explain when to rebuild a vector retriever after refreshing documents. | Eight retriever tests passed. The new case checks the replacement revision and an unchanged sibling. |
| [OpenCode #77056](https://github.com/anomalyco/opencode/pull/77056) | Explain when to test the terminal UI with dev:live. | Stubbed CLI checks included a path with spaces. |
| [CodeWiki #173](https://github.com/FSoft-AI4Code/CodeWiki/pull/173) | Document six generation flags, including per-agent limits and tool retries. | Compared the reference with 41 Click declarations. |

## Reproductions and design discussions

- [OpenAI Agents SDK #7096](https://github.com/openai/openai-agents-python/issues/7096#issuecomment-8195550113) · A single tool execution produced replayed model input in 8/8 immediate cancellations. The after-turn and uninterrupted controls produced none.
- [LangGraph #10358](https://github.com/langchain-ai/langgraph/issues/10358#issuecomment-8238764781) · Six parallel-task regression cases isolate the effect and result boundaries. The [test patch](wave2/langgraph.patch) passed alongside the other 331 tests in the async Pregel test file at 6e363ef. The validation issue remains a separate question.
- [OpenClaw #235659](https://github.com/openclaw/openclaw/issues/235659#issuecomment-8238765072) · Instrumented runner return, drain and lease release. The longer synthetic tool finished 17.638 seconds after runner return. The original six-minute delay remains unexplained.
- [LangChain #42603](https://github.com/langchain-ai/langchain/issues/42603#issuecomment-8238769436) · An [attempt budget](wave2/ACCOUNTING.md) separates request admission from logical workflow progress. A process-local concurrency check admitted seven contenders for seven slots.

## Supplemental verification

I compared the [MCP Python SDK reconnect report](https://github.com/modelcontextprotocol/python-sdk/issues/4118) at 528341b with [another contributor's patch](https://github.com/modelcontextprotocol/python-sdk/pull/4119) at bdb274d. A mocked transport emitted progress and then raised a read error. The old cursor repeated progress in 10/10 runs. Resuming from the last event repeated it in 0/10. Clean EOF and uninterrupted controls passed on both revisions. This checks notification replay only. The patch belongs to its author.

These supplemental checks and upstream test runs are outside the 182-record archive. The [study notes](wave2/README.md) also cover Pydantic AI, OpenCode settlement and LlamaIndex freshness. The [original probes](README.md#additional-experiments) include LiteLLM failover and Deep Agents history partitioning.
