# Ask one question and print the chunk with its file location.

from benchmark import load_store
from cite import citation
from hybrid import retrieve


def main():
    question = "How many days of annual leave?"
    hits = retrieve(load_store(), question, "rerank")
    print(question)
    if not hits:
        print("nothing matched")
        return
    hit = hits[0]
    print(hit.text)
    print(citation(hit))


if __name__ == "__main__":
    main()
