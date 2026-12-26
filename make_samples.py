"""Make the sample invoice and an edited copy of it, used by the web page and the tests. Everything in them is made up."""
from pathlib import Path

import fitz

OUT = Path(__file__).parent / "docs"
ROWS = [("Website design", "1,200.00"), ("Hosting, 12 months", "240.00"), ("Support, 10 hours", "500.00")]


def original(path):
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((60, 90), "INVOICE", fontname="hebo", fontsize=30, color=(.1, .1, .3))
    for i, line in enumerate(["Bluebird Studio (sample company)", "Invoice number: 1042", "Date: 14 March 2026", "To: Maple Street Bakery"]):
        page.insert_text((60, 125 + i * 18), line, fontname="helv", fontsize=11)
    page.draw_line((60, 215), (535, 215), color=(.6, .6, .7))
    for i, (item, price) in enumerate(ROWS):
        y = 245 + i * 28
        page.insert_text((60, y), item, fontname="helv", fontsize=12)
        page.insert_text((460, y), "$" + price, fontname="helv", fontsize=12)
    page.draw_line((60, 325), (535, 325), color=(.6, .6, .7))
    page.insert_text((60, 352), "Total due", fontname="hebo", fontsize=14)
    page.insert_text((460, 352), "$1,940.00", fontname="hebo", fontsize=14)
    page.insert_text((60, 410), "Pay to account 0000 1111", fontname="helv", fontsize=11)
    doc.set_metadata({"title": "Invoice 1042", "producer": "Sample maker", "creationDate": "D:20260314100000Z", "modDate": "D:20260314100000Z"})
    doc.save(path, deflate=True)


def edited(source, path):
    """Change the total and the account number, then save the way many editors do: by appending."""
    path.write_bytes(source.read_bytes())
    doc = fitz.open(path)
    page = doc[0]
    for old, new, at, size, font in [("$1,940.00", "$7,940.00", (460, 352), 14, "tibo"), ("0000 1111", "0000 9999", None, 11, "helv")]:
        box = page.search_for(old)[0]
        page.add_redact_annot(box, fill=(1, 1, 1))
        page.apply_redactions()
        page.insert_text(at or (box.x0, 410), new, fontname=font, fontsize=size)
    doc.set_metadata({**doc.metadata, "modDate": "D:20260402181500Z"})
    doc.saveIncr()


if __name__ == "__main__":
    original(OUT / "sample-original.pdf")
    edited(OUT / "sample-original.pdf", OUT / "sample-edited.pdf")
