---
name: studio
description: Build, edit and check a presentation deck with studio (decks/<name>/deck.json becomes an editable HTML deck with charts and diagrams). Use whenever the user asks for a deck, slides, a presentation or a chart or diagram slide in this workspace.
---

Run `studio guide` and follow it. In short: get the brief and the facts from the user (invent nothing), scaffold with `studio new <name>`, write `decks/<name>/deck.json`, then loop `studio build decks/<name>` and `studio check decks/<name>` until there are no errors. Tell the user to run `studio open` to see and edit the deck.
