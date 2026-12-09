# Power BI mit GitHub Copilot – sparsam mit Tokens

Prototyp: ein Copilot-Skill und zwei Custom Agents für Power-BI-Projekte (`.pbip`, TMDL, PBIR) und eine
read-only Prüfung gegen die Azure-SQL-Views. Ergänzt Microsofts offizielle Power-BI-Skills und den
Power BI Modeling MCP Server, ersetzt sie nicht.

## Inhalt
| Pfad | Zweck |
| --- | --- |
| `.github/skills/powerbi-dev/SKILL.md` | Regeln: erst Übersicht per Skript, dann gezielt lesen; welches Werkzeug wofür; DB nur read-only |
| `.github/skills/powerbi-dev/scripts/pbip_tool.py` | Python (nur Standardbibliothek): `index`, `show`, `find`, `unused`, `sources`, `sql`, `compare` |
| `.github/skills/powerbi-dev/reference/conventions.md` | DAX- und Namenskonventionen des Teams (ausfüllen) |
| `.github/agents/pbi-dev.agent.md` | Hauptagent (Sonnet): plant, macht Design-Arbeit, delegiert |
| `.github/agents/pbi-helper.agent.md` | Hilfsagent (Haiku): mechanische Aufgaben, günstig |
| `.github/copilot-instructions.md` | Kurze Regeln für jedes Gespräch im Repo |
| `.vscode/mcp.json` | Hinweise zu den MCP-Servern (Power BI Modeling, mssql) |
| `example/` | Kleines Beispielprojekt + Beispiel-CSV aus der Datenbank |

## Ausprobieren
```
python .github/skills/powerbi-dev/scripts/pbip_tool.py index   example
python .github/skills/powerbi-dev/scripts/pbip_tool.py unused  example
python .github/skills/powerbi-dev/scripts/pbip_tool.py sql     example > check.sql
python .github/skills/powerbi-dev/scripts/pbip_tool.py compare example example/db-columns-sample.csv
```
In VS Code: Copilot Chat → Agent `pbi-dev` wählen → z. B. „Füge allen Measures in Fact Sales eine
Beschreibung hinzu“ → der Hauptagent schickt die Liste an `pbi-helper` (Haiku).

Kopiere `.github/` und `.vscode/` in euer Power-BI-Repo, wo die `.pbip`-Ordner liegen.
