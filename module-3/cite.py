# Point a retrieved chunk back at the file and character span it came from.

from store import Hit


def citation(hit: Hit) -> str:
    return f"{hit.source} chars {hit.start}-{hit.end}"
