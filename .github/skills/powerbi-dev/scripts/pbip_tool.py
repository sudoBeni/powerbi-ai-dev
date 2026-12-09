#!/usr/bin/env python3
"""Compact, token-saving views of a Power BI Project (.pbip) for AI agents.

Standard library only. Read-only: never writes into the project.

  python pbip_tool.py index   <project-dir>                 # one-screen overview of model + report
  python pbip_tool.py show    <project-dir> <table> [name]  # print one table, or one measure/column block
  python pbip_tool.py find    <project-dir> <text>          # where a name/text is used (tables, measures, visuals)
  python pbip_tool.py sources <project-dir>                 # SQL views/tables each table loads from
  python pbip_tool.py sql     <project-dir>                 # T-SQL that lists those views' columns (run it read-only)
  python pbip_tool.py compare <project-dir> <columns.csv>   # model columns vs DB columns (CSV from the sql query)
  python pbip_tool.py unused  <project-dir>                 # measures not used by any visual or other measure
"""
import csv
import json
import re
import sys
from pathlib import Path

DECL = re.compile(r"^\t(measure|column|partition|hierarchy|calculationItem)\s+('(?:[^']|'')+'|[^\s=]+)")
TABLE = re.compile(r"^(?:createOrReplace\s+)?table\s+('(?:[^']|'')+'|\S+)")
SRC_ITEM = re.compile(r'Schema\s*=\s*"([^"]+)"\s*,\s*Item\s*=\s*"([^"]+)"', re.I)
SQL_DB = re.compile(r'Sql\.Database\s*\(\s*("?[^,)]+"?)\s*,\s*("?[^,)]+"?)', re.I)
NATIVE = re.compile(r"Value\.NativeQuery|Query\s*=\s*\"", re.I)


def unquote(name):
    name = name.strip()
    if name.startswith("'") and name.endswith("'"):
        name = name[1:-1].replace("''", "'")
    return name


def model_dirs(root):
    return sorted(p for p in Path(root).rglob("*.SemanticModel") if p.is_dir())


def report_dirs(root):
    return sorted(p for p in Path(root).rglob("*.Report") if p.is_dir())


def parse_table(path):
    """Return {'name', 'objects': [{kind, name, start, end, props}], 'lines'}."""
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    table = {"name": path.stem, "objects": [], "lines": lines, "file": path}
    current = None
    for i, line in enumerate(lines):
        m = TABLE.match(line)
        if m:
            table["name"] = unquote(m.group(1))
            continue
        m = DECL.match(line)
        if m:
            if current:
                current["end"] = i
            current = {"kind": m.group(1), "name": unquote(m.group(2)), "start": i, "end": len(lines), "props": {}}
            table["objects"].append(current)
            continue
        if current and line.startswith("\t\t"):
            pm = re.match(r"^\t\t(\w+):\s*(.*)$", line)
            if pm:
                current["props"][pm.group(1)] = pm.group(2).strip()
        elif current and line.strip() and not line.startswith("\t"):
            current["end"] = i
            current = None
    return table


def load_model(sm):
    tables = [parse_table(p) for p in sorted((sm / "definition" / "tables").glob("*.tmdl"))]
    rels = []
    rel_file = sm / "definition" / "relationships.tmdl"
    if rel_file.exists():
        cur = {}
        for line in rel_file.read_text(encoding="utf-8-sig").splitlines():
            if line.startswith("relationship"):
                if cur:
                    rels.append(cur)
                cur = {}
            m = re.match(r"^\t(fromColumn|toColumn|isActive|crossFilteringBehavior):\s*(.*)$", line)
            if m:
                cur[m.group(1)] = m.group(2).strip()
        if cur:
            rels.append(cur)
    expressions = {}
    expr_file = sm / "definition" / "expressions.tmdl"
    if expr_file.exists():
        for m in re.finditer(r"^expression\s+('(?:[^']|'')+'|\S+)\s*=\s*(.+)$", expr_file.read_text(encoding="utf-8-sig"), re.M):
            expressions[unquote(m.group(1))] = m.group(2).strip()
    return tables, rels, expressions


