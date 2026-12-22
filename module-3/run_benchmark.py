# Run the fixed questions three ways: vector, hybrid, and hybrid plus rerank.

from benchmark import CASES, grade, load_store
from hybrid import retrieve


def main() -> None:
    store = load_store()
    for mode in ("vector", "hybrid", "rerank"):
        marks = [grade(retrieve(store, case.question, mode), case) for case in CASES]
        print(f"{mode}: {sum(marks)}/{len(CASES)}")
        for case, ok in zip(CASES, marks):
            print(f"- {case.question}: {'pass' if ok else 'fail'}")
        print()


if __name__ == "__main__":
    main()
