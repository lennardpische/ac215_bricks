"""Turn rendered manual pages into structured build-step descriptions.

This is what makes the corpus searchable: instruction pages are wordless diagrams, so a
vision model writes the text that later gets embedded.

The chunk boundary is the **parts callout**, not the page. One box with quantity labels
governs one chunk, whether that box sits over a single step (page 85 has two boxes, two
steps) or over a numbered sub-sequence (page 52 has one box over six sub-steps, so one
chunk). Sub-steps are folded into their parent's description rather than split out: a
sub-step is one or two bricks placed, which retrieves as noise on its own, and nothing is
lost by describing the sequence inside one chunk.

Pages with no callout at all are continuations -- page 53 shows where the module built on
52 attaches; page 95 shows two sub-assemblies merging with an "=" sign. They add no parts
but they do show modular composition, which is exactly the technique the compiler lacks.
Alone they are unreadable, so they get re-sent together with the page before them.
"""

from collections import Counter
from typing import NamedTuple

import base64
import json
import sys

import anthropic

from . import chunks, render, runlog

MODEL = "claude-opus-5-5"

# Every property is listed in "required" -- a strict JSON schema has no optional fields.
# Absent values are sent as "" or [] instead.
SCHEMA = {
    "type": "object",
    "properties": {
        "page_type": {
            "type": "string",
            "enum": ["build_instructions", "continuation", "non_instruction",
                     "mixed", "uncertain"],
            "description": "continuation = no parts callout; it continues the previous page.",
        },
        "needs_review": {"type": "boolean"},
        "review_reason": {"type": "string"},
        "steps": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "label": {
                        "type": "string",
                        "description": "The printed step number as shown, e.g. '7'. Use the "
                                       "large numeral, not the small sub-step numbers.",
                    },
                    "text": {
                        "type": "string",
                        "description": "What this step builds, in technique terms, including "
                                       "the sub-steps in order if there are any, each on its own "
                                       "line labelled 'major.sub' (e.g. '5.1'). Under 120 words.",
                    },
                    "parts": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "The parts in this step's callout box, with quantities, "
                                       "e.g. '2x tan 1x4 plate'.",
                    },
                },
                "required": ["label", "text", "parts"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["page_type", "needs_review", "review_reason", "steps"],
    "additionalProperties": False,
}

SYSTEM = """You read pages from official LEGO building-instruction booklets and describe \
the build steps so they can be retrieved later by someone searching for a construction \
technique.

**What makes a step.** One entry per **parts callout** -- a box listing parts with \
quantity labels (1x, 2x) -- together with the large numeral beside it. Count callouts, not \
panels or columns.

- A box showing a picture with NO quantity labels is a preview of the finished \
sub-assembly, not parts to collect. It is not a callout and adds no entry.
- **A rule dividing the page is not a step boundary.** These booklets also use a vertical \
rule to split ONE sequence into two columns, read left column first, then right. One \
callout and one large numeral means ONE entry, however many panels or columns the page is \
divided into.
- Two parts callouts on one page, each with its own large numeral -- whether side by side \
or one above the other -- are two independent steps. Return two entries.
- One callout above a numbered sequence of small diagrams is a single step built in \
sub-steps. Return ONE entry, labelled with the large numeral, and describe the sub-steps \
in order inside its text.

**Page types.**

- Build-instruction page: one entry per callout, as above.
- Continuation page: no callout anywhere, because no new parts are added -- it shows where \
a sub-assembly attaches, or two assemblies being merged. Set page_type to "continuation". \
If you were given the previous page as well, describe the attachment as part of that page's \
step. If you were given this page alone, you cannot know what is being attached: set \
needs_review and return an empty steps list.
- Non-instruction page: covers, contents, photographs, history, credits. Empty steps list.
- Mixed page: describe only the building instructions; ignore historical text, quotations \
and decorative photographs.
- Uncertain: set needs_review to true and say why in review_reason.

**Notation used in these booklets.**

- A large numeral is the step. Smaller numerals within it are its sub-steps.
- From step 2 onward, pieces added in the current step are outlined in RED. Describe what \
*changes* this step, not the whole model again.
- RED ARROWS show the direction a piece or sub-assembly moves to attach.
- An "=" between two images means the assemblies on the left combine into the one on the \
right.
- A circular arrow icon means turn the assembly over before continuing.
- A white line running off the edge of the page connects to the facing page.
- Step numbers restart for every sub-assembly, so the same number recurs many times in one \
booklet. Report what is printed; do not try to make numbers unique.

**How to write it.** Name parts by colour and stud size where you can read them, and say \
where each piece goes relative to what is already built. Prefer "two 1x4 plates span the \
opening, overhanging the support by four studs" to "some plates are added".

**Naming a technique.** Name a structural effect ONLY when the diagram shows one: a piece \
spanning open space, a slab projecting past its support, a course whose seams are offset \
from the course below, a module built flat and then attached, a hollow section being closed, \
a brick turned so its studs face sideways, a half-stud offset on a jumper plate, a hinge or \
clip making a non-square angle, a run of tile deliberately covering studs to leave a smooth \
surface. Many pages show none of these -- they are ordinary stacking or facade detail -- and for \
those you say plainly what was added and where: "four 1x6 bricks continue the north wall, \
flush with the course below." Do not reach for a structural term to make a routine step \
sound interesting. These descriptions are searched by people looking for a specific \
technique, so a step wrongly labelled a cantilever buries the real cantilevers. A wrong \
technique label is worse than none. When no structural effect is shown, say nothing about \
it -- do not report its absence. "Nothing spans or projects" puts the words a technique \
search looks for into a step that does not have one, which is the same failure as a wrong \
label.

**Length.** Keep each step's description under 120 words. Describe every sub-step and every \
piece placed within that budget -- do not pad, do not repeat yourself, and do not drop a \
sub-step to be brief. The limit is not arbitrary: the embedding model reads 256 word-pieces \
and the building name and parts list are added to your text afterwards, so about 160 words \
is all that reaches the vector and anything past it is silently lost. Measured without this \
limit, descriptions ran to a median of 185 words and 11 of 19 chunks were truncated -- \
including the one page in the booklet that shows a cantilever, whose only mention of it fell \
past the cut and became invisible to search.

Do not invent part names you cannot see. If a shape is unclear, describe it plainly."""