def table_source(table):
    for obj in table["objects"]:
        if obj["kind"] != "partition":
            continue
        body = "\n".join(table["lines"][obj["start"]:obj["end"]])
        item = SRC_ITEM.search(body)
        db = SQL_DB.search(body)
        mode = obj["props"].get("mode", "")
        if item:
            return {"schema": item.group(1), "object": item.group(2), "mode": mode,
                    "server": db.group(1) if db else "", "database": db.group(2) if db else ""}
        if NATIVE.search(body):
            return {"schema": "", "object": "(native SQL query)", "mode": mode, "server": "", "database": ""}
        if "= calculated" in table["lines"][obj["start"]] or "= calculated" in body:
            return {"schema": "", "object": "(calculated table)", "mode": mode, "server": "", "database": ""}
    return None


def visuals(rd):
    """Yield (page name, visual type, set of field refs) for a PBIR report."""
    pages_dir = rd / "definition" / "pages"
    if not pages_dir.exists():
        return
    for page_json in sorted(pages_dir.glob("*/page.json")):
        page = json.loads(page_json.read_text(encoding="utf-8-sig"))
        page_name = page.get("displayName", page_json.parent.name)
        for vj in sorted(page_json.parent.glob("visuals/*/visual.json")):
            text = vj.read_text(encoding="utf-8-sig")
            data = json.loads(text)
            vtype = data.get("visual", {}).get("visualType", "?")
            refs = set(re.findall(r'"queryRef"\s*:\s*"([^"]+)"', text))
            # Entity + Property pairs (measures/columns referenced directly)
            for ent, prop in re.findall(r'"Entity"\s*:\s*"([^"]+)"\s*}\s*}\s*,\s*"Property"\s*:\s*"([^"]+)"', text):
                refs.add(f"{ent}.{prop}")
            yield page_name, vtype, refs


def cmd_index(root):
    for sm in model_dirs(root):
        tables, rels, expressions = load_model(sm)
        print(f"MODEL {sm.name}  ({len(tables)} tables, {len(rels)} relationships)")
        for t in tables:
            kinds = {}
            for o in t["objects"]:
                kinds.setdefault(o["kind"], []).append(o["name"])
            src = table_source(t)
            src_txt = f" <- {src['schema']}.{src['object']}".replace(" <- .", " <- ") if src else ""
            mode = f" [{src['mode']}]" if src and src["mode"] else ""
            print(f"  {t['name']}: {len(kinds.get('column', []))} cols{src_txt}{mode}")
            if kinds.get("measure"):
                print(f"    measures: {', '.join(kinds['measure'])}")
        for r in rels:
            arrow = "->" if r.get("isActive", "true") != "false" else "-> (inactive)"
            print(f"  rel {r.get('fromColumn')} {arrow} {r.get('toColumn')}")
        if expressions:
            print(f"  parameters/expressions: {', '.join(expressions)}")
    for rd in report_dirs(root):
        pages = {}
        for page, vtype, _ in visuals(rd):
            pages.setdefault(page, []).append(vtype)
        print(f"REPORT {rd.name}  ({len(pages)} pages)")
        for page, types in pages.items():
            print(f"  {page}: {len(types)} visuals ({', '.join(sorted(set(types)))})")
        if not pages and (rd / "report.json").exists():
            print("  legacy report.json format (not PBIR): convert to PBIR in Desktop for file-level edits")


def cmd_show(root, table_name, obj_name=None):
    for sm in model_dirs(root):
        for t in load_model(sm)[0]:
            if t["name"].lower() != table_name.lower():
                continue
            if not obj_name:
                print(f"# {t['file']}")
                print("\n".join(t["lines"]))
                return
            for o in t["objects"]:
                if o["name"].lower() == obj_name.lower():
                    print(f"# {t['file']} lines {o['start'] + 1}-{o['end']}")
                    print("\n".join(t["lines"][o["start"]:o["end"]]).rstrip())
                    return
    sys.exit(f"not found: {table_name} {obj_name or ''}")


def cmd_find(root, text):
    needle = text.lower()
    for sm in model_dirs(root):
        for t in load_model(sm)[0]:
            for o in t["objects"]:
                block = "\n".join(t["lines"][o["start"]:o["end"]])
                if needle in block.lower():
                    print(f"model  {t['name']}.{o['name']} ({o['kind']})  {t['file'].name}:{o['start'] + 1}")
    for rd in report_dirs(root):
        for page, vtype, refs in visuals(rd):
            hits = [r for r in refs if needle in r.lower()]
            if hits:
                print(f"report page '{page}' {vtype}: {', '.join(sorted(hits))}")


