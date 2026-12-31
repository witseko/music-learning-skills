"""Print source timestamps, breathing directions and concert notes on A4."""

from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas
from tabs import Note


def header(page: Canvas, key: str) -> None:
    """Repeat the reading key on each page."""
    page.setFillColorRGB(0.08, 0.19, 0.25)
    page.setFont("Helvetica-Bold", 21)
    page.drawString(34, 792, f"Harmonica in {key}   /   Richter tabs")
    page.setFont("Helvetica", 10)
    page.drawString(
        34,
        768,
        "+ blow     - draw     ' lower one semitone     > release bend     bars show relative duration",
    )
    page.drawString(
        34,
        752,
        "+6o overblow     -67 draw 6 and 7 together     -1:4 block 2 and 3 for an octave     ! tongue slap",
    )
    page.drawString(34, 734, "Phrase     Source time            Hole and concert pitch")
    page.drawRightString(560, 28, f"Page {page.getPageNumber()}")


def chart(phrases: list[list[Note]], key: str, path: Path) -> None:
    """Wrap long phrases while keeping each line playable in isolation."""
    with path.open("xb") as stream:
        page = Canvas(stream, pagesize=A4)
        page.setTitle(f"Harmonica in {key}")
        top = 0
        for number, phrase in enumerate(phrases, 1):
            for start in range(0, len(phrase), 7):
                if top < 80:
                    if top:
                        page.showPage()
                    header(page, key)
                    top = 704
                line = phrase[start : start + 7]
                tenths = round(line[0].start * 10)
                page.setFont("Helvetica-Bold", 10)
                page.setFillColorRGB(0.08, 0.19, 0.25)
                page.drawString(34, top, f"{number:02}")
                page.drawString(
                    76, top, f"{tenths // 600}:{tenths // 10 % 60:02}.{tenths % 10}"
                )
                for column, note in enumerate(line):
                    draw_note(page, note, 172 + column * 60, top)
                top -= 49
        page.save()


def draw_note(page: Canvas, note: Note, x: int, y: int) -> None:
    """Use signs as well as color so the tab works in grayscale."""
    page.setFillColorRGB(
        *((0.0, 0.38, 0.36) if note.tab[0] == "-" else (0.64, 0.24, 0.1))
    )
    page.setFont("Helvetica-Bold", 12 if ":" in note.tab else 14)
    page.drawCentredString(x, y, note.tab + (">" if note.release else ""))
    length = min(50, 4 + 20 * (note.end - note.start))
    page.rect(x - length / 2, y - 22, length, 2, stroke=0, fill=1)
    page.setFillColorRGB(0.18, 0.28, 0.35)
    page.setFont("Helvetica", 10)
    page.drawCentredString(x, y - 14, note.label)