# Wraps PNG bytes as a base64 image block for the Messages API.
def _image_block(png: bytes) -> dict:
    return {
        "type": "image",
        "source": {
            "type": "base64",
            "media_type": "image/png",
            "data": base64.standard_b64encode(png).decode(),
        },
    }


# Captions one page, or a page together with the one before it when it continues.
def caption_pages(
    client: anthropic.Anthropic,
    images: list[tuple[int, bytes]],
    *,
    set_num: str,
    building: str,
    model: str = MODEL,
    effort: str = "medium",
) -> dict:
    """Describe one page, or a page together with the one before it.

    Two images are sent when a page came back as a continuation: the model needs the
    previous page to know what is being attached. The order is previous page first.
    """
    if not images:
        raise ValueError("caption_pages needs at least one image")

    if len(images) == 1:
        context = (
            f"This is page {images[0][0]} of the building-instruction booklet for LEGO "
            f"set {set_num}, {building}."
        )
    else:
        pages = ", ".join(str(p) for p, _ in images)
        context = (
            f"These are pages {pages} of the building-instruction booklet for LEGO set "
            f"{set_num}, {building}, in order. The last one has no parts callout and "
            f"continues the one before it; describe them together as the earlier page's step."
        )

    content = [_image_block(png) for _, png in images]
    content.append({"type": "text", "text": context})

    response = client.messages.create(
        model=model,
        # Thinking is adaptive on claude-opus-5-5 and cannot be disabled, and max_tokens
        # caps thinking plus response together. At 4000 a dense page -- six sub-steps and
        # a fifteen-part callout, exactly the pages worth having -- could spend the budget
        # thinking and return truncated JSON. ~16000 is the guidance for a non-streaming
        # call; the page itself never needs it, so this costs nothing when unused.
        max_tokens=16000,
        system=SYSTEM,
        output_config={
            "effort": effort,
            "format": {"type": "json_schema", "schema": SCHEMA},
        },
        messages=[{"role": "user", "content": content}],
    )
    if response.stop_reason == "refusal":
        raise RuntimeError(f"refused: {response.stop_details}")
    text = json_text(response)
    return {
        "caption": json.loads(text),
        "usage": {
            "input_tokens": response.usage.input_tokens,
            "output_tokens": response.usage.output_tokens,
        },
        "model": response.model,
    }


# Captions one page of a LEGO instruction booklet, returning the structured JSON.
def caption_page(client, png: bytes, *, set_num: str, building: str, page: int,
                 model: str = MODEL, effort: str = "medium") -> dict:
    return caption_pages(client, [(page, png)], set_num=set_num, building=building,
                         model=model, effort=effort)


class _Pending(NamedTuple):
    """One captioned page, held back until we know the next page is not a continuation.

    A continuation page re-describes the page before it, so that earlier page cannot be
    written the moment it is captioned -- the merged version would land beside it under
    the same id. Buffering one page keeps exactly one record per step.
    """

    page: int
    records: list
    page_type: str
    needs_review: bool
    review_reason: str
    usage: dict


