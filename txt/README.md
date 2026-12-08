# Plain text format

One `.txt` file per recipe, plus `Ultimate-Cookbook-Complete.txt` holding the whole book.

The text is wrapped at 80 columns, uses ASCII only (accents are folded, so `é` becomes `e`), and underlines headings with `====` and `----` rules. No Markdown syntax is left in the output: no `#`, no asterisks, no pipes.

This is the format to choose for printing, for piping into `grep` or `less`, and for older e-readers, phones and word processors that struggle with long lines or Unicode.

Category folders mirror the Markdown tree, so a recipe sits at the same relative path in both.

Files are UTF-8, LF line endings, and end with a newline.
