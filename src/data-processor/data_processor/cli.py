"""Command line for the data-processor container.

    data-processor pages                                # list booklets and page counts
    data-processor try-page --set 21005-1 --page 52     # caption one page, print it
    data-processor caption --set 21005-1                # caption a whole set (COSTS MONEY)
    data-processor caption --set 21005-1 --pages 52-53  # caption chosen pages only
    data-processor embed                                # chunks.jsonl -> ChromaDB
    data-processor query "spanning a gap"               # search the index

try-page exists to check one page before spending anything on the full corpus: the whole
pipeline rests on the captions being specific enough to retrieve on.
"""

import argparse
import json
import sys

from . import chunks, config, render

# Looks up a booklet in the snapshot, or None if it doesn't exist.
def find_booklet(set_num: str, booklet: int = 1):
    """The manifest entry for one booklet, or None if this snapshot has no such file."""
    for b in config.booklets():
        if b["set_num"] == set_num and b["booklet"] == booklet:
            return b
    return None

# Notifies the user that a booklet is missing.
def missing_booklet(set_num: str, booklet: int) -> str:
    """Message naming what the snapshot does have, so the next guess is an informed one."""
    have = sorted({b["set_num"] for b in config.booklets()})
    return (
        f"data-processor: no booklet {booklet} for set {set_num}.\n"
        f"sets in this snapshot: {', '.join(have) or '(none -- run `make pull-data`)'}"
    )

# Command line entry point to caption one page and print the JSON.
def cmd_try_page(args) -> int:
    import anthropic

    from . import caption

    # Find the booklet in the snapshot, or complain if it doesn't exist.
    book = find_booklet(args.set, args.booklet)
    if book is None:
        print(missing_booklet(args.set, args.booklet), file=sys.stderr)
        return 1

    # Look up the building name from the Rebrickable theme extract, or fall back to the set number.
    names = config.set_names()
    building = names.get(args.set, {}).get("name", args.set)

    # Render the page to PNG bytes, and optionally save it to disk for eyeballing.
    png = render.render_page(book["path"], args.page)
    if args.save_png:
        with open(args.save_png, "wb") as fh:
            fh.write(png)
        print(f"rendered page to {args.save_png} ({len(png)/1000:.0f} kB)", file=sys.stderr)

    # Caption the page and print the JSON result, along with the token usage.
    result = caption.caption_page(
        anthropic.Anthropic(),
        png,
        set_num=args.set,
        building=building,
        page=args.page,
        model=args.model,
        effort=args.effort,
    )
    print(json.dumps(result["caption"], indent=2))
    u = result["usage"]
    print(
        f"\n{result['model']}  in={u['input_tokens']} out={u['output_tokens']} tokens",
        file=sys.stderr,
    )
    return 0

# Command line entry point to caption every page of the snapshot into chunks.jsonl.
def cmd_caption(args) -> int:
    """The expensive pass: renders every page and sends it to Claude.

    Resumable -- pages already logged as done in pages.jsonl are skipped, so an interrupted
    run costs nothing to restart and a failed page is retried by simply running it again.
    """
    import anthropic

    from . import caption

    books = config.booklets()
    if args.set:
        books = [b for b in books if b["set_num"] in args.set]
        if not books:
            print(missing_booklet(args.set[0], 1), file=sys.stderr)
            return 1

    names = config.set_names()
    pages = sum(render.page_count(b["path"]) for b in books)
    print(f"{len(books)} booklet(s), {pages} pages, model={args.model}, effort={args.effort}",
          file=sys.stderr)

    stats = caption.run(
        anthropic.Anthropic(), books, names, config.snapshot_id(),
        chunks_path=config.chunks_path(), pages_path=config.pages_path(),
        model=args.model, effort=args.effort, max_pages=args.max_pages, pages=args.pages,
    )

    print(f"\ncaptioned {stats.get('captioned', 0)} pages -> {stats.get('chunks', 0)} chunks"
          f"  ({stats.get('skipped', 0)} skipped, {stats.get('flagged', 0)} flagged,"
          f" {stats.get('already done', 0)} already done)", file=sys.stderr)
    print(f"tokens: {stats.get('input_tokens', 0)} in, {stats.get('output_tokens', 0)} out",
          file=sys.stderr)
    print(f"chunks -> {config.chunks_path()}\nlog    -> {config.pages_path()}", file=sys.stderr)
    return 0


