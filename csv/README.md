# CSV format

One CSV per category (for example `csv/04_Beef.csv`), plus `Ultimate-Cookbook-Complete.csv` with every recipe in the book.

Each file has the same fourteen columns:

`file_path`, `file_name`, `category`, `subcategory`, `title`, `servings`, `warning`, `ingredients`, `instructions`, `notes`, `estimated_nutrition`, `alcohol_used`, `alcohol_version`, `raw_markdown`

Files are UTF-8 with a header row. Quoting follows RFC 4180: any field containing a comma, a double quote or a line break is quoted, and inner quotes are doubled. Columns like `notes` and `warning` are empty strings when a recipe has nothing to say there.

The canonical copy is `Cookbook_All_Recipes.csv` in the repository root. Edit that, then run `python3 build.py`; the files in this folder are regenerated from it.
