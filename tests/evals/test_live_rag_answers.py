import asyncio
import re
from pathlib import Path

import pytest

from app.agent.approvals import ApprovalStore
from app.agent.nodes import AgentServices, create_nodes
from app.config import load_runtime_files
from app.ingestion.chunker import KnowledgeChunker
from app.ingestion.indexer import KnowledgeIndexer
from app.llm.factory import create_chat_model
from app.retrieval.hybrid_search import HybridSearch
from app.retrieval.keyword_search import KeywordSearch
from app.retrieval.reranker import BGEReranker
from app.retrieval.vector_store import create_vector_store

ROOT = Path(__file__).resolve().parents[2]

CASES = [
    {
        "question": "What cancellation fee applies, and how much is refunded?",
        "source": "Booking cancellation",
        "required": [r"\b10\s*(?:%|percent\b)", r"\b90\s*(?:%|percent\b)"],
    },
    {
        "question": "Do I have to approve before a confirmed booking is cancelled?",
        "source": "Booking cancellation",
        "required": [r"approv|confirm"],
    },
    {
        "question": "How long does a refund take to reach my bank?",
        "source": "Refunds",
        "required": [
            r"not sure|"
            r"not (?:defined|specified|provided)|not able to (?:provide|confirm)|"
            r"cannot (?:confirm|determine)|does not define"
        ],
    },
    {
        "question": "What GST rate is included in the booking price?",
        "source": "GST, taxes, and fees",
        "required": [
            r"not sure|"
            r"not (?:defined|specified|provided)|not able to (?:provide|confirm)|"
            r"cannot (?:confirm|determine)|does not define"
        ],
        "forbidden": [r"\b\d+(?:\.\d+)?\s*%", r"₹\s*\d"],
    },
]


@pytest.mark.eval
def test_live_rag_answers_use_sources_and_stay_within_policy_facts(tmp_path: Path) -> None:
    """Check generated policy answers against expected sources and known facts."""
    files = load_runtime_files(ROOT / "config")
    config = files.config.model_copy(
        update={
            "agent": files.config.agent.model_copy(
                update={"memory_path": tmp_path / "checkpoints.sqlite"}
            ),
            "retrieval": files.config.retrieval.model_copy(
                update={
                    "persist_dir": tmp_path / "chroma",
                    "knowledge_dir": ROOT / "knowledge_base",
                }
            ),
            "observability": files.config.observability.model_copy(
                update={"langfuse_enabled": False}
            ),
        }
    )
    vector_store = create_vector_store(
        config.retrieval.persist_dir,
        config.retrieval.embedding_model,
        collection_name="live_rag_answer_eval",
    )
    keyword_search = KeywordSearch()
    chunker = KnowledgeChunker(
        chunk_size=config.retrieval.chunk_size,
        chunk_overlap=config.retrieval.chunk_overlap,
    )
    indexer = KnowledgeIndexer(
        ROOT / "knowledge_base", vector_store, keyword_search, chunker,
        tmp_path / "index_manifest.json",
    )
    indexer.sync()
    retriever = HybridSearch(
        keyword_search,
        vector_store,
        BGEReranker(config.retrieval.reranker_model),
        candidate_count=config.retrieval.candidate_count,
        result_count=config.retrieval.result_count,
        rrf_k=config.retrieval.rrf_k,
    )
    services = AgentServices(
        llm=create_chat_model(config),
        config=config,
        prompts=files.prompts,
        intents=files.intents,
        tool_settings=files.tool_settings,
        tools_for_customer=lambda _customer_id: {},
        retriever=retriever,
        approval_store=ApprovalStore(
            tmp_path / "approvals.sqlite3",
            ttl_seconds=config.agent.approval_ttl_seconds,
        ),
    )
    answer = create_nodes(services)["answer"]

    async def evaluate_answers() -> list[str]:
        failures: list[str] = []
        for case in CASES:
            result = await answer(
                {"message": case["question"], "steps": 0, "language": "English"}
            )
            reply = str(result.get("reply", ""))
            titles = {source["title"] for source in result.get("sources", [])}
            if case["source"] not in titles:
                failures.append(
                    f"{case['question']!r}: expected source {case['source']!r}, "
                    f"got {sorted(titles)}"
                )
            if case["source"].casefold() not in reply.casefold():
                failures.append(
                    f"{case['question']!r}: answer did not cite {case['source']!r}: {reply!r}"
                )
            for pattern in case["required"]:
                if re.search(pattern, reply, flags=re.IGNORECASE) is None:
                    failures.append(
                        f"{case['question']!r}: missed required fact {pattern!r}: {reply!r}"
                    )
            for pattern in case.get("forbidden", []):
                if re.search(pattern, reply, flags=re.IGNORECASE):
                    failures.append(
                        f"{case['question']!r}: included unsupported detail "
                        f"{pattern!r}: {reply!r}"
                    )
        return failures

    failures = asyncio.run(evaluate_answers())
    assert not failures, "Live RAG answer evaluation failed:\n" + "\n".join(failures)