# Command line entry point to load chunks.jsonl into ChromaDB, without any API calls.
def cmd_embed(args) -> int:
    """chunks.jsonl -> ChromaDB. No API calls: Chroma runs the embedding model locally."""
    from . import embed, store

    path = config.chunks_path()
    records = chunks.read(path)
    if not records:
        print(f"data-processor: no chunks at {path} -- run `caption` first", file=sys.stderr)
        return 1

    col = store.collection()
    print(f"embedding {len(records)} chunks from {path}", file=sys.stderr)
    n = embed.embed_records(records, collection=col)
    print(f"embedded {n} chunks into collection '{store.collection_name()}' "
          f"({col.count()} total)", file=sys.stderr)
    return 0

# Command line entry point to search the index, without any API calls.
def cmd_query(args) -> int:
    """Search the index. No API calls: the query is embedded locally, same as the chunks."""
    from . import query as q, store

    col = store.collection()
    if col.count() == 0:
        print(f"data-processor: collection '{store.collection_name()}' is empty -- run `embed` first",
              file=sys.stderr)
        return 1

    weights = {k: v for k, v in (("dense", args.w_dense), ("bm25", args.w_bm25))
               if v is not None}
    client = None
    if args.self_rag or args.rerank or args.rewrite:
        import anthropic
        client = anthropic.Anthropic()

    # Self-RAG's Retrieve token runs FIRST, on the user's own words. The rewriter below
    # reshapes a question into build vocabulary and drops building names, so judging a
    # rewritten query would be judging something the user never asked -- and would pay for
    # a rewrite that is then thrown away when the answer is No.
    if args.self_rag:
        from . import selfrag
        decision = selfrag.should_retrieve(client, args.text)
        print(f"Retrieve = {'Yes' if decision['retrieve'] else 'No'}: {decision['reason']}\n",
              file=sys.stderr)
        if not decision["retrieve"]:
            return 0

    # Pre-retrieval query manipulation: translate the question into the vocabulary the
    # chunks are written in. Both versions are printed so any drift is visible.
    text = args.text
    if args.rewrite:
        from . import rewrite
        r = rewrite.rewrite_query(client, args.text)
        if r["changed"]:
            print(f"query rewritten ({r['why']}):\n  before: {args.text}\n  after:  "
                  f"{r['rewritten']}\n", file=sys.stderr)
            text = r["rewritten"]
        else:
            print(f"query unchanged ({r['why']})\n", file=sys.stderr)

    hits = q.search(col, text, n=args.candidates if args.rerank else args.n,
                    mode=args.mode, candidates=args.candidates,
                    k=q.RRF_K if args.rrf_k is None else args.rrf_k, weights=weights or None)
    if not hits:
        print("no matches", file=sys.stderr)
        return 0

    # Post-retrieval re-ranking: the retriever was fast and lossy, so judge the survivors
    # on the (query, chunk) pair rather than on vectors.
    if args.rerank:
        from . import rerank
        before = len(hits)
        hits = rerank.rerank(client, text, hits, n=args.n)
        print(f"re-ranked {before} candidates -> {len(hits)}\n", file=sys.stderr)

    # Self-RAG's IsREL token: drop whatever does not actually bear on the query.
    dropped = []
    if args.self_rag:
        from . import selfrag
        graded = selfrag.filter_relevant(client, text, hits)
        hits, dropped = graded["kept"], graded["dropped"]
        for d in dropped:
            print(f"IsREL = No  {d['metadata'].get('name')} p{d['metadata'].get('page')}: "
                  f"{d['isrel_why']}", file=sys.stderr)
        if not hits:
            print("every candidate was judged irrelevant", file=sys.stderr)
            return 0

    print(f"query: {text!r}   mode={args.mode}   {col.count()} chunks indexed\n")
    for i, hit in enumerate(hits, 1):
        m = hit["metadata"]
        where = f"{m['name']} ({m['set_num']}) page {m['page']}"
        if m.get("step"):
            where += f", step {m['step']}"
        detail = ""
        if hit.get("relevance") is not None:
            detail += f"  [rerank {hit['relevance']}/100]"
        if hit.get("ranks"):
            detail += "  [" + ", ".join(f"{k} #{v}" for k, v in hit["ranks"].items()) + "]"
        print(f"{i}. {hit['score']:.4f}  {where}{detail}")
        print(f"   {hit['document']}")
        if args.expand:
            for sib in q.expand_to_page(col, hit):
                if sib["id"] != hit["id"]:
                    print(f"     + same page, step {sib['metadata'].get('step')}: "
                          f"{sib['document'][:100]}...")
        print()
    return 0


