from store import Hit


def citation(hit: Hit) -> str:
    # file name, then the character span in the parsed text
    return f"{hit.source} chars {hit.start}-{hit.end}"
