#!/usr/bin/env python3
"""Build every download format of the Ultimate Cookbook.

`markdown/` is the authoring tree: one Markdown file per recipe, grouped into
category folders. Everything else is generated from it:

    Cookbook_All_Recipes.csv   canonical 14-column dataset (repo root)
    csv/                       per-recipe and per-category CSV
    json/                      per-recipe, per-category and complete JSON
    yaml/                      per-recipe, per-category and complete YAML
    txt/                       80-column ASCII plain text
    html/                      static site, no JavaScript
    epub/                      Ultimate-Cookbook.epub
    sqlite/                    cookbook.sqlite
    pdf/                       combined and per-category PDFs (needs fpdf2)

Usage:
    python3 build.py                 # everything
    python3 build.py --only txt,html # a subset
    python3 build.py --skip pdf      # everything except PDF
    python3 build.py --check         # report counts, write nothing

Only the PDF step needs a third-party package:  pip install fpdf2
"""

from __future__ import annotations

import argparse
import csv
import html
import json
import math
import os
import re
import shutil
import sqlite3
import sys
import textwrap
import unicodedata
import uuid
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MD = ROOT / "markdown"
CANON_CSV = ROOT / "Cookbook_All_Recipes.csv"
COMPLETE = "Ultimate-Cookbook-Complete"
BOOK_TITLE = "Ultimate Cookbook"
BOOK_SUBTITLE = "A big, organized collection of recipes in plain text"
FIELDS = [
    "file_path", "file_name", "category", "subcategory", "title", "servings",
    "warning", "ingredients", "instructions", "notes", "estimated_nutrition",
    "alcohol_used", "alcohol_version", "raw_markdown",
]
WIDTH = 80

CATEGORY_DESCRIPTIONS = {
    0: "Dry rubs, seasoned salts and spice mixes that keep in the cupboard and turn plain food into dinner.",
    1: "Sauces, dressings, compound butters and condiments, including the French mother sauces plus BBQ, Asian and Latin sauces.",
    2: "Everyday breakfasts: eggs, oats, pancakes, sausage, burritos and smoothie bowls.",
    3: "Chicken and turkey mains, from baked drumsticks to tetrazzini.",
    4: "Beef mains: braises, stir-fries, meatballs, goulash and stews.",
    5: "Pork chops, tenderloin, roasts and sausage dishes.",
    6: "General seafood: mussels, chowder, paella, fried fish and more.",
    7: "German, Austrian, Polish, Czech, Hungarian and Russian home cooking: schnitzel, pierogi, bigos and strudel.",
    8: "Soups, chowders and stews, from light broths to hearty bowls.",
    9: "Salads, from classic to hearty: chicken, tuna, pasta, slaws and more.",
    10: "Dips, bites and party snacks.",
    11: "Classic desserts: puddings, cheesecakes, crisps and more.",
    12: "Non-alcoholic drinks: shakes, teas, lemonades, smoothies and hot drinks.",
    13: "Salmon recipes: seared, baked, stuffed, glazed and in bowls.",
    14: "Tilapia recipes: pan-seared, baked, curried and in tacos.",
    15: "Shrimp recipes: skillets, grilled, fried, pasta and rice dishes.",
    16: "Lobster recipes: tails, rolls, bisque, mac and cheese and more.",
    17: "Steak recipes: ribeye, filet, strip, tomahawk and pan sauces.",
    18: "Restaurant-style chicken dishes: piccata, cordon bleu, coq au vin and more.",
    19: "Doughs, stocks and staples made from scratch.",
    20: "Pasta, baked pasta, risotto and other Italian mains.",
    21: "Tacos, enchiladas, tamales and other Mexican dishes.",
    22: "Indian curries, breads and sides.",
    23: "Thai, Vietnamese and other Southeast Asian dishes.",
    24: "Breads, rolls, muffins and other baked goods.",
    25: "Casseroles and one-pot meals.",
    26: "Grilled and smoked mains, from brisket to burgers.",
    27: "Slow cooker and pressure cooker recipes.",
    28: "Sandwiches, subs, paninis and wraps.",
    29: "Pizzas, calzones, stromboli and flatbreads.",
    30: "Korean stews, barbecue, rice dishes and pancakes.",
    31: "Japanese rice bowls, cutlets, noodles and soups.",
    32: "Greek and Mediterranean mains, mezze and salads.",
    33: "Louisiana classics: gumbo, etouffee, po' boys and sweets.",
    34: "Southern comfort food: fried chicken, grits, pies and sides.",
    35: "Air fryer snacks, sides and mains.",
    36: "Brunch dishes: French toast, eggs Benedict, quiche and pancakes.",
    37: "Cheap, pantry-staples meals built from beans, rice, pasta, eggs and potatoes.",
    38: "Holiday mains, sides and sweets.",
    39: "Complete one-tray dinners roasted at high heat: protein, vegetable and seasoning.",
    40: "Chinese takeout classics and home-style dishes.",
    41: "Cookies, bars and candies.",
    42: "Layer cakes, sheet cakes and pies.",
    43: "Ice cream, sorbet, popsicles and other frozen desserts.",
    44: "Caribbean and Latin American dishes: jerk chicken, ropa vieja, pernil, arepas and more.",
    45: "Rice, quinoa, farro, barley and noodle bowls with a protein, vegetables and a dressing.",
    46: "Potstickers, gyoza, wontons, buns, pierogi and other filled dumplings.",
    47: "Quick pickles, kraut-style ferments, jams, chutneys and hot sauces.",
    48: "One-skillet dinners cooked in cast iron, from seared meat to skillet pasta.",
    49: "Pilafs, biryanis, jollof-style rice and seasoned rice sides.",
    50: "Recipes that use alcohol. Every file here is flagged CONTAINS ALCOHOL and links to its alcohol-free twin.",
    51: "Substantial meat-free mains: bakes, burgers, curries and pies.",
    52: "Fully vegan cooking with no meat, fish, dairy, eggs or honey.",
    53: "Ramen, pho, udon, soba, laksa and other noodle soups.",
    54: "Home smoking and curing: smoked fish and meat, jerky, cures and smoked salt.",
    55: "Batch-cook and freezer meals with portions, storage times and reheat instructions.",
}