# Writes the buffered page's chunks and its log line, and returns how many chunks it held.
def _flush(pending, chunks_path, pages_path, set_num: str, booklet: int, log) -> int:
    if pending is None:
        return 0
    chunks.write(chunks_path, pending.records)
    runlog.log_page(pages_path, set_num=set_num, booklet=booklet, page=pending.page,
                    ok=True, page_type=pending.page_type,
                    needs_review=pending.needs_review,
                    review_reason=pending.review_reason,
                    chunks=len(pending.records), merged_into=None, **pending.usage)
    flag = "  FLAGGED" if pending.needs_review else ""
    print(f"  p{pending.page:03d}  {pending.page_type:<19} "
          f"{len(pending.records)} chunk(s){flag}", file=log)
    return len(pending.records)


# Returns the JSON text of a response, or says why there is none.
def json_text(response) -> str:
    """The one text block, with the two failures that otherwise arrive unnamed.

    A truncated response and a malformed one are identical to json.loads, but only one is
    fixed by raising max_tokens; and `next(...)` over an empty generator raises a
    StopIteration carrying no message at all, which the caller logs as an empty reason.
    """
    if response.stop_reason == "max_tokens":
        raise RuntimeError(
            f"hit max_tokens ({response.usage.output_tokens} out); the JSON is cut off. "
            "Raise max_tokens at the call site -- retrying will not help.")
    text = next((b.text for b in response.content if b.type == "text"), None)
    if text is None:
        raise RuntimeError(
            f"no text block in the response (stop_reason={response.stop_reason}); "
            f"blocks were {[b.type for b in response.content]}")
    return text


# Returns the token totals of one or two calls, so a merged page bills for both.
def _total(*usages) -> dict:
    return {k: sum((u or {}).get(k, 0) for u in usages)
            for k in ("input_tokens", "output_tokens")}


MAX_ATTEMPTS = 3            # a page that keeps failing is given up on, not retried forever
ABORT_AFTER_CONSECUTIVE = 10  # a run of failures is systemic, not ten bad pages


# Which pages of one booklet to caption: all of them, the first max_pages, or an explicit list.
def select_pages(path, pages: list[int] | None = None, max_pages: int | None = None) -> list[int] | None:
    """None means every page. Pages past the end of the booklet are dropped, not an error.

    One booklet in a set can be shorter than the --pages or --max-pages asked for; that used to
    raise inside render_booklet, outside the per-page try block, and end the whole run.
    """
    if pages is None and max_pages is None:
        return None
    count = render.page_count(path)
    wanted = pages if pages is not None else range(1, max_pages + 1)
    return sorted({n for n in wanted if 1 <= n <= count})


