"""Retrieve textbook pages with Chinese bigrams, BM25 and exact phrase matching."""

import argparse
import json
from pathlib import Path
import re
import sqlite3

DATABASE = Path(__file__).resolve().parents[3] / "data/textbooks/textbook.sqlite"
REQUEST_FILLERS = re.compile(
    r"帮我(?:做|设计|生成)(?:一[个款]|一个关于)?|"
    r"给我(?:做|设计|生成)(?:一[个款])?|"
    r"(?:的)?(?:教育)?(?:小)?游戏|教小朋友|教孩子|让幼儿|"
    r"[小中大]班"
)
# For a broad washing request, retrieve concrete actions as well as routine reminders.
TOPIC_TERMS = {
    "洗手": ("打湿", "洗手液", "冲洗", "擦干", "手心", "手背", "肥皂", "搓洗"),
}


def normalize(text):
    return re.sub(r"\s+", "", text)


def tokenize(text):
    for part in re.findall(r"[\u3400-\u9fff]+|[a-zA-Z0-9]+", text.lower()):
        if re.fullmatch(r"[\u3400-\u9fff]+", part):
            yield from (part[i:i + 2] for i in range(len(part) - 1))
        else:
            yield part


def retrieve(query, age=None, term=None, limit=5, *, database=DATABASE):
    query = REQUEST_FILLERS.sub(" ", query)
    phrases = [x for x in re.findall(r"[\u3400-\u9fff]+|[a-zA-Z0-9]+", query) if len(x) >= 2]
    if len(phrases) == 1 and phrases[0] in TOPIC_TERMS:
        phrases.extend(TOPIC_TERMS[phrases[0]])
    tokens = list(dict.fromkeys(tokenize("，".join(phrases))))
    if not tokens or limit < 1:
        return []
    expression = " OR ".join(f'"{token}"' for token in tokens)
    with sqlite3.connect(Path(database).resolve().as_uri() + "?mode=ro", uri=True) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(
            "SELECT source, age, term, page, normalized, bm25(page_terms) AS score "
            "FROM page_terms JOIN pages ON pages.rowid = page_terms.rowid "
            "WHERE page_terms MATCH ? AND (? IS NULL OR age = ?) "
            "AND (? IS NULL OR term = ?) ORDER BY score LIMIT ?",
            (expression, age, age, term, term, max(80, limit * 4)),
        ).fetchall()
    ranked = sorted(rows, key=lambda row: (
        -sum(len(p) for p in phrases if p in row["normalized"]), row["score"],
        row["source"], row["page"],
    ))
    results = []
    for row in ranked:
        text = row["normalized"]
        positions = [text.find(key) for key in phrases if key in text]
        if not positions:
            matched = [token for token in tokens if token in text]
            if len(matched) < min(len(tokens), 2):
                continue
            positions = [text.find(token) for token in matched]
        start = max(0, min(positions, default=0) - 80)
        results.append({key: row[key] for key in ("source", "age", "term", "page")} |
                       {"excerpt": text[start:start + 480]})
        if len(results) >= limit:
            break
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", help="Separate keywords with spaces")
    parser.add_argument("--age", choices=("3-4", "4-5", "5-6"))
    parser.add_argument("--term", choices=("上", "下"))
    parser.add_argument("--limit", type=int, default=5)
    args = parser.parse_args()
    print(json.dumps(retrieve(args.query, args.age, args.term, args.limit),
                     ensure_ascii=False, indent=2))
