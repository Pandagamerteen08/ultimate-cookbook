# YAML format

One `.yaml` file per recipe, one file per category, and `Ultimate-Cookbook-Complete.yaml` for the whole book.

A recipe uses the same fields as the JSON format: `file_path`, `file_name`, `category`, `subcategory`, `title`, `servings`, `warning`, `ingredients`, `instructions`, `notes`, `estimated_nutrition`, `alcohol_used`, `alcohol_version`. `ingredients` and `instructions` are lists of strings, one entry per bullet or step; the other fields are strings.

YAML is easier to read and diff than JSON when you are editing by hand. It parses with PyYAML:

```python
import yaml
recipes = yaml.safe_load(open("yaml/Ultimate-Cookbook-Complete.yaml", encoding="utf-8"))["recipes"]
print(len(recipes), recipes[0]["title"])
```
