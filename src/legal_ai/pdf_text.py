"""Read a PDF as lines that remember their font size and position.

Plain text extraction loses the layout, and in these Acts the layout carries meaning:
small print in the margin is a section title, tiny digits are footnote marks.
"""

from dataclasses import dataclass

from pypdf import PdfReader


@dataclass
class Line:
    page: int
    x: float
    y: float
    size: float
    text: str


def read_lines(path, min_size=0):
    """Return every printed line in reading order, skipping text smaller than min_size."""
    lines = []
    for number, page in enumerate(PdfReader(path).pages, start=1):
        current = None

        def visit(text, cm, tm, font, font_size):
            nonlocal current
            size = round(abs(font_size * (tm[0] or tm[1]) * (cm[0] or 1)), 1)
            x, y = tm[4] * cm[0] + cm[4], tm[5] * cm[3] + cm[5]
            text = text.replace("\n", "")
            if not text or size < min_size:
                return
            same_line = current and abs(current.y - y) < 2 and abs(current.size - size) < 0.6
            if same_line:
                current.text += text
            elif text.strip():
                current = Line(number, x, y, size, text)
                lines.append(current)

        page.extract_text(visitor_text=visit)
    return lines
