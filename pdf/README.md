# PDF format

`Ultimate-Cookbook-Complete.pdf` is the whole book in one print-ready file, and each category also gets its own PDF (for example `pdf/04_Beef.pdf`) for anyone who only wants one section.

PDFs are generated with fpdf2 on A4 pages, with a title page, a table of contents and page numbers.

Install the dependency once:

```
pip install fpdf2
```

Text is ASCII-folded, so accented characters lose their accents and typographic quotes become plain ones. That keeps the output identical in every PDF viewer without shipping a font file.

If fpdf2 is not installed, `build.py` skips this folder and says so rather than failing the rest of the build.