# --------------------------------------------------------------------------
# parsing
# --------------------------------------------------------------------------

def ascii_fold(s: str) -> str:
    """Fold text to plain ASCII for the TXT and PDF outputs."""
    table = {
        "\u2018": "'", "\u2019": "'", "\u201a": "'", "\u201b": "'",
        "\u201c": '"', "\u201d": '"', "\u201e": '"',
        "\u2013": "-", "\u2014": "-", "\u2212": "-",
        "\u2026": "...", "\u00d7": "x", "\u00b0": " degrees",
        "\u00bd": "1/2", "\u00bc": "1/4", "\u00be": "3/4",
        "\u2153": "1/3", "\u2154": "2/3", "\u215b": "1/8",
        "\u00a0": " ", "\u2192": "->", "\u2022": "-",
    }
    for bad, good in table.items():
        s = s.replace(bad, good)
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return s.encode("ascii", "ignore").decode("ascii")


def norm_title(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", s.lower())).strip()


def anchor(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def pretty(folder: str) -> str:
    return re.sub(r"^\d+_", "", folder).replace("_", " ")


def folder_number(folder: str) -> int:
    m = re.match(r"^(\d+)", folder)
    return int(m.group(1)) if m else 999


def parse_recipe(path: Path) -> dict:
    rel = path.relative_to(MD)
    raw = path.read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n")
    title = ""
    warning = ""
    servings = ""
    sections: dict[str, list[str]] = {}
    current = None
    for line in raw.split("\n"):
        stripped = line.strip()
        if not title and stripped.startswith("# ") and not stripped.startswith("## "):
            title = stripped[2:].strip()
            continue
        if stripped.startswith(">"):
            body = stripped.lstrip(">").strip()
            if "WARNING" in body.upper():
                body = re.sub(r"^\**\s*WARNING:\s*", "", body, flags=re.I)
                warning = body.strip("* ").strip()
            continue
        if stripped.lower().startswith("**servings:**"):
            servings = stripped.split(":**", 1)[-1].strip()
            continue
        if stripped.startswith("## "):
            current = stripped[3:].strip().lower()
            sections.setdefault(current, [])
            continue
        if current:
            sections[current].append(line)

    def bullets(key):
        return [l.strip()[2:].strip() for l in sections.get(key, []) if l.strip().startswith("- ")]

    def numbered(key):
        return [l.strip() for l in sections.get(key, []) if re.match(r"^\d+\.\s", l.strip())]

    def prose(key):
        text = "\n".join(sections.get(key, []))
        return re.sub(r"\n{2,}", "\n\n", text).strip()

    parts = rel.parts
    subcategory = pretty(parts[1]) if len(parts) > 2 else ""
    ingr = bullets("ingredients")
    steps = numbered("instructions")
    return {
        "file_path": rel.as_posix(),
        "file_name": rel.name,
        "category": pretty(parts[0]),
        "subcategory": subcategory,
        "folder": parts[0],
        "number": folder_number(parts[0]),
        "title": title,
        "servings": servings,
        "warning": warning,
        "ingredients": " ".join("- " + i for i in ingr),
        "instructions": " ".join(steps),
        "notes": prose("notes"),
        "estimated_nutrition": prose("estimated nutrition (per serving)"),
        "alcohol_used": " ".join("- " + a for a in bullets("alcohol used")),
        "alcohol_version": prose("alcohol version"),
        "raw_markdown": raw + "\n",
        "_ingredients": ingr,
        "_steps": steps,
        "_alcohol_used": bullets("alcohol used"),
    }


def load_recipes() -> list[dict]:
    skip = {"README.md", f"{COMPLETE}.md"}
    recipes = [parse_recipe(p) for p in sorted(MD.rglob("*.md")) if p.name not in skip]
    recipes.sort(key=lambda r: (r["number"], r["file_path"]))
    if not recipes:
        sys.exit("No recipes found under markdown/ — run this from the repo root.")
    return recipes


def group(recipes):
    """[(folder, [recipes])] in folder-number order."""
    out: list[tuple[str, list[dict]]] = []
    for r in recipes:
        if out and out[-1][0] == r["folder"]:
            out[-1][1].append(r)
        else:
            out.append((r["folder"], [r]))
    return out


def row(r: dict) -> dict:
    return {k: r[k] for k in FIELDS}


def clean_out(out: Path) -> None:
    """Remove previously generated files so renamed recipes leave no orphans."""
    out.mkdir(parents=True, exist_ok=True)
    for child in out.iterdir():
        if child.name == "README.md":
            continue
        if child.is_dir():
            shutil.rmtree(child)
        else:
            child.unlink()


# --------------------------------------------------------------------------
# CSV
# --------------------------------------------------------------------------

def write_csv_file(path: Path, recipes: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        for r in recipes:
            w.writerow(row(r))


def build_md(recipes):
    """Write the one-file Markdown edition beside the per-recipe source files."""
    lines = [f"# {BOOK_TITLE}", "",
             f"{len(recipes)} recipes in {len(group(recipes))} categories. "
             "One section per category; each recipe is also its own file in this folder.", "",
             "## Contents", ""]
    for folder, items in group(recipes):
        lines.append(f"### {items[0]['category']} ({len(items)})")
        lines.append("")
        lines += [f"- [{r['title']}](#{anchor(r['title'])})" for r in items]
        lines.append("")
    lines += ["---", ""]
    for folder, items in group(recipes):
        for r in items:
            lines += [r["raw_markdown"].rstrip(), "", "---", ""]
    path = ROOT / "markdown" / f"{COMPLETE}.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path.stat().st_size


def build_csv(recipes):
    write_csv_file(CANON_CSV, recipes)
    out = ROOT / "csv"
    clean_out(out)
    for folder, items in group(recipes):
        out.joinpath(folder).mkdir(parents=True, exist_ok=True)
        write_csv_file(out / folder / f"{folder}.csv", items)
        for r in items:
            write_csv_file(out / r["file_path"].replace(".md", ".csv"), [r])
    write_csv_file(out / f"{COMPLETE}.csv", recipes)
    return len(recipes) * 2 + len(group(recipes)) + 1


# --------------------------------------------------------------------------
# JSON / YAML
# --------------------------------------------------------------------------

def recipe_obj(r: dict) -> dict:
    return {k: r[k] for k in FIELDS if k != "raw_markdown"} | {"ingredients": r["_ingredients"],
                                                               "instructions": r["_steps"]}


def build_json(recipes):
    out = ROOT / "json"
    clean_out(out)
    count = 0
    def dump(path: Path, obj):
        nonlocal count
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        count += 1

    for folder, items in group(recipes):
        cat = {"category": items[0]["category"], "folder": folder,
               "description": CATEGORY_DESCRIPTIONS.get(items[0]["number"], ""),
               "count": len(items), "recipes": [recipe_obj(r) for r in items]}
        dump(out / folder / f"{folder}.json", cat)
        for r in items:
            dump(out / r["file_path"].replace(".md", ".json"), recipe_obj(r))
    dump(out / f"{COMPLETE}.json", {
        "title": BOOK_TITLE, "count": len(recipes), "fields": FIELDS,
        "categories": [{"category": items[0]["category"], "folder": folder, "count": len(items),
                        "recipes": [recipe_obj(r) for r in items]} for folder, items in group(recipes)],
    })
    return count


def yaml_scalar(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if v is None:
        return "null"
    if isinstance(v, (int, float)):
        return str(v)
    return json.dumps(str(v), ensure_ascii=False)


def yaml_dump(obj, indent: int = 0) -> list[str]:
    pad = "  " * indent
    lines: list[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, (dict, list)) and v:
                lines.append(f"{pad}{k}:")
                lines.extend(yaml_dump(v, indent + 1))
            elif isinstance(v, list):
                lines.append(f"{pad}{k}: []")
            elif isinstance(v, dict):
                lines.append(f"{pad}{k}: {{}}")
            else:
                lines.append(f"{pad}{k}: {yaml_scalar(v)}")
    elif isinstance(obj, list):
        for item in obj:
            if isinstance(item, dict):
                inner = yaml_dump(item, indent + 1)
                first = inner[0].lstrip()
                lines.append(f"{pad}- {first}")
                lines.extend(inner[1:])
            else:
                lines.append(f"{pad}- {yaml_scalar(item)}")
    return lines


def build_yaml(recipes):
    out = ROOT / "yaml"
    clean_out(out)
    count = 0
    def dump(path: Path, obj):
        nonlocal count
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(yaml_dump(obj)) + "\n", encoding="utf-8")
        count += 1

    for folder, items in group(recipes):
        cat = {"category": items[0]["category"], "folder": folder,
               "description": CATEGORY_DESCRIPTIONS.get(items[0]["number"], ""),
               "count": len(items), "recipes": [recipe_obj(r) for r in items]}
        dump(out / folder / f"{folder}.yaml", cat)
        for r in items:
            dump(out / r["file_path"].replace(".md", ".yaml"), recipe_obj(r))
    dump(out / f"{COMPLETE}.yaml", {
        "title": BOOK_TITLE, "count": len(recipes),
        "categories": [{"category": items[0]["category"], "folder": folder, "count": len(items),
                        "recipes": [recipe_obj(r) for r in items]} for folder, items in group(recipes)],
    })
    return count


# --------------------------------------------------------------------------
# TXT
# --------------------------------------------------------------------------

def txt_recipe(r: dict) -> str:
    def rule(ch="="):
        return ch * WIDTH

    out = [rule("="), ascii_fold(r["title"]), rule("="), ""]
    where = r["category"] + (f" > {r['subcategory']}" if r["subcategory"] else "")
    out.append(f"Category: {ascii_fold(where)}")
    if r["servings"]:
        out.append(f"Servings: {ascii_fold(r['servings'])}")
    out.append("")

    if r["warning"]:
        out.append(textwrap.fill("WARNING: " + ascii_fold(r["warning"]), WIDTH))
        out.append("")

    def section(name, body):
        out.extend([name, rule("-"), ""])
        out.append(body.rstrip())
        out.append("")

    if r["_alcohol_used"]:
        items = []
        for item in r["_alcohol_used"]:
            items.append(textwrap.fill(ascii_fold(item), WIDTH, initial_indent="  - ",
                                       subsequent_indent="    "))
        section("ALCOHOL USED", "\n".join(items))
    if r["alcohol_version"]:
        out.extend([textwrap.fill(ascii_fold(r["alcohol_version"]), WIDTH), ""])

    if r["_ingredients"]:
        body = "\n".join(textwrap.fill(ascii_fold(i), WIDTH, initial_indent="  - ",
                                       subsequent_indent="    ") for i in r["_ingredients"])
        section("INGREDIENTS", body)

    if r["_steps"]:
        chunks = []
        for i, step in enumerate(r["_steps"], 1):
            text = re.sub(r"^\d+\.\s*", "", step)
            pad = " " * (5 + len(str(i)))
            chunks.append(textwrap.fill(ascii_fold(text), WIDTH, initial_indent=f"  {i}. ",
                                        subsequent_indent=" " * (5 + len(str(i)) - 1)))
        section("INSTRUCTIONS", "\n\n".join(chunks))

    if r["notes"]:
        body = "\n\n".join(textwrap.fill(ascii_fold(p), WIDTH) for p in r["notes"].split("\n\n"))
        section("NOTES", body)

    if r["estimated_nutrition"]:
        body = "\n".join(textwrap.fill(ascii_fold(l), WIDTH) for l in r["estimated_nutrition"].split("\n"))
        section("ESTIMATED NUTRITION", body)

    return "\n".join(out).rstrip() + "\n"


def build_txt(recipes):
    out = ROOT / "txt"
    clean_out(out)
    count = 0
    for folder, items in group(recipes):
        for r in items:
            p = out / r["file_path"].replace(".md", ".txt")
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(txt_recipe(r), encoding="utf-8")
            count += 1
        parts = [txt_recipe(r) for r in items]
        header = "\n".join(["=" * WIDTH, ascii_fold(items[0]["category"]).upper(), "=" * WIDTH, "",
                            textwrap.fill(ascii_fold(CATEGORY_DESCRIPTIONS.get(items[0]["number"], "")), WIDTH),
                            "", f"{len(items)} recipes", ""])
        p = out / folder / f"{folder}.txt"
        p.write_text(header + "\n" + ("\n" + "-" * WIDTH + "\n\n").join(parts), encoding="utf-8")
        count += 1

    lines = ["=" * WIDTH, ascii_fold(BOOK_TITLE).upper(), "=" * WIDTH, "",
             textwrap.fill(ascii_fold(BOOK_SUBTITLE), WIDTH), "",
             f"{len(recipes)} recipes in {len(group(recipes))} categories", "",
             "CONTENTS", "-" * WIDTH, ""]
    for folder, items in group(recipes):
        lines.append(f"{ascii_fold(items[0]['category'])} ({len(items)})")
        for r in items:
            lines.append("    " + ascii_fold(r["title"]))
        lines.append("")
    body = []
    for folder, items in group(recipes):
        body.append("=" * WIDTH)
        body.append(ascii_fold(items[0]["category"]).upper())
        body.append("=" * WIDTH)
        body.append("")
        body.extend(txt_recipe(r) for r in items)
    (out / f"{COMPLETE}.txt").write_text("\n".join(lines) + "\n" + "\n".join(body), encoding="utf-8")
    return count + 1


# --------------------------------------------------------------------------
# HTML
# --------------------------------------------------------------------------

CSS = """
:root { color-scheme: light; }
* { box-sizing: border-box; }
body { margin: 0; font: 17px/1.6 Georgia, "Iowan Old Style", serif; color: #23201c; background: #fbf8f3; }
header, main, footer { max-width: 46rem; margin: 0 auto; padding: 0 1.25rem; }
header { padding-top: 2rem; }
a { color: #8a3b12; }
a:hover { color: #b8500f; }
h1, h2, h3 { font-family: "Trebuchet MS", "Segoe UI", sans-serif; line-height: 1.2; }
h1 { font-size: 2rem; margin: 1.5rem 0 .5rem; }
h2 { font-size: 1.25rem; margin: 2rem 0 .5rem; border-bottom: 2px solid #e7ddcd; padding-bottom: .3rem; }
.crumb { font: .85rem/1.5 "Trebuchet MS", sans-serif; color: #6d6357; }
.meta { color: #6d6357; font-size: .95rem; margin: .25rem 0 1.5rem; }
.warn { background: #fdecec; border-left: 5px solid #b3261e; padding: .75rem 1rem; margin: 1rem 0; font-weight: 600; }
.card { background: #fff; border: 1px solid #e7ddcd; border-radius: 8px; padding: 1rem 1.25rem; margin: 0 0 1rem; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(15rem, 1fr)); gap: 1rem; }
.grid ul { margin: .5rem 0 0; padding-left: 1.1rem; }
.grid li { margin: .2rem 0; }
ul.ingredients li, ol.steps li { margin: .4rem 0; }
ol.steps { padding-left: 1.4rem; }
.nutrition { background: #f2ece1; padding: .75rem 1rem; border-radius: 6px; font-size: .95rem; }
.pager { display: flex; justify-content: space-between; gap: 1rem; margin: 2.5rem 0 1rem; font: .9rem "Trebuchet MS", sans-serif; }
footer { padding: 2rem 1.25rem 3rem; color: #6d6357; font-size: .85rem; }
@media print {
  body { background: #fff; font-size: 12pt; }
  header, .pager, footer, .crumb { display: none; }
  a { color: #000; text-decoration: none; }
  main { max-width: none; }
  h2 { page-break-after: avoid; }
  ol.steps li, ul.ingredients li { page-break-inside: avoid; }
}
""".strip()


def html_page(title: str, body: str, depth: int, subtitle: str = "") -> str:
    rel = "../" * depth
    sub = f"<p class='meta'>{html.escape(subtitle)}</p>" if subtitle else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<link rel="stylesheet" href="{rel}style.css">
</head>
<body>
<header><p class="crumb"><a href="{rel}index.html">Ultimate Cookbook</a></p>
<h1>{html.escape(title)}</h1>
{sub}</header>
<main>
{body}
</main>
<footer>Ultimate Cookbook &middot; generated from the Markdown source &middot; no JavaScript</footer>
</body>
</html>
"""


def recipe_body(r: dict) -> str:
    out = []
    if r["warning"]:
        out.append(f"<p class=\"warn\">CONTAINS ALCOHOL &mdash; {html.escape(r['warning'])}</p>")
    if r["servings"]:
        out.append(f"<p class=\"meta\">Servings: {html.escape(r['servings'])}</p>")
    if r["_alcohol_used"]:
        out.append("<h2>Alcohol Used</h2><ul class=\"ingredients\">")
        out += [f"<li>{html.escape(a)}</li>" for a in r["_alcohol_used"]]
        out.append("</ul>")
    if r["alcohol_version"]:
        out.append(f"<p>{html.escape(r['alcohol_version'])}</p>")
    out.append("<h2>Ingredients</h2><ul class=\"ingredients\">")
    out += [f"<li>{html.escape(i)}</li>" for i in r["_ingredients"]]
    out.append("</ul><h2>Instructions</h2><ol class=\"steps\">")
    out += [f"<li>{html.escape(re.sub(r'^\\d+\\.\\s*', '', s))}</li>" for s in r["_steps"]]
    out.append("</ol>")
    if r["notes"]:
        out.append("<h2>Notes</h2>")
        out += [f"<p>{html.escape(p)}</p>" for p in r["notes"].split("\n\n") if p.strip()]
    if r["estimated_nutrition"]:
        out.append("<h2>Estimated Nutrition</h2>")
        out.append(f"<p class=\"nutrition\">{html.escape(r['estimated_nutrition'])}</p>")
    return "\n".join(out)


def build_html(recipes):
    out = ROOT / "html"
    clean_out(out)
    (out / "style.css").write_text(CSS + "\n", encoding="utf-8")
    count = 1

    for folder, items in group(recipes):
        # recipe pages
        for idx, r in enumerate(items):
            depth = len(Path(r["file_path"]).parts) - 1
            cur = Path(r["file_path"])

            def link_to(other, cur=cur):
                target = Path(other["file_path"]).with_suffix(".html")
                return Path(os.path.relpath(target, cur.parent)).as_posix()

            nav = ["<div class=\"pager\">"]
            prev = items[idx - 1] if idx > 0 else None
            nxt = items[idx + 1] if idx + 1 < len(items) else None
            rel = "../" * depth
            nav.append(f"<a href=\"{link_to(prev)}\">&larr; {html.escape(prev['title'])}</a>" if prev else "<span></span>")
            nav.append(f"<a href=\"{link_to(nxt)}\">{html.escape(nxt['title'])} &rarr;</a>" if nxt else "<span></span>")
            nav.append("</div>")
            body = "\n".join([
                f"<p class=\"crumb\"><a href=\"{rel}index.html\">Home</a> &rsaquo; "
                f"<a href=\"{rel}{folder}/index.html\">{html.escape(items[0]['category'])}</a>"
                + (f" &rsaquo; {html.escape(r['subcategory'])}" if r["subcategory"] else "") + "</p>",
                recipe_body(r),
                *nav,
            ])
            p = out / Path(r["file_path"]).with_suffix(".html")
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(html_page(r["title"], body, depth), encoding="utf-8")
            count += 1

        # category page
        chunks = [f"<p class=\"meta\">{len(items)} recipes</p>",
                  f"<p>{html.escape(CATEGORY_DESCRIPTIONS.get(items[0]['number'], ''))}</p>"]
        subs: dict[str, list[dict]] = {}
        for r in items:
            subs.setdefault(r["subcategory"], []).append(r)
        for sub, subitems in subs.items():
            if sub:
                chunks.append(f"<h2>{html.escape(sub)}</h2>")
            chunks.append("<div class=\"card\"><ul>")
            for r in subitems:
                link = Path(r["file_path"]).relative_to(folder).with_suffix(".html").as_posix()
                chunks.append(f"<li><a href=\"{link}\">{html.escape(r['title'])}</a>"
                              + (f" <span class=\"meta\">&middot; {html.escape(r['servings'])}</span>" if r["servings"] else "")
                              + "</li>")
            chunks.append("</ul></div>")
        (out / folder).mkdir(parents=True, exist_ok=True)
        (out / folder / "index.html").write_text(
            html_page(items[0]["category"], "\n".join(chunks), 1,
                      f"{len(items)} recipes"), encoding="utf-8")
        count += 1

    # index
    cards = []
    for folder, items in group(recipes):
        cards.append(
            f"<div class=\"card\"><h3><a href=\"{folder}/index.html\">{html.escape(items[0]['category'])}</a></h3>"
            f"<p class=\"meta\">{len(items)} recipes</p>"
            f"<p>{html.escape(CATEGORY_DESCRIPTIONS.get(items[0]['number'], ''))}</p></div>")
    body = "\n".join([
        f"<p class=\"meta\">{len(recipes)} recipes in {len(group(recipes))} categories. "
        f"Static pages, no JavaScript: open any recipe from the list below or print from your browser.</p>",
        "<p>Also available in this repository: <strong>Markdown</strong> (<code>markdown/</code>), "
        "<strong>plain text</strong> (<code>txt/</code>), <strong>CSV</strong> (<code>csv/</code>), "
        "<strong>JSON</strong> (<code>json/</code>), <strong>YAML</strong> (<code>yaml/</code>), "
        "<strong>EPUB</strong> (<code>epub/</code>), <strong>PDF</strong> (<code>pdf/</code>) and "
        "<strong>SQLite</strong> (<code>sqlite/</code>).</p>",
        "<div class=\"grid\">", *cards, "</div>",
    ])
    (out / "index.html").write_text(html_page(BOOK_TITLE, body, 0, BOOK_SUBTITLE), encoding="utf-8")
    return count + 1


# --------------------------------------------------------------------------
# SQLite
# --------------------------------------------------------------------------

def build_sqlite(recipes):
    path = ROOT / "sqlite" / "cookbook.sqlite"
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    con = sqlite3.connect(path)
    con.execute("""
        CREATE TABLE recipes (
            id INTEGER PRIMARY KEY,
            file_path TEXT NOT NULL UNIQUE,
            file_name TEXT NOT NULL,
            folder TEXT NOT NULL,
            folder_no INTEGER NOT NULL,
            category TEXT NOT NULL,
            subcategory TEXT NOT NULL,
            title TEXT NOT NULL,
            servings TEXT NOT NULL,
            warning TEXT NOT NULL,
            ingredients TEXT NOT NULL,
            instructions TEXT NOT NULL,
            notes TEXT NOT NULL,
            estimated_nutrition TEXT NOT NULL,
            alcohol_used TEXT NOT NULL,
            alcohol_version TEXT NOT NULL,
            raw_markdown TEXT NOT NULL
        )""")
    con.executemany(
        "INSERT INTO recipes (file_path, file_name, folder, folder_no, category, subcategory, title,"
        " servings, warning, ingredients, instructions, notes, estimated_nutrition, alcohol_used,"
        " alcohol_version, raw_markdown) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        [(r["file_path"], r["file_name"], r["folder"], r["number"], r["category"], r["subcategory"],
          r["title"], r["servings"], r["warning"], r["ingredients"], r["instructions"], r["notes"],
          r["estimated_nutrition"], r["alcohol_used"], r["alcohol_version"], r["raw_markdown"])
         for r in recipes])
    con.execute("CREATE INDEX idx_recipes_category ON recipes(category)")
    con.execute("CREATE INDEX idx_recipes_title ON recipes(title)")
    try:
        con.execute("CREATE VIRTUAL TABLE recipes_fts USING fts5(title, ingredients, instructions,"
                    " content='recipes', content_rowid='id')")
        con.execute("INSERT INTO recipes_fts(rowid, title, ingredients, instructions)"
                    " SELECT id, title, ingredients, instructions FROM recipes")
    except sqlite3.OperationalError:
        pass
    con.commit()
    con.close()
    return path.stat().st_size


# --------------------------------------------------------------------------
# EPUB
# --------------------------------------------------------------------------

def xhtml(title: str, body: str, rel: str = "nav.xhtml") -> str:
    up = "../" * (len(Path(rel).parts) - 1)
    return f"""<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="en" lang="en">
<head><meta charset="utf-8"/><title>{html.escape(title)}</title>
<link rel="stylesheet" type="text/css" href="{up}style.css"/></head>
<body>
{body}
</body>
</html>
"""


def build_epub(recipes):
    out = ROOT / "epub"
    clean_out(out)
    path = out / "Ultimate-Cookbook.epub"
    book_id = "urn:uuid:" + str(uuid.uuid5(uuid.NAMESPACE_URL, f"{BOOK_TITLE}:{len(recipes)}"))
    files: list[tuple[str, str]] = []
    nav_items = []

    for folder, items in group(recipes):
        cat_file = f"text/{folder}.xhtml"
        body = [f"<h1>{html.escape(items[0]['category'])}</h1>",
                f"<p>{html.escape(CATEGORY_DESCRIPTIONS.get(items[0]['number'], ''))}</p>", "<ul>"]
        for r in items:
            body.append(f"<li><a href=\"{Path(r['file_path']).with_suffix('.xhtml').as_posix()}\">"
                        f"{html.escape(r['title'])}</a></li>")
        body.append("</ul>")
        files.append((cat_file, xhtml(items[0]["category"], "\n".join(body), cat_file)))
        nav_items.append((items[0]["category"], cat_file, [
            (r["title"], f"text/{Path(r['file_path']).with_suffix('.xhtml').as_posix()}", []) for r in items]))

        for r in items:
            rel = "text/" + Path(r["file_path"]).with_suffix(".xhtml").as_posix()
            parts = [f"<h1>{html.escape(r['title'])}</h1>"]
            if r["warning"]:
                parts.append(f"<p class=\"warn\">CONTAINS ALCOHOL &#8212; {html.escape(r['warning'])}</p>")
            if r["servings"]:
                parts.append(f"<p class=\"meta\">Servings: {html.escape(r['servings'])}</p>")
            if r["_alcohol_used"]:
                parts.append("<h2>Alcohol Used</h2><ul>")
                parts += [f"<li>{html.escape(a)}</li>" for a in r["_alcohol_used"]]
                parts.append("</ul>")
            parts.append("<h2>Ingredients</h2><ul>")
            parts += [f"<li>{html.escape(i)}</li>" for i in r["_ingredients"]]
            parts.append("</ul><h2>Instructions</h2><ol>")
            parts += [f"<li>{html.escape(re.sub(r'^\\d+\\.\\s*', '', s))}</li>" for s in r["_steps"]]
            parts.append("</ol>")
            if r["notes"]:
                parts.append("<h2>Notes</h2>")
                parts += [f"<p>{html.escape(p)}</p>" for p in r["notes"].split("\n\n") if p.strip()]
            if r["estimated_nutrition"]:
                parts.append(f"<h2>Estimated Nutrition</h2><p>{html.escape(r['estimated_nutrition'])}</p>")
            files.append((rel, xhtml(r["title"], "\n".join(parts), rel)))

    nav = ["<nav epub:type=\"toc\" id=\"toc\"><h1>Contents</h1><ol>"]
    for name, href, children in nav_items:
        nav.append(f"<li><a href=\"{href}\">{html.escape(name)}</a><ol>")
        nav += [f"<li><a href=\"{h}\">{html.escape(t)}</a></li>" for t, h, _ in children]
        nav.append("</ol></li>")
    nav.append("</ol></nav>")
    files.insert(0, ("nav.xhtml", xhtml("Contents", "\n".join(nav))))

    ncx = ["<?xml version=\"1.0\" encoding=\"utf-8\"?>",
           "<ncx xmlns=\"http://www.daisy.org/z3986/2005/ncx/\" version=\"2005-1\">",
           f"<head><meta name=\"dtb:uid\" content=\"{book_id}\"/></head>",
           f"<docTitle><text>{html.escape(BOOK_TITLE)}</text></docTitle>",
           "<navMap>"]
    order = 1
    for name, href, children in nav_items:
        ncx.append(f"<navPoint id=\"n{order}\" playOrder=\"{order}\"><navLabel><text>{html.escape(name)}</text>"
                   f"</navLabel><content src=\"{href}\"/>")
        order += 1
        for t, h, _ in children:
            ncx.append(f"<navPoint id=\"n{order}\" playOrder=\"{order}\"><navLabel><text>{html.escape(t)}</text>"
                       f"</navLabel><content src=\"{h}\"/></navPoint>")
            order += 1
        ncx.append("</navPoint>")
    ncx.append("</navMap></ncx>")

    manifest = [f'<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
                f'<item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>',
                f'<item id="css" href="style.css" media-type="text/css"/>']
    spine = []
    for i, (rel, _) in enumerate(files):
        manifest.append(f'<item id="f{i}" href="{rel}" media-type="application/xhtml+xml"/>')
        spine.append(f'<itemref idref="f{i}"/>')
    opf = f"""<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="bookid">
<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
<dc:identifier id="bookid">{book_id}</dc:identifier>
<dc:title>{html.escape(BOOK_TITLE)}</dc:title>
<dc:language>en</dc:language>
<dc:creator>Ultimate Cookbook</dc:creator>
<dc:description>{html.escape(BOOK_SUBTITLE)}</dc:description>
<meta property="dcterms:modified">2026-12-08T00:00:00Z</meta>
</metadata>
<manifest>
{chr(10).join(manifest)}
</manifest>
<spine toc="ncx">
{chr(10).join(spine)}
</spine>
</package>
"""
    container = """<?xml version="1.0" encoding="utf-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles>
</container>
"""
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        z.writestr("META-INF/container.xml", container, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/content.opf", opf, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/toc.ncx", "\n".join(ncx), compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/style.css", CSS.replace(":root", "html"), compress_type=zipfile.ZIP_DEFLATED)
        for rel, content in files:
            z.writestr("OEBPS/" + rel, content, compress_type=zipfile.ZIP_DEFLATED)
    return path.stat().st_size


# --------------------------------------------------------------------------
# PDF (optional, fpdf2)
# --------------------------------------------------------------------------

def pdf_text(recipes, title, path: Path, with_toc: bool = False):
    try:
        from fpdf import FPDF
    except ImportError:
        print("  ! fpdf2 not installed, skipping PDF (pip install fpdf2)", file=sys.stderr)
        return 0

    class Book(FPDF):
        label = ""

        def footer(self):
            self.set_y(-14)
            self.set_font("Helvetica", size=8)
            self.set_text_color(120)
            self.cell(0, 8, f"{self.label}  {self.page_no()}", align="C")
            self.set_text_color(0)

    def para(pdf, h, text, style="", size=9.5, align="L", color=None):
        pdf.set_font("Helvetica", style, size)
        if color:
            pdf.set_text_color(*color)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(0, h, text, align=align, new_x="LMARGIN", new_y="NEXT")
        if color:
            pdf.set_text_color(0)

    def render(toc_numbers=None):
        pdf = Book(format="A4")
        pdf.label = ascii_fold(title)[:60]
        pdf.set_auto_page_break(True, margin=18)
        pdf.set_margins(18, 18, 18)
        start = {}

        pdf.add_page()
        pdf.ln(50)
        para(pdf, 12, ascii_fold(BOOK_TITLE), "B", 26, "C")
        pdf.ln(4)
        para(pdf, 7, ascii_fold(BOOK_SUBTITLE), "", 13, "C")
        pdf.ln(6)
        para(pdf, 6, ascii_fold(f"{len(recipes)} recipes in {len(group(recipes))} categories"), "", 11, "C")
        para(pdf, 6, "Generated 2026-12-08", "", 11, "C")

        if with_toc:
            pdf.add_page()
            para(pdf, 10, "Contents", "B", 18)
            pdf.ln(2)
            for folder, items in group(recipes):
                if pdf.get_y() > 270:
                    pdf.add_page()
                number = toc_numbers.get(folder, "") if toc_numbers else ""
                pdf.set_font("Helvetica", "", 10)
                pdf.set_x(pdf.l_margin)
                pdf.cell(150, 6, ascii_fold(items[0]["category"]))
                pdf.cell(0, 6, str(number), align="R", new_x="LMARGIN", new_y="NEXT")

        for folder, items in group(recipes):
            pdf.add_page()
            start[folder] = pdf.page_no()
            para(pdf, 9, ascii_fold(items[0]["category"]), "B", 20)
            para(pdf, 5, ascii_fold(CATEGORY_DESCRIPTIONS.get(items[0]["number"], "")), "I", 10)
            pdf.ln(3)
            for r in items:
                if pdf.get_y() > 240:
                    pdf.add_page()
                para(pdf, 7, ascii_fold(r["title"]), "B", 13)
                if r["servings"]:
                    para(pdf, 4.5, ascii_fold("Servings: " + r["servings"]), "I", 9)
                if r["warning"]:
                    para(pdf, 4.5, ascii_fold("WARNING: " + r["warning"]), "", 8.8, color=(150, 0, 0))
                pdf.ln(1)
                para(pdf, 4.6, ascii_fold("Ingredients: " + "; ".join(r["_ingredients"])))
                pdf.ln(1.5)
                for i, step in enumerate(r["_steps"], 1):
                    para(pdf, 4.6, ascii_fold(f"{i}. " + re.sub(r'^\d+\.\s*', '', step)))
                    pdf.ln(0.8)
                if r["notes"]:
                    para(pdf, 4.4, ascii_fold("Notes: " + r["notes"].replace("\n", " ")), "I", 8.8)
                if r["estimated_nutrition"]:
                    para(pdf, 4.4, ascii_fold(r["estimated_nutrition"].replace("\n", " ")), "I", 8.8)
                pdf.ln(3)
        pdf.output(str(path))
        return start

    if with_toc:
        first = render(None)
        toc_pages = math.ceil(len(group(recipes)) / 38)
        render({f: p + toc_pages for f, p in first.items()})
    else:
        render(None)
    return path.stat().st_size


def build_pdf(recipes):
    out = ROOT / "pdf"
    clean_out(out)
    size = pdf_text(recipes, "Complete", out / f"{COMPLETE}.pdf", with_toc=True)
    for folder, items in group(recipes):
        out.joinpath(folder).mkdir(parents=True, exist_ok=True)
        pdf_text(items, items[0]["category"], out / folder / f"{folder}.pdf")
    return size


# --------------------------------------------------------------------------
# README
# --------------------------------------------------------------------------

def build_readme(recipes):
    path = ROOT / "README.md"
    if not path.exists():
        return 0
    text = path.read_text(encoding="utf-8")
    cats = group(recipes)
    stats = (f"**Recipes:** {len(recipes)}  \n"
             f"**Categories:** {len(cats)} folders  \n"
             f"**Last updated:** 2026-12-08")
    blocks = []
    for folder, items in cats:
        number = items[0]["number"]
        example = sorted(items, key=lambda r: r["title"])
        picks = [example[int(i * (len(example) - 1) / 4)]["title"] for i in range(5)] if len(example) > 5 else [r["title"] for r in example]
        subs: dict[str, int] = {}
        for r in items:
            if r["subcategory"]:
                subs[r["subcategory"]] = subs.get(r["subcategory"], 0) + 1
        block = [f"### {folder} ({len(items)} recipes)", "",
                 CATEGORY_DESCRIPTIONS.get(number, ""), "",
                 "**Some recipes:** " + ", ".join(dict.fromkeys(picks)) + "."]
        if subs:
            block += ["", "**Subfolders:** " + ", ".join(f"{k} ({v})" for k, v in subs.items()) + "."]
        block.append("")
        blocks.append("\n".join(block))
    data = {"stats": stats, "categories": "\n".join(blocks)}
    for key, value in data.items():
        start, end = f"<!-- {key.upper()}:START -->", f"<!-- {key.upper()}:END -->"
        if start in text and end in text:
            head, rest = text.split(start, 1)
            _, tail = rest.split(end, 1)
            text = head + start + "\n" + value + "\n" + end + tail
    path.write_text(text, encoding="utf-8")
    return 1


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------

STEPS = {
    "md": build_md,
    "csv": build_csv,
    "json": build_json,
    "yaml": build_yaml,
    "txt": build_txt,
    "html": build_html,
    "sqlite": build_sqlite,
    "epub": build_epub,
    "pdf": build_pdf,
    "readme": build_readme,
}


def main():
    ap = argparse.ArgumentParser(description="Build every cookbook format.")
    ap.add_argument("--only", help="comma separated: " + ", ".join(STEPS))
    ap.add_argument("--skip", help="comma separated formats to skip")
    ap.add_argument("--check", action="store_true", help="report counts and exit")
    args = ap.parse_args()

    recipes = load_recipes()
    cats = group(recipes)
    print(f"{len(recipes)} recipes in {len(cats)} categories")
    if args.check:
        counts = {f: len(i) for f, i in cats}
        print("per category:", counts)
        alco = [r for r in recipes if r["folder"].startswith("50_")]
        print(f"alcohol folder: {len(alco)}")
        return

    selected = list(STEPS)
    if args.only:
        selected = [s.strip() for s in args.only.split(",") if s.strip() in STEPS]
    if args.skip:
        selected = [s for s in selected if s not in {x.strip() for x in args.skip.split(",")}]

    for name in selected:
        if name == "readme":
            continue
        print(f"  building {name} ...", flush=True)
        result = STEPS[name](recipes)
        print(f"    done ({result})", flush=True)

    print("  updating README ...", flush=True)
    build_readme(recipes)
    print("all done")


if __name__ == "__main__":
    main()
