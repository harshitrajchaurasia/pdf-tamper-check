# PDF tamper check

Got an invoice, contract or certificate that looks off? Compare it with the original. It lists what was changed, circles the changes in red and, when the old version is still inside the file, gets it back.

**[Try it in your browser](https://pdf-tamper-check.saakura.dev/)**. The files stay on your computer: Python runs inside the browser tab.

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

## How it works

```mermaid
flowchart LR
  O[Original PDF] --> C
  S[Suspect copy] --> C
  C{six checks} --> B[File: same bytes?]
  C --> D[Dates and details]
  C --> E[Earlier versions<br/>left inside the copy]
  C --> F[Fonts only in the copy]
  C --> T[Text, line by line]
  C --> A[Appearance:<br/>pages drawn at 130 dpi<br/>and compared pixel by pixel]
  T & A --> V{Did a reader-visible<br/>part change?}
  V -- yes --> R1[Edited]
  V -- "no, only details" --> R2[Saved again,<br/>same content]
  V -- nothing differs --> R3[No edits found]
```

On the sample invoice (two changes: the total went from $1,940.00 to $7,940.00 and the account number from 0000 1111 to 0000 9999) it finds both in 0.4 seconds, circles 2 places, notices the new Times-Bold font and gets the untouched 3,643-byte original back out of the copy.

## What each kind of change leaves behind

I ran it on four versions of the sample:

| | Text | Appearance | Earlier versions | Fonts | Dates | File |
|---|---|---|---|---|---|---|
| Edited in a PDF editor | found | found | found | found | found | found |
| Edited, then saved as a fresh file | found | found | | found | found | found |
| Both are scans | | found (the same 2 places) | | | | found |
| Only saved again, not edited | | | | | | found |

No single check catches everything, which is why it runs six. The last row is why the verdict goes by Text and Appearance: a file that was only saved again is not identical, but it is not forged either, and it is reported as "saved again, same content".

## Use it

```
pip install -r requirements.txt
python tamper.py original.pdf suspect.pdf
```

Difference pictures and recovered versions go to `tamper_out`. The exit code fits into scripts: 0 identical, 1 edited (the text or the look changed), 2 saved again with the same content.

```
python tamper.py original.pdf received.pdf > report.txt
if [ $? -eq 1 ]; then echo "Edited: see report.txt"; fi
```

From Python:

```python
from tamper import compare

report = compare(open("original.pdf", "rb").read(), open("suspect.pdf", "rb").read())
print(report["seen"], report["checks"]["Text"])   # seen: the text or the look changed
```

The web page runs the same `tamper.py` in the browser with Pyodide.

## Limits

- You need the original to compare with. It does not judge a single file on its own.
- A PDF that was printed and scanned again, compared with the digital original, differs everywhere. Compare a scan with a scan.
- Pages are compared at the same position, so a page added or removed in the middle shifts everything after it.
- Files with a password are not read.

## Costs

Nothing to run: a static page, no server. The first check downloads Python (Pyodide), PyMuPDF and Pillow from a CDN, which took 7 seconds in my test; after that a comparison takes well under a second.

## Tests

```
pip install pytest
python make_samples.py
python -m pytest
```

The sample invoice is made up. My code is MIT licensed. PyMuPDF, which it uses, is licensed under the AGPL.