# Command line entry point to list booklets and page counts, without any API calls.
def cmd_pages(args) -> int:
    """List the booklets in the snapshot and their page counts. No API calls."""
    names = config.set_names()
    print(f"snapshot {config.snapshot_id()}")
    for b in config.booklets():
        name = names.get(b["set_num"], {}).get("name", "?")
        print(f"  {b['set_num']:<10} {name:<34} booklet {b['booklet']}/{b['of']}  "
              f"{render.page_count(b['path'])} pages")
    return 0

# Parses a page selection like "1-17,52-53,99" into sorted page numbers.
def page_list(text: str) -> list[int]:
    pages = set()
    try:
        for part in text.split(","):
            lo, _, hi = part.strip().partition("-")
            pages.update(range(int(lo), int(hi or lo) + 1))
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a page list: {text!r} (use e.g. 1-17,52-53,99)")
    if not pages or min(pages) < 1:
        raise argparse.ArgumentTypeError(f"pages are numbered from 1: {text!r}")
    return sorted(pages)


# Builds the command-line parser.
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="data-processor", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)

    t = sub.add_parser("try-page", help="caption a single page and print the JSON")
    t.add_argument("--set", required=True, help="set number, e.g. 21005-1")
    t.add_argument("--page", type=int, required=True, help="1-indexed page in the booklet")
    t.add_argument("--booklet", type=int, default=1)
    t.add_argument("--model", default=None, help="default: claude-opus-5-5")
    t.add_argument("--effort", default="medium", choices=["low", "medium", "high"])
    t.add_argument("--save-png", help="also write the rendered page here, to eyeball it")
    t.set_defaults(func=cmd_try_page)

    c = sub.add_parser("caption", help="caption every page into chunks.jsonl (COSTS MONEY)")
    c.add_argument("--set", action="append", help="limit to a set; repeatable")
    which = c.add_mutually_exclusive_group()
    which.add_argument("--max-pages", type=int, help="only the first N pages of each booklet")
    which.add_argument("--pages", type=page_list,
                       help="only these pages of each booklet, e.g. 1-17,52-53,99")
    c.add_argument("--model", default=None, help="default: claude-opus-5-5")
    c.add_argument("--effort", default="medium", choices=["low", "medium", "high"])
    c.set_defaults(func=cmd_caption)

    e = sub.add_parser("embed", help="load chunks.jsonl into ChromaDB (no API calls)")
    e.set_defaults(func=cmd_embed)

    q = sub.add_parser("query", help="search the index (no API calls)")
    q.add_argument("text", help="what to search for")
    q.add_argument("-n", type=int, default=5, help="how many results (default 5)")
    q.add_argument("--mode", default="hybrid", choices=["hybrid", "dense", "bm25"])
    q.add_argument("--candidates", type=int, default=50,
                   help="how many each method contributes before fusion")
    q.add_argument("--rrf-k", type=int, default=None,
                   help="RRF ranking constant (default 60; Lecture 5's example uses 0)")
    q.add_argument("--w-dense", type=float, default=None, help="RRF weight for dense (default 0.5)")
    q.add_argument("--w-bm25", type=float, default=None, help="RRF weight for BM25 (default 0.5)")
    q.add_argument("--rewrite", action="store_true",
                   help="rewrite the query into build-technique vocabulary first (COSTS MONEY)")
    q.add_argument("--rerank", action="store_true",
                   help="re-rank the candidates with Claude before showing them (COSTS MONEY)")
    q.add_argument("--self-rag", action="store_true",
                   help="add the Retrieve and IsREL reflection checks (COSTS MONEY)")
    q.add_argument("--expand", action="store_true",
                   help="also show the other steps on each matching page")
    q.set_defaults(func=cmd_query)

    g = sub.add_parser("pages", help="list booklets and page counts (no API calls)")
    g.set_defaults(func=cmd_pages)

    return p


# Parses the arguments and runs the chosen command.
def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    # Every command resolves paths through the snapshot pointer, so a missing one is the
    # single most likely first-run failure. It said its piece in a traceback before.
    try:
        config.snapshot_id()
    except FileNotFoundError as e:
        print(f"data-processor: {e}", file=sys.stderr)
        print("  `make restore-corpus` is enough for embed and query;"
              " caption and pages need `make pull-data`.", file=sys.stderr)
        return 1
    if getattr(args, "model", None) is None and args.command in ("try-page", "caption"):
        from . import caption
        args.model = caption.MODEL
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
