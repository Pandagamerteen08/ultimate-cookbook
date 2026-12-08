# JSON format

One `.json` file per recipe, one file per category, and `Ultimate-Cookbook-Complete.json` for the whole book.

A recipe object uses these fields: `file_path`, `file_name`, `category`, `subcategory`, `title`, `servings`, `warning`, `ingredients`, `instructions`, `notes`, `estimated_nutrition`, `alcohol_used`, `alcohol_version`. `ingredients` and `instructions` are arrays of strings, one item per bullet or step; the rest are strings, empty when the recipe has no value.

The complete file is one object with a `recipes` array:

```python
import json
recipes = json.load(open("json/Ultimate-Cookbook-Complete.json", encoding="utf-8"))["recipes"]
print(len(recipes), recipes[0]["title"])
```