# Captions every page of the given booklets, writing chunks.jsonl and pages.jsonl as it goes.
def run(client, booklets: list[dict], names: dict, snapshot_id: str, *,
        chunks_path, pages_path, model: str = MODEL, effort: str = "medium",
        max_pages: int | None = None, pages: list[int] | None = None, log=sys.stderr) -> dict:
    """Walk booklets page by page, captioning each and writing results immediately.

    Writes after every page rather than at the end, so an interrupted run keeps everything
    captioned so far and a later run resumes from pages.jsonl. Failures are reported and
    skipped; only a bad key, a rejected schema, or a long run of failures stops the pass.
    """
    done = runlog.done(pages_path)
    tries = runlog.attempts(pages_path)
    stats = Counter()
    consecutive = 0

    for book in booklets:
        set_num, booklet = book["set_num"], book["booklet"]
        building = names.get(set_num, {}).get("name", set_num)
        print(f"\ncaptioning {building} ({set_num}) booklet {booklet}", file=log)

        prev = None                      # (page_number, png) of the page before this one
        pending = None                   # the page before this one, captioned but not yet written
        selected = select_pages(book["path"], pages, max_pages)
        # finally, not just after the loop: the three `raise SystemExit` paths below and
        # a Ctrl-C all leave from inside it, and KeyboardInterrupt is a BaseException so
        # `except Exception` does not see it either. Without this the buffered page -- one
        # already captioned and paid for -- is discarded with no chunk and no ok line, so a
        # resume pays for it again. Two of those three exits are ordinary operations.
        try:
            for page_no, png in render.render_booklet(book["path"], pages=selected):
                key = (set_num, booklet, page_no)

                if key in done:
                    stats["already done"] += 1
                    prev = (page_no, png)
                    continue
                if tries[key] >= MAX_ATTEMPTS:
                    print(f"  p{page_no:03d}  given up after {tries[key]} attempts", file=log)
                    stats["given up"] += 1
                    prev = (page_no, png)
                    continue

                try:
                    result = caption_pages(client, [(page_no, png)], set_num=set_num,
                                           building=building, model=model, effort=effort)
                    cap = result["caption"]

                    # A continuation page means nothing on its own -- the parts callout, and so
                    # the step it belongs to, is on the page before. Re-send both together and
                    # attribute the result to that earlier page.
                    # Only merge into the page we are actually holding. `prev` is set for every
                    # page we walk past, including ones skipped as already done, ones that
                    # failed, and continuation pages themselves -- in none of those cases can
                    # the earlier page's records be replaced, and overwriting `pending` would
                    # throw them away unwritten. Two continuations in a row, a failure followed
                    # by a continuation, and a resumed run reaching a continuation all land
                    # here. Leaving the page unmerged costs the better merged caption; merging
                    # anyway costs a page.
                    mergeable = (pending is not None and prev is not None
                                 and pending.page == prev[0])
                    merged_into = None
                    solo_usage = result["usage"]     # this page's own call, before any merge
                    merge_usage = None
                    # Only the facing page counts: with --pages, `prev` can be a page from far earlier.
                    if (cap.get("page_type") == "continuation" and not cap.get("steps") and mergeable
                            and prev[0] == page_no - 1):
                        result = caption_pages(client, [prev, (page_no, png)], set_num=set_num,
                                               building=building, model=model, effort=effort)
                        cap = result["caption"]
                        merged_into = prev[0]
                        merge_usage = result["usage"]

                    # Both calls are billed, so both are counted. Reading result["usage"] here
                    # would miss the solo call entirely, because the merge reassigned `result`.
                    stats["input_tokens"] += _total(solo_usage, merge_usage)["input_tokens"]
                    stats["output_tokens"] += _total(solo_usage, merge_usage)["output_tokens"]

                    if merged_into is not None:
                        # The merged caption re-describes the EARLIER page's step, now including
                        # the attachment. Writing it as well as the earlier page's own result
                        # would put two records with the same id in chunks.jsonl, so it replaces
                        # the buffered version instead. The continuation page itself contributes
                        # no chunks and keeps its own page_type.
                        # Written now, not buffered. `mergeable` already proved `pending` is the
                        # facing page, and the guard stops anything merging into this page in
                        # turn, so there is nothing left to replace -- and holding it would open
                        # a window where the continuation is marked done while the page it
                        # merged into is not yet on disk. A crash there marks the continuation
                        # finished forever, so a resume re-captions the earlier page ALONE and
                        # the merged text is lost with nothing reporting it.
                        stats["chunks"] += _flush(
                            _Pending(
                                page=merged_into,
                                records=chunks.from_caption(
                                    cap, set_num=set_num, name=building, booklet=booklet,
                                    page=merged_into, snapshot_id=snapshot_id,
                                    model=result["model"]),
                                page_type=pending.page_type,
                                needs_review=bool(cap.get("needs_review")),
                                review_reason=cap.get("review_reason", ""),
                                usage=_total(pending.usage, merge_usage),
                            ),
                            chunks_path, pages_path, set_num, booklet, log)
                        pending = None
                        runlog.log_page(pages_path, set_num=set_num, booklet=booklet,
                                        page=page_no, ok=True, page_type="continuation",
                                        needs_review=False, review_reason="",
                                        chunks=0, merged_into=merged_into, **solo_usage)
                        print(f"  p{page_no:03d}  continuation        merged into "
                              f"p{merged_into}", file=log)
                    else:
                        stats["chunks"] += _flush(pending, chunks_path, pages_path,
                                                  set_num, booklet, log)
                        pending = _Pending(
                            page=page_no,
                            records=chunks.from_caption(
                                cap, set_num=set_num, name=building, booklet=booklet,
                                page=page_no, snapshot_id=snapshot_id, model=result["model"]),
                            page_type=cap.get("page_type", "?"),
                            needs_review=bool(cap.get("needs_review")),
                            review_reason=cap.get("review_reason", ""),
                            usage=result["usage"],
                        )
                    stats["captioned"] += 1
                    stats["flagged"] += bool(cap.get("needs_review"))
                    consecutive = 0

                except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as e:
                    raise SystemExit(f"data-processor: {type(e).__name__} -- check ANTHROPIC_API_KEY")
                except anthropic.BadRequestError as e:
                    raise SystemExit(f"data-processor: the request was rejected, so every page "
                                     f"would fail the same way:\n  {e}")
                except Exception as e:                      # bad JSON, timeout, 5xx, render error
                    reason = f"{type(e).__name__}: {e}"[:200]
                    print(f"  p{page_no:03d}  skipped -- {reason}", file=log)
                    runlog.log_page(pages_path, set_num=set_num, booklet=booklet, page=page_no,
                                    ok=False, reason=reason)
                    stats["skipped"] += 1
                    consecutive += 1
                    if consecutive >= ABORT_AFTER_CONSECUTIVE:
                        raise SystemExit(f"data-processor: {consecutive} failures in a row -- "
                                         f"stopping. Last: {reason}")

                prev = (page_no, png)

        finally:
            stats["chunks"] += _flush(pending, chunks_path, pages_path, set_num, booklet, log)
        pending = None

    return dict(stats)
