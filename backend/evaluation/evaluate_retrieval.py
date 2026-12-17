"""Evaluate LlamaIndex hybrid retrieval using Claude-judged precision and recall."""

import argparse
import csv
import json
from pathlib import Path

from dotenv import load_dotenv

from rag.retriever import retrieve_hybrid
from services.claude_service import evaluate_retrieval_contexts

BACKEND_DIR = Path(__file__).resolve().parents[1]
DEFAULT_DATASET = BACKEND_DIR / "evaluation" / "retrieval_eval_template.csv"
DEFAULT_REPORT = (
    BACKEND_DIR / "storage" / "reports" / "hybrid_retrieval_latest.json"
)

load_dotenv(BACKEND_DIR / ".env")


def _load_samples(dataset_path: Path, top_k: int) -> list[dict[str, object]]:
    with dataset_path.open(encoding="utf-8-sig", newline="") as dataset_file:
        reader = csv.DictReader(dataset_file)
        required_columns = {"question", "ground_truth", "artifact_name"}
        missing_columns = required_columns.difference(reader.fieldnames or ())
        if missing_columns:
            missing = ", ".join(sorted(missing_columns))
            raise ValueError(f"Dataset is missing required columns: {missing}")

        samples = []
        for line_number, row in enumerate(reader, start=2):
            question = (row.get("question") or "").strip()
            ground_truth = (row.get("ground_truth") or "").strip()
            artifact_name = (row.get("artifact_name") or "").strip()
            if not question and not ground_truth and not artifact_name:
                continue
            if not question or not ground_truth or not artifact_name:
                raise ValueError(
                    f"Dataset row {line_number} must provide question, "
                    "ground_truth, and artifact_name."
                )

            retrieved_nodes = retrieve_hybrid(
                question,
                artifact_name=artifact_name,
                top_k=top_k,
            )
            contexts = [
                node_with_score.node.get_content()
                for node_with_score in retrieved_nodes
            ]
            if not contexts:
                raise ValueError(
                    f"No indexed context retrieved for dataset row {line_number} "
                    f"({artifact_name}). Check that the artifact is uploaded and indexed."
                )
            samples.append(
                {
                    "question": question,
                    "ground_truth": ground_truth,
                    "contexts": contexts,
                }
            )

    if not samples:
        raise ValueError(
            f"No labeled examples found in {dataset_path}. "
            "Fill in the evaluation CSV before running the evaluation."
        )
    return samples


def evaluate_retrieval(
    dataset_path: Path,
    *,
    report_path: Path,
    top_k: int,
    threshold: float,
) -> bool:
    samples = _load_samples(dataset_path, top_k)
    per_example = []
    for index, sample in enumerate(samples, start=1):
        evaluation = evaluate_retrieval_contexts(
            str(sample["question"]),
            str(sample["ground_truth"]),
            list(sample["contexts"]),
        )
        per_example.append(
            {
                "example": index,
                "question": sample["question"],
                "context_precision": evaluation.context_precision,
                "context_recall": evaluation.context_recall,
                "relevant_contexts": evaluation.relevant_contexts,
                "supported_ground_truth_claims": evaluation.supported_claims,
            }
        )
    averages = {
        metric: sum(float(item[metric]) for item in per_example) / len(per_example)
        for metric in ("context_precision", "context_recall")
    }
    report = {
        "dataset": str(dataset_path),
        "examples": len(samples),
        "top_k": top_k,
        "threshold": threshold,
        "metrics": averages,
        "per_example": per_example,
        "passed": all(value > threshold for value in averages.values()),
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    for metric, value in averages.items():
        print(f"{metric}: {value:.1%} (target: >{threshold:.0%})")
    print(f"Report: {report_path}")
    return report["passed"]


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Evaluate LlamaIndex hybrid BM25/vector retrieval using "
            "Claude-judged context precision and recall."
        )
    )
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--threshold", type=float, default=0.90)
    args = parser.parse_args()

    if args.top_k < 1:
        parser.error("--top-k must be at least 1")
    if not 0 < args.threshold <= 1:
        parser.error("--threshold must be greater than 0 and at most 1")
    if not args.dataset.is_file():
        parser.error(f"Evaluation dataset does not exist: {args.dataset}")

    passed = evaluate_retrieval(
        args.dataset,
        report_path=args.report,
        top_k=args.top_k,
        threshold=args.threshold,
    )
    raise SystemExit(0 if passed else 1)


if __name__ == "__main__":
    main()
