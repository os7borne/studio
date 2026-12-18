---
name: studio
description: Build, edit and check decks, A4 docs and spreadsheets with studio (decks/<name>/deck.json, doc.json or sheet.json becomes an editable page; export to PowerPoint, Word, Excel, PDF, PNG or Markdown). Use whenever the user asks for a deck, slides, a presentation, a memo, a report, a document, a spreadsheet or model, a chart or diagram, or an export in this workspace.
---

Run `studio guide` and follow it. In short: get the brief and the facts from the user (invent nothing), scaffold with `studio new <name>`, write `decks/<name>/deck.json`, then loop `studio build decks/<name>` and `studio check decks/<name>` until there are no errors. Tell the user to run `studio open` to see and edit the deck. For a doc use `studio new-doc <name>` and edit its blocks; for a sheet use the MCP tools (`create_sheet`, `set_range`, `check_sheet`). Hand-over files come from the `export_*` tools (`export_pptx`, `export_docx`, `export_xlsx`, `export_pdf`).

At the start of a session run `studio update --check --json` (at most once a day) and follow "Keeping studio up to date" in `AGENTS.md`: ask before installing, unless the user already chose automatic updates.
