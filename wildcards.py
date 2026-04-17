import os
import random
import folder_paths
import re

WILDCARD_DIR = os.path.join(folder_paths.models_dir, "wildcards")


# ==========================================================
# UTILS
# ==========================================================

def parse_weight(line):
    if ":" in line:
        value, weight = line.rsplit(":", 1)
        try:
            return value.strip(), float(weight.strip())
        except:
            return line.strip(), 1.0
    return line.strip(), 1.0


def parse_wildcard_file(path):
    entries = []
    tag_stack = []

    tag_open = re.compile(r"<([a-zA-Z0-9_]+)>")
    tag_close = re.compile(r"</([a-zA-Z0-9_]+)>")

    with open(path, "r", encoding="utf-8") as f:
        lines = f.readlines()

    for raw in lines:
        line = raw.strip()
        if not line:
            continue

        open_match = tag_open.fullmatch(line)
        if open_match:
            tag_stack.append(open_match.group(1))
            continue

        close_match = tag_close.fullmatch(line)
        if close_match:
            closing_tag = close_match.group(1)
            if closing_tag in tag_stack:
                while tag_stack:
                    popped = tag_stack.pop()
                    if popped == closing_tag:
                        break
            continue

        value, weight = parse_weight(line)

        entries.append({
            "value": value,
            "weight": weight,
            "tags": list(tag_stack)
        })

    return entries


# ==========================================================
# TAG EXPRESSION (Adjoints + Weights)
# ==========================================================

def parse_tag_expression(tag_expr):
    """
    birds:2/&mammals/rodents:0.5

    Returns:
    [
        (["birds"], 2.0),
        (["mammals","rodents"], 0.5)
    ]
    """

    if not tag_expr:
        return []

    paths = []
    current = []
    weight = 1.0

    parts = tag_expr.split("/")

    for part in parts:
        if not part:
            continue

        if part.startswith("&"):
            if current:
                paths.append((current, weight))

            part = part[1:]
            current = []
            weight = 1.0

        if ":" in part:
            tag, w = part.rsplit(":", 1)
            try:
                weight = float(w)
            except:
                weight = 1.0
            current.append(tag)
        else:
            current.append(part)

    if current:
        paths.append((current, weight))

    return paths


# ==========================================================
# RECURSION ENGINE
# ==========================================================

def resolve_recursive(value, loader_map, seed, depth=0, max_depth=10):
    if depth > max_depth:
        return value

    pattern = re.compile(r"__wildcard(\d+)(?:/([^_]+))?__")

    def repl(match):
        idx = int(match.group(1))
        tag_expr = match.group(2)

        key = f"wildcard{idx}"
        if key not in loader_map or loader_map[key] is None:
            return ""

        data = loader_map[key]

        return select_entry_with_expr(
            data,
            tag_expr,
            loader_map,
            seed + depth * 9999,
            depth + 1
        )

    return pattern.sub(repl, value)


# ==========================================================
# SELECTION ENGINE (Core Logic)
# ==========================================================

def select_entry_with_expr(data, tag_expr, loader_map, seed, depth):
    rng = random.Random(seed + hash(data["file"]))
    entries = data["entries"]

    if not tag_expr:
        pool = entries
        weights = [e["weight"] for e in pool]
    else:
        paths = parse_tag_expression(tag_expr)

        pool = []
        weights = []

        for path, path_weight in paths:
            for e in entries:
                if e["tags"][:len(path)] == path:
                    pool.append(e)
                    weights.append(e["weight"] * path_weight)

    if not pool:
        return ""

    total = sum(weights)
    r = rng.uniform(0, total)

    upto = 0
    for item, w in zip(pool, weights):
        if upto + w >= r:
            chosen = item["value"]
            break
        upto += w
    else:
        chosen = pool[-1]["value"]

    return resolve_recursive(chosen, loader_map, seed, depth)


# ==========================================================
# WILDCARD LOADER
# ==========================================================

class WildcardLoader:

    @classmethod
    def INPUT_TYPES(cls):
        files = []
        if os.path.exists(WILDCARD_DIR):
            files = [f for f in os.listdir(WILDCARD_DIR) if f.endswith(".txt")]

        return {
            "required": {
                "wildcard_file": (files,),
                "seed": ("INT", {"default": 0, "min": 0, "max": 999999999}),
                "prepend": ("STRING", {"default": ""}),
                "append": ("STRING", {"default": ""}),
            }
        }

    RETURN_TYPES = ("WILDCARD_DATA",)
    RETURN_NAMES = ("wildcard_data",)
    FUNCTION = "load_wildcard"
    CATEGORY = "Wildcards"

    def load_wildcard(self, wildcard_file, seed, prepend, append):

        path = os.path.join(WILDCARD_DIR, wildcard_file)

        if not os.path.exists(path):
            return (None,)

        entries = parse_wildcard_file(path)

        data = {
            "entries": entries,
            "seed": seed,
            "prepend": prepend,
            "append": append,
            "file": path
        }

        return (data,)


# ==========================================================
# WILDCARD INJECTOR
# ==========================================================

class WildcardInjector:

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "text": ("STRING", {"multiline": True}),
            },
            "optional": {
                "wildcard1": ("WILDCARD_DATA",),
                "wildcard2": ("WILDCARD_DATA",),
                "wildcard3": ("WILDCARD_DATA",),
                "wildcard4": ("WILDCARD_DATA",),
                "wildcard5": ("WILDCARD_DATA",),
            }
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("text",)
    FUNCTION = "inject"
    CATEGORY = "Wildcards"

    def inject(self, text, **kwargs):

        pattern = re.compile(r"__wildcard(\d+)(?:/([^_]+))?__")

        def replace(match):
            idx = int(match.group(1))
            tag_expr = match.group(2)

            key = f"wildcard{idx}"
            if key not in kwargs or kwargs[key] is None:
                return ""

            data = kwargs[key]

            return select_entry_with_expr(
                data,
                tag_expr,
                kwargs,
                data["seed"],
                0
            )

        result = pattern.sub(replace, text)
        return (result,)
