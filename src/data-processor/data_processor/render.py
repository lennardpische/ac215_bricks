"""PDF page -> PNG bytes.

The only thing we need out of the PDFs. Instruction pages carry almost no text (page 12
of Fallingwater extracts 11 characters: the part quantities and the page number), so the
meaning lives in the picture and a vision model has to read it.
"""

import pymupdf

# Anthropic resamples images whose long edge exceeds 1568px. Rendering under that keeps
# the upload small and avoids paying to send pixels the server throws away.
TARGET_WIDTH = 1400

# Returns the PNG for a given page of a PDF.
def render_page(pdf_path, page_number: int, target_width: int = TARGET_WIDTH) -> bytes:
    """Render a 1-indexed page to PNG bytes."""
    with pymupdf.open(pdf_path) as doc:
        if not 1 <= page_number <= doc.page_count:
            raise ValueError(f"{pdf_path} has {doc.page_count} pages; asked for {page_number}")
        page = doc[page_number - 1]
        zoom = target_width / page.rect.width
        pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom))
        return pix.tobytes("png")

# Yields every page of one booklet, opening the file once instead of per page.
def render_booklet(pdf_path, pages=None, target_width: int = TARGET_WIDTH):
    """Yield (page_number, png) for a booklet, in order.

    The caption loop walks a booklet front to back, so this is the shape it wants: one
    open, one pass, no page_count call beforehand. Reopening the file per page costs
    about 23% of render time (1.6s on a 108-page booklet, 24s across all 15) -- not
    enough to matter against API calls measured in seconds, but free to avoid here.

    `pages` restricts it to specific 1-indexed pages, for re-rendering a handful.
    """
    with pymupdf.open(pdf_path) as doc:
        for n in (pages if pages is not None else range(1, doc.page_count + 1)):
            if not 1 <= n <= doc.page_count:
                raise ValueError(f"{pdf_path} has {doc.page_count} pages; asked for {n}")
            page = doc[n - 1]
            zoom = target_width / page.rect.width
            yield n, page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom)).tobytes("png")


# Returns the number of pages in a pdf.
def page_count(pdf_path) -> int:
    with pymupdf.open(pdf_path) as doc:
        return doc.page_count
