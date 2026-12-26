"""Compare an original PDF with a suspect copy and report every sign of editing.

Usage: python tamper.py original.pdf suspect.pdf [output_folder]
Exit code: 0 = identical, 1 = edited (the text or the look changed),
2 = saved again with the same content (only dates, fonts or bytes differ). Difference images and any recovered
earlier versions are written to the output folder (default: tamper_out).
"""
import hashlib
import io
import re
import sys
from pathlib import Path

import fitz  # PyMuPDF
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps


def check_bytes(a, b):
    if hashlib.sha256(a).digest() == hashlib.sha256(b).digest():
        return []
    return [f"The files are not the same: {len(a):,} bytes against {len(b):,}"]


LABELS = {"creationDate": "Date made", "modDate": "Date last changed", "producer": "Saved with", "creator": "Made with"}


def readable(value):
    """PDF dates look like D:20260314100000Z."""
    m = re.match(r"D:(\d{4})(\d\d)(\d\d)(\d\d)(\d\d)", value or "")
    return "{}-{}-{} {}:{}".format(*m.groups()) if m else value or "empty"


def check_dates(orig, copy):
    out = []
    for key in sorted(set(orig.metadata) | set(copy.metadata)):
        a, b = orig.metadata.get(key), copy.metadata.get(key)
        if (a or "") != (b or ""):
            out.append(f"{LABELS.get(key, key.capitalize())}: {readable(a)} is now {readable(b)}")
    return out


def earlier_versions(data):
    """Many editors append their changes and leave the old file inside. Each version ends with %%EOF."""
    ends = [m.end() for m in re.finditer(rb"%%EOF\r?\n?", data)]
    found = []
    for end in ends[:-1]:
        try:  # some files carry a stray marker that is not a complete version
            with fitz.open(stream=data[:end], filetype="pdf") as doc:
                if len(doc) and not doc.is_repaired:
                    found.append(data[:end])
        except Exception:
            pass
    return found


def fonts(doc):
    return {f[3] for page in doc for f in page.get_fonts()}


def check_fonts(orig, copy):
    a, b = fonts(orig), fonts(copy)
    return ([f"New font {f}: some text was typed in later" for f in sorted(b - a)]
            + [f"Font {f} is gone" for f in sorted(a - b)])


def lines(doc):
    """{(page, height on the page): text}. Text at the same height reads as one line, so a price keeps its label."""
    out = {}
    for number, page in enumerate(doc, 1):
        spans = [s for b in page.get_text("dict")["blocks"] for line in b.get("lines", []) for s in line["spans"] if s["text"].strip()]
        for s in sorted(spans, key=lambda s: s["origin"][0]):
            out.setdefault((number, round(s["origin"][1])), []).append(s["text"].strip())
    return {key: " ".join(parts) for key, parts in out.items()}


def check_text(orig, copy):
    a, b, out = lines(orig), lines(copy), []
    for key in sorted(set(a) | set(b)):
        old, new = a.get(key), b.get(key)
        if old == new:
            continue
        if old and new:
            out.append(f'Page {key[0]}: "{old}" became "{new}"')
        elif old:
            out.append(f'Page {key[0]}: "{old}" was removed')
        else:
            out.append(f'Page {key[0]}: "{new}" was added')
    return out


DPI = 130


def picture(page):
    pix = page.get_pixmap(dpi=DPI)
    return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