def all_sources(root):
    out = []
    for sm in model_dirs(root):
        for t in load_model(sm)[0]:
            src = table_source(t)
            cols = [(o["name"], o["props"].get("sourceColumn", o["name"])) for o in t["objects"]
                    if o["kind"] == "column" and "sourceColumn" in o["props"]]
            out.append((t, src, cols))
    return out


def cmd_sources(root):
    for t, src, cols in all_sources(root):
        if src:
            where = f"{src['schema']}.{src['object']}".lstrip(".")
            print(f"{t['name']:<30} {where:<40} {src['mode']:<10} {len(cols)} source cols")


def cmd_sql(root):
    objs = sorted({(s["schema"], s["object"]) for _, s, _ in all_sources(root) if s and s["schema"]})
    if not objs:
        sys.exit("no SQL views/tables found in partitions")
    values = ",\n  ".join(f"(N'{s}', N'{o}')" for s, o in objs)
    print("-- read-only: lists the columns of every view/table the model loads from")
    print("SELECT c.TABLE_SCHEMA, c.TABLE_NAME, c.COLUMN_NAME, c.DATA_TYPE")
    print("FROM INFORMATION_SCHEMA.COLUMNS c")
    print(f"JOIN (VALUES\n  {values}\n) v(s, o) ON v.s = c.TABLE_SCHEMA AND v.o = c.TABLE_NAME")
    print("ORDER BY 1, 2, c.ORDINAL_POSITION;")


def cmd_compare(root, csv_path):
    db = {}
    with open(csv_path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    for row in rows:
        if len(row) < 3 or row[0].strip().upper() == "TABLE_SCHEMA" or row[0].startswith("-"):
            continue
        db.setdefault((row[0].strip().lower(), row[1].strip().lower()), set()).add(row[2].strip().lower())
    problems = 0
    for t, src, cols in all_sources(root):
        if not src or not src["schema"]:
            continue
        key = (src["schema"].lower(), src["object"].lower())
        if key not in db:
            print(f"MISSING VIEW  {src['schema']}.{src['object']} (table {t['name']})")
            problems += 1
            continue
        for col, source_col in cols:
            if source_col.lower() not in db[key]:
                print(f"MISSING COL   {src['schema']}.{src['object']}.{source_col} (model column {t['name']}[{col}])")
                problems += 1
        unused = sorted(db[key] - {s.lower() for _, s in cols})
        if unused:
            print(f"not in model  {src['schema']}.{src['object']}: {', '.join(unused)}")
    print(f"{problems} problem(s)")
    sys.exit(1 if problems else 0)


def cmd_unused(root):
    used = set()
    measures = []
    for rd in report_dirs(root):
        for _, _, refs in visuals(rd):
            used |= {r.split(".", 1)[-1].lower() for r in refs}
    bodies = []
    for sm in model_dirs(root):
        for t in load_model(sm)[0]:
            for o in t["objects"]:
                block = "\n".join(t["lines"][o["start"]:o["end"]])
                bodies.append((o["name"], block))
                if o["kind"] == "measure":
                    measures.append((t["name"], o["name"]))
    for table, name in measures:
        in_other = any(f"[{name.lower()}]" in b.lower() for n, b in bodies if n != name)
        if name.lower() not in used and not in_other:
            print(f"{table}[{name}]")


def main(argv):
    if len(argv) < 3:
        sys.exit(__doc__)
    cmd, root, rest = argv[1], argv[2], argv[3:]
    if not Path(root).exists():
        sys.exit(f"no such folder: {root}")
    {
        "index": lambda: cmd_index(root),
        "show": lambda: cmd_show(root, *rest),
        "find": lambda: cmd_find(root, " ".join(rest)),
        "sources": lambda: cmd_sources(root),
        "sql": lambda: cmd_sql(root),
        "compare": lambda: cmd_compare(root, rest[0]),
        "unused": lambda: cmd_unused(root),
    }.get(cmd, lambda: sys.exit(__doc__))()


if __name__ == "__main__":
    main(sys.argv)
