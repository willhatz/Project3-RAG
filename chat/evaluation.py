"""Run a small live answer-accuracy benchmark against the configured RAG backend."""

from dataclasses import dataclass
from typing import Callable

from chat.answer import generate_answer
from chat.sources import Answer


@dataclass(frozen=True)
class EvaluationCase:
    question: str
    expected_facts: tuple[str, ...]
    event: str = "cyclone_ditwah"


@dataclass(frozen=True)
class EvaluationResult:
    case: EvaluationCase
    answer: Answer
    missing_facts: tuple[str, ...]

    @property
    def passed(self) -> bool:
        return not self.missing_facts and self.answer.cited


GOLDEN_CASES = (
    EvaluationCase(
        question="How many deaths had been reported by 17 December during Cyclone Ditwah?",
        expected_facts=("643 deaths", "17 December"),
    ),
    EvaluationCase(
        question="What was the reported death toll in Kandy during Cyclone Ditwah?",
        expected_facts=("Kandy", "118 deaths"),
    ),
)


def evaluate_response(case: EvaluationCase, answer: Answer) -> EvaluationResult:
    normalized = " ".join(answer.text.split()).casefold()
    missing_facts = tuple(
        fact for fact in case.expected_facts if fact.casefold() not in normalized
    )
    return EvaluationResult(case, answer, missing_facts)


def run_evaluation(
    answer_fn: Callable[..., Answer] = generate_answer,
) -> list[EvaluationResult]:
    return [
        evaluate_response(
            case,
            answer_fn(case.question, event=case.event),
        )
        for case in GOLDEN_CASES
    ]


def main() -> int:
    results = run_evaluation()
    for result in results:
        status = "PASS" if result.passed else "FAIL"
        print(f"[{status}] {result.case.question}")
        if result.missing_facts:
            print("  Missing expected facts: " + ", ".join(result.missing_facts))
        if not result.answer.cited:
            print("  Answer did not cite a retrieved source.")
        print(f"  Answer: {result.answer.text}")

    passed = sum(result.passed for result in results)
    print(f"Accuracy checks passed: {passed}/{len(results)}")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
