"""Offline retrieval evaluation CLI computing Recall@k, MRR@10, nDCG@10, and latency."""

from __future__ import annotations

import json
import math
import time
from pathlib import Path
from typing import Any

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from documents.models import Document
from qa.retrieval.hybrid import HybridRetriever


def _dcg(relevances: list[int]) -> float:
    return sum(rel / math.log2(idx + 2) for idx, rel in enumerate(relevances))


class Command(BaseCommand):
    """Evaluate HybridRetriever against a golden bilingual query dataset."""

    help = "Evaluate retrieval quality (Recall@5, Recall@10, MRR@10, nDCG@10) and latency."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument(
            "--dataset",
            type=str,
            default="tests/fixtures/golden_queries.json",
            help="Path to golden query JSON dataset.",
        )
        parser.add_argument("--top-k", type=int, default=10, help="Cutoff k for evaluation.")
        parser.add_argument(
            "--fail-under-recall",
            type=float,
            default=0.0,
            help="Exit non-zero if Recall@k falls below this threshold.",
        )
        parser.add_argument(
            "--fail-under-mrr",
            type=float,
            default=0.0,
            help="Exit non-zero if MRR@k falls below this threshold.",
        )
        parser.add_argument(
            "--seed-if-empty",
            action="store_true",
            help="Run seed_sample_data automatically if no ready documents exist.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        dataset_path = Path(options["dataset"])
        if not dataset_path.is_file():
            raise CommandError(f"Golden dataset not found: {dataset_path}")

        if (
            options["seed_if_empty"]
            and not Document.objects.filter(
                ingestion_status=Document.IngestionStatus.READY
            ).exists()
        ):
            call_command("seed_sample_data")

        data = json.loads(dataset_path.read_text(encoding="utf-8"))
        queries = data.get("queries", [])
        if not queries:
            raise CommandError("Golden dataset contains zero queries.")

        top_k = max(1, int(options["top_k"]))
        retriever = HybridRetriever()

        recall_5_hits = 0
        recall_k_hits = 0
        mrr_sum = 0.0
        ndcg_sum = 0.0
        latencies_ms: list[float] = []

        for item in queries:
            q_text = item["query"]
            expected_titles = set(item.get("relevant_document_titles", []))
            lang = item.get("language")
            filters = {"language": lang} if lang in {"fa", "en"} else None

            start_ns = time.perf_counter_ns()
            results = retriever.retrieve(q_text, top_k=top_k, filters=filters)
            latencies_ms.append((time.perf_counter_ns() - start_ns) / 1_000_000)

            relevances = [1 if r.document_title in expected_titles else 0 for r in results]
            if any(relevances[:5]):
                recall_5_hits += 1
            if any(relevances[:top_k]):
                recall_k_hits += 1

            rr = 0.0
            for idx, rel in enumerate(relevances, start=1):
                if rel:
                    rr = 1.0 / idx
                    break
            mrr_sum += rr

            ideal = sorted(relevances, reverse=True)
            idcg = _dcg(ideal)
            ndcg_sum += (_dcg(relevances) / idcg) if idcg > 0 else 0.0

        n = len(queries)
        latencies_ms.sort()
        p50 = latencies_ms[n // 2]
        p95 = latencies_ms[min(n - 1, max(0, math.ceil(0.95 * n) - 1))]

        metrics = {
            "queries": n,
            "recall_at_5": round(recall_5_hits / n, 4),
            f"recall_at_{top_k}": round(recall_k_hits / n, 4),
            f"mrr_at_{top_k}": round(mrr_sum / n, 4),
            f"ndcg_at_{top_k}": round(ndcg_sum / n, 4),
            "p50_ms": round(p50, 2),
            "p95_ms": round(p95, 2),
        }
        self.stdout.write(json.dumps(metrics))

        if metrics[f"recall_at_{top_k}"] < float(options["fail_under_recall"]):
            raise CommandError(
                f"Recall@{top_k} {metrics[f'recall_at_{top_k}']} < {options['fail_under_recall']}"
            )
        if metrics[f"mrr_at_{top_k}"] < float(options["fail_under_mrr"]):
            raise CommandError(
                f"MRR@{top_k} {metrics[f'mrr_at_{top_k}']} < {options['fail_under_mrr']}"
            )
