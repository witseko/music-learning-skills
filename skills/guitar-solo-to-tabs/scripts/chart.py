"""Write a six-line guitar chart with a separate column for each attack."""

from itertools import groupby
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas
from tabs import Note


def header(page: Canvas, values: list[str], capo: int) -> None:
    """Print tuning and technique marks on every sheet."""
    page.setFillColorRGB(0.08, 0.19, 0.25)
    page.setFont("Helvetica-Bold", 21)
    page.drawString(34, 798, "Guitar solo   /   TAB")
    page.setFont("Helvetica", 10)
    page.drawString(
        34,
        775,
        f"Tuning (6 to 1)    {'   '.join(values)}      /      Capo {capo}      /      Frets relative to capo",
    )
    page.drawString(
        34,
        756,
        r"h hammer-on     p pull-off     b bend     r release     / slide up     \ slide down     |     Times in seconds",
    )
    page.drawRightString(560, 25, f"Page {page.getPageNumber()}")


def staff(page: Canvas, index: int, top: int, attacks: list[list[Note]]) -> None:
    """Stack simultaneous notes and show the source position of each attack."""
    page.setFillColorRGB(0.08, 0.19, 0.25)
    page.setFont("Helvetica-Bold", 10)
    page.drawString(34, top, f"Phrase {index:02}")
    page.setStrokeColorRGB(0.68, 0.75, 0.77)
    for string in range(1, 7):
        y = top - 8 - string * 13
        page.drawString(37, y - 3, str(string))
        page.line(50, y, 559, y)
    for column, notes in enumerate(attacks):
        x = 101 + column * 53
        page.setFont("Helvetica", 8)
        page.setFillColorRGB(0.22, 0.32, 0.38)
        page.drawCentredString(x, top, f"{notes[0].start:.2f}")
        for note in notes:
            y = top - 8 - note.string * 13
            page.setFillColorRGB(1, 1, 1)
            page.rect(x - 17, y - 5, 34, 11, stroke=0, fill=1)
            page.setFillColorRGB(0.0, 0.35, 0.34)
            page.setFont("Helvetica-Bold", 10)
            page.drawCentredString(x, y - 3.5, note.tab)


def chart(phrases: list[list[Note]], values: list[str], capo: int, path: Path) -> None:
    """Wrap at nine attacks and repeat the phrase number on continuations."""
    with path.open("xb") as stream:
        page = Canvas(stream, pagesize=A4)
        page.setTitle("Guitar solo tabs")
        top = 0
        for index, phrase in enumerate(phrases, 1):
            attacks = [
                list(group) for _, group in groupby(phrase, key=lambda note: note.start)
            ]
            for start in range(0, len(attacks), 9):
                if top < 130:
                    if top:
                        page.showPage()
                    header(page, values, capo)
                    top = 720
                staff(page, index, top, attacks[start : start + 9])
                top -= 115
        page.save()
