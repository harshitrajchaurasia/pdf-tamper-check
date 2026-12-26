# PDF tamper check

Compare an original PDF with a copy you are unsure about. It lists what was changed, marks the changes in red and, when the old version is still inside the file, gets it back.

**[Try it in your browser](https://harshitrajchaurasia.github.io/pdf-tamper-check/)**. The files stay on your computer.

![The report for an edited sample invoice](docs/preview.png)

## What it checks

| Check | What it finds |
|---|---|
| File | Whether the two files are identical, byte for byte |
| Dates and details | A changed date, title or program name |
| Earlier versions | Old versions many editors leave inside the file, which can be saved as separate PDFs |
| Fonts | Fonts that only exist in the copy, a common trace of typed-in text |
| Text | Every line that changed, with old and new wording |
| Appearance | Every spot that looks different, circled in red. This also catches edits to scanned pages |

## Use it

```
pip install -r requirements.txt
python tamper.py original.pdf suspect.pdf
```

Difference pictures and recovered versions go to `tamper_out`. The exit code is 0 for no edits and 1 for edited, so it fits into scripts.

From Python:

```python
from tamper import compare

report = compare(open("original.pdf", "rb").read(), open("suspect.pdf", "rb").read())
print(report["edited"], report["checks"]["Text"])
```

The web page runs the same `tamper.py` in the browser with Pyodide.

## Good to know

You need the original to compare with. A PDF that was printed and scanned again will differ everywhere, and one that was simply saved again by another program can show new dates or fonts without a real edit, so read the Text and Appearance results first.

## Tests

```
pip install pytest
python make_samples.py
python -m pytest
```

The sample invoice is made up. My code is MIT licensed. PyMuPDF, which it uses, is licensed under the AGPL.
