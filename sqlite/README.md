# SQLite format

`cookbook.sqlite` is a single SQLite 3 database of the whole cookbook, built with the Python standard library, so nothing needs installing to use it.

The `recipes` table:

```
id INTEGER PRIMARY KEY, file_path TEXT, category TEXT, subcategory TEXT, title TEXT,
servings TEXT, warning TEXT, ingredients TEXT, instructions TEXT, notes TEXT,
estimated_nutrition TEXT, alcohol_used TEXT, alcohol_version TEXT
```

`ingredients` and `instructions` are newline-separated text, one bullet or step per line.

Example queries:

```sql
SELECT title FROM recipes WHERE category = '04_Beef' ORDER BY title;
SELECT title, category FROM recipes WHERE ingredients LIKE '%gochujang%';
SELECT title, file_path FROM recipes WHERE title LIKE '%ramen%' ORDER BY title;
```

Open it with `sqlite3 sqlite/cookbook.sqlite`.
