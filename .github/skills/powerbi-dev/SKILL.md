---
name: powerbi-dev
description: Work on Power BI Projects (.pbip, TMDL semantic models, PBIR reports) with few tokens, and check the model against the Azure SQL views it loads from. Use for adding or changing measures, columns, relationships, descriptions or visuals in a .pbip folder, finding where a field is used, finding unused measures, or checking that the views and columns the model expects still exist in the database.
---

# Power BI development, token-saving

## Rule 1: look before you read

Never open whole `.tmdl`, `model.bim`, `report.json` or `visual.json` files to get an overview.
Run the script first; it prints a one-screen summary:

```
python .github/skills/powerbi-dev/scripts/pbip_tool.py index   <project>
python .github/skills/powerbi-dev/scripts/pbip_tool.py show    <project> <Table> [<measure or column>]
python .github/skills/powerbi-dev/scripts/pbip_tool.py find    <project> <text>
python .github/skills/powerbi-dev/scripts/pbip_tool.py unused  <project>
```

`<project>` is the folder that holds `*.SemanticModel` and `*.Report`. Use `show` with a measure or
column name to read just that block (with its file and line numbers), then edit only those lines.

## Rule 2: pick the cheapest tool that is safe

| Task | How |
| --- | --- |
| Overview, find usages, unused measures | `pbip_tool.py` (no model tokens spent on raw files) |
| Small TMDL edit (measure, description, format string, display folder) | Edit the lines `show` printed. Keep tabs for indentation; keep `lineageTag` lines unchanged; new objects get no lineageTag (Desktop adds one). |
| Bigger model change (new table, relationships, calculation groups, RLS), or anything you want validated | Power BI Modeling MCP server (`powerbi-modeling-mcp`), if available: it validates and can run DAX queries. Use `--readonly` when only reading. |
| Report visuals (PBIR) | Edit `definition/pages/<page>/visuals/<id>/visual.json`; keep `$schema`; change one visual at a time. Legacy `report.json` reports: ask the user to save as PBIR first. |
| Mechanical batch jobs (descriptions for 40 measures, renames, format strings, DAX formatting) | Hand to the `pbi-helper` agent (cheap model) with the exact list from `index`; review its diff. |

## Rule 3: check the database read-only

To check the model against Azure SQL:

1. `pbip_tool.py sources <project>` lists which view/table each model table loads from.
2. `pbip_tool.py sql <project>` prints one `INFORMATION_SCHEMA` query for exactly those objects.
3. Run it **read-only**, one of:
   - MSSQL extension in VS Code (Copilot agent tool "run query" on the active connection), save the
     result grid as CSV;
   - `sqlcmd -S <server>.database.windows.net -d <db> --authentication-method ActiveDirectoryDefault -i check.sql -s "," -W -o columns.csv`
4. `pbip_tool.py compare <project> columns.csv` reports missing views, missing columns, and view
   columns the model doesn't load.

Only run `SELECT` statements and `INFORMATION_SCHEMA` / `sys.*` metadata queries. Never `INSERT`, `UPDATE`,
`DELETE`, `ALTER`, `DROP`, `CREATE` or `EXEC`. Use `TOP 50` when looking at data. Never paste customer data
into chat summaries; report counts and column names instead. If a query needs more than metadata,
ask first.

To read a view's logic: `SELECT OBJECT_DEFINITION(OBJECT_ID('schema.view'))`.

## Rule 4: finish with a check

- After TMDL edits: run `index` again (it fails loudly on broken structure), and if the Modeling MCP
  server is available, run a small DAX query that uses the changed measure.
- Tell the user to open the `.pbip` in Power BI Desktop to confirm; Desktop is the final validator.
- Summarize what changed as a short list (table, object, change). No full file dumps.

## DAX and naming conventions

See [reference/conventions.md](reference/conventions.md). Read it only when writing new DAX or names.
