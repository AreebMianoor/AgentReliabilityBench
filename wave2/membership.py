"""Check node membership independently of similarity rank and metadata."""

import asyncio
import json

from llama_index.core import Document, StorageContext, VectorStoreIndex
from llama_index.core.embeddings import MockEmbedding
from llama_index.core.indices.vector_store.retrievers import VectorIndexRetriever
from llama_index.core.vector_stores import ExactMatchFilter, MetadataFilters
from llama_index.core.vector_stores.simple import SimpleVectorStore


def doc(key, version=1, text="same", tenant="a"):
    return Document(id_=key, text=text, metadata={"tenant": tenant, "v": version})


def index(docs, store):
    return VectorStoreIndex.from_documents(
        docs,
        storage_context=StorageContext.from_defaults(vector_store=store),
        embed_model=MockEmbedding(embed_dim=8),
    )


async def trial(async_mode):
    store = SimpleVectorStore()
    idx = index([doc("main"), doc("stable")], store)
    other = index([doc("foreign")], store)

    def build():
        return idx.as_retriever(
            similarity_top_k=20,
            filters=MetadataFilters(
                filters=[ExactMatchFilter(key="tenant", value="a")]
            ),
        )

    old = build()
    direct = VectorIndexRetriever(
        index=idx, node_ids=list(old._node_ids), similarity_top_k=20
    )

    async def read(r):
        result = await r.aretrieve("test") if async_mode else r.retrieve("test")
        return sorted([x.node.ref_doc_id, x.node.metadata["v"]] for x in result)

    for stage, docs in [
        ("no_change", [doc("main")]),
        ("metadata", [doc("main", 2)]),
        ("content", [doc("main", 3, "changed")]),
        ("insert", [doc("new")]),
        ("filtered", [doc("hidden", tenant="b")]),
    ]:
        if async_mode:
            await idx.arefresh_ref_docs(docs)
        else:
            idx.refresh_ref_docs(docs)
        new = build()
        existing, rebuilt = await read(old), await read(new)
        assert await read(direct) == existing
        # Isolate the filter variable on a private fixture, never on a shared retriever.
        saved = old._node_ids
        try:
            old._node_ids = new._node_ids
            assert await read(old) == rebuilt
        finally:
            old._node_ids = saved
        assert existing == (
            [["main", 1], ["stable", 1]] if stage == "no_change" else [["stable", 1]]
        )
        expected = [
            ["main", 1 if stage == "no_change" else 2 if stage == "metadata" else 3],
            ["stable", 1],
        ]
        if stage in ("insert", "filtered"):
            expected.insert(1, ["new", 1])
        assert rebuilt == expected
        print(
            json.dumps(
                {
                    "mode": "async" if async_mode else "sync",
                    "stage": stage,
                    "old": existing,
                    "new": rebuilt,
                    "retired": len(set(saved) - set(new._node_ids)),
                    "foreign_in_index": bool(
                        set(other.index_struct.nodes_dict.values()) & set(new._node_ids)
                    ),
                }
            )
        )
    idx.delete_ref_doc("main", delete_from_docstore=True)
    assert await read(build()) == [["new", 1], ["stable", 1]]
    assert not set(other.index_struct.nodes_dict.values()) & set(build()._node_ids)


if __name__ == "__main__":
    for mode in [False, True]:
        asyncio.run(trial(mode))