def regions(mask, cell=10):
    """Boxes (left, top, right, bottom) around each group of changed pixels, from the top of the page down."""
    small = mask.reduce(cell).point(lambda v: 255 if v else 0).filter(ImageFilter.MaxFilter(3))
    width, height = small.size
    left = {i for i, v in enumerate(small.tobytes()) if v}
    boxes = []
    while left:
        todo, group = [left.pop()], []
        while todo:
            i = todo.pop()
            group.append(i)
            x = i % width
            near = [i - width, i + width] + [i - 1] * (x > 0) + [i + 1] * (x < width - 1)
            for n in near:
                if n in left:
                    left.remove(n)
                    todo.append(n)
        xs, ys = [i % width for i in group], [i // width for i in group]
        boxes.append((min(xs) * cell, min(ys) * cell, min((max(xs) + 1) * cell, mask.width), min((max(ys) + 1) * cell, mask.height)))
    return sorted(boxes, key=lambda b: (b[1], b[0]))


def check_look(orig, copy):
    """Returns (findings, {page number: PNG of the copy with the changes in red}, close-ups).

    A close-up is (page number, PNG of the spot in the original, PNG of the same spot in the copy).
    """
    out, images, closeups = [], {}, []
    if len(orig) != len(copy):
        out.append(f"{len(orig)} pages became {len(copy)}")
    for i in range(min(len(orig), len(copy))):
        a, b = picture(orig[i]), picture(copy[i])
        if a.size != b.size:
            out.append(f"Page {i + 1} changed size")
            continue
        mask = ImageChops.difference(a, b).convert("L").point(lambda v: 255 if v > 30 else 0)
        if not mask.getbbox():
            continue
        boxes = regions(mask)
        # new ink turns red and stays readable, everything else fades, and a red pencil line goes around each spot
        ink = ImageOps.colorize(b.convert("L"), (205, 0, 20), "white")
        marked = Image.composite(ink, Image.blend(b, Image.new("RGB", b.size, "white"), 0.4), mask.filter(ImageFilter.MaxFilter(3)))
        if len(boxes) <= 60:
            pencil = ImageDraw.Draw(marked)
            for x0, y0, x1, y1 in boxes:
                pencil.rounded_rectangle((x0 - 6, y0 - 4, x1 + 6, y1 + 4), radius=14, outline=(205, 0, 20), width=3)
        buf = io.BytesIO()
        marked.save(buf, "PNG")
        images[i + 1] = buf.getvalue()
        out.append(f"Page {i + 1} looks different in {len(boxes)} place{'s' * (len(boxes) > 1)}")
        for box in boxes[:max(0, 6 - len(closeups))]:
            x0, y0, x1, y1 = (v * 72 / DPI for v in box)
            side = max(14, (270 - (x1 - x0)) / 2)  # enough around it to see what the change belongs to
            closeups.append((i + 1, *(p.get_pixmap(dpi=220, clip=fitz.Rect(x0 - side, y0 - 10, x1 + side, y1 + 10) & p.rect).tobytes("png") for p in (orig[i], copy[i]))))
    return out, images, closeups


def compare(orig_bytes, copy_bytes):
    with fitz.open(stream=orig_bytes, filetype="pdf") as orig, fitz.open(stream=copy_bytes, filetype="pdf") as copy:
        # a version that is also in the original is that file's own history, not an edit
        inside_original = {hashlib.sha256(v).digest() for v in earlier_versions(orig_bytes)}
        old = [v for v in earlier_versions(copy_bytes) if hashlib.sha256(v).digest() not in inside_original]
        same = [v == orig_bytes for v in old]
        look, images, closeups = check_look(orig, copy)
        checks = {
            "Text": check_text(orig, copy),
            "Appearance": look,
            "Earlier versions": [f"Version {i} is still inside the copy ({len(v):,} bytes)"
                                 + (", identical to the original" if same[i - 1] else "") for i, v in enumerate(old, 1)],
            "Fonts": check_fonts(orig, copy),
            "Dates and details": check_dates(orig, copy),
            "File": check_bytes(orig_bytes, copy_bytes),
        }
    # a file that was only saved again gets new dates or bytes, but nothing a reader would see
    seen = bool(checks["Text"] or checks["Appearance"])
    return {"edited": any(checks.values()), "seen": seen, "checks": checks, "images": images, "closeups": closeups, "earlier": old}


def main(args):
    if len(args) not in (2, 3):
        sys.exit(__doc__)
    report = compare(Path(args[0]).read_bytes(), Path(args[1]).read_bytes())
    for name, findings in report["checks"].items():
        print(f"\n{name}")
        for f in findings or ["no change"]:
            print("  " + f)
    if report["images"] or report["earlier"]:
        out = Path(args[2] if len(args) == 3 else "tamper_out")
        out.mkdir(parents=True, exist_ok=True)
        for page, png in report["images"].items():
            (out / f"changes_page{page}.png").write_bytes(png)
        for i, data in enumerate(report["earlier"], 1):
            (out / f"earlier_version{i}.pdf").write_bytes(data)
        print(f"\nImages and recovered versions are in {out}")
    print("\nRESULT:", "edited" if report["seen"] else "saved again, same content" if report["edited"] else "no edits found")
    return 1 if report["seen"] else 2 if report["edited"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
