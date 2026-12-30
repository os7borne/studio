# studio

Build editable, checkable HTML presentations from a JSON file. Made for people and for AI agents.

> **New here?** Ask the admin to add your email, open your studio's address, sign in with the emailed PIN, then open a deck (comment, edit or present, depending on your role). To work from your own computer instead, see Install below.

## Install (paste this into your agent)

Open Claude Code, Codex, opencode or any coding agent in an empty folder and paste:

```
Install studio and get me started.
1. Copy the files from https://github.com/os7borne/studio into this folder (git clone, or download the zip if git is missing).
2. Check what is needed and install anything that is missing: Python 3.9 or newer, git, and a Chrome-family browser (used for layout checks, thumbnails and PDF and PNG export; tell me if there is none and carry on without it). Ask me before installing anything system-wide.
3. Install studio from PyPI (`pipx install studio-work`, or `uv tool install studio-work`) and confirm `studio --help` runs.
4. Make a workspace folder (ask me where) and run `studio init` in it.
5. Read AGENTS.md in the workspace. Then ask me, as a multiple-choice question: do I want to start by creating a template, or by creating a document? If a document: a deck, a memo, a research note, or something else? Then ask for the brief and build it by AGENTS.md. Never invent facts; ask me for anything you are missing.
6. Last, ask me if I also want to connect you to a hosted studio over MCP. If yes, ask only for its address and run `claude mcp add --transport http studio <address>/mcp` (or your own agent's equivalent). A browser opens: I sign in and press Approve, and you hold your own token. Only if that sign-in is not available, ask for the Cloudflare Client ID and Secret and the studio token instead, as in "Connect an agent over MCP". Keep any credential out of every file that gets committed.
```
Replace `https://github.com/os7borne/studio` with the studio repository address. Without an agent:

```
pipx install studio-work        # or: uv tool install studio-work  /  pip install studio-work
studio init
```
To try it without installing: `uvx studio-work --help`. The package is `studio-work`; the command is `studio`. From a clone: `pipx install .`

## Updating

```
studio update            # shows what is new and asks before installing
studio update --yes      # installs without asking (this is what an agent runs after you say yes)
studio update --check --json
```

Updates are announced by the latest GitHub release and installed from PyPI, with the tool you installed with (pip, pipx or uv). Run from uvx or a source folder, studio tells you what to do instead. Installing also refreshes the instruction files in your workspace (`AGENTS.md`, `CLAUDE.md`, the Claude skill), rebuilds your pages, and prints what is new. A file you have edited is never overwritten: the new text is written beside it as `<name>.new`.

**Through your agent.** The instruction files tell your agent to run `studio update --check --json` at the start of a session, at most once a day. If there is a new version it tells you what it adds and offers three choices: update now; update now and update automatically from here on (with a summary after each one); or not now (it asks again in three days). If the agent runs somewhere that cannot reach your files, it tells you to run `studio update` yourself. Restart the agent after an update so it loads any new tools.

The check is one plain request to GitHub's public release page, plus one to PyPI when there is a newer version, and sends nothing about you or your files. Turn automatic updates off with `studio update --auto off`, and the check itself with `studio update --checks off`.

## Start
```
mkdir my-decks && cd my-decks
studio init      # decks/, AGENTS.md, CLAUDE.md, a Claude skill, the design gallery and three fictional samples:
                 # a deck (quarterly-review), a doc (product-memo) and a sheet (runway-model)
studio open      # your library, in the browser
```
With an agent, start it in that folder and ask for a deck. It finds `AGENTS.md` and `CLAUDE.md`.

(The sections below were written as `python3 -m studio`; `studio` is the same command.)

Build editable, single-file HTML presentations from a `deck.json`. Edit text, images and icons in the browser, pin comments, present, print to PDF.

## Use
```
studio build decks/my-deck        # writes decks/my-deck/deck.html
studio serve decks/my-deck 8765   # open http://localhost:8765/deck.html ; edits and comments save into the folder
studio layouts                     # list layouts and their props
```
Keys in the browser: M edit/present, E edit text, C comment, arrows to navigate, F full screen.

## Folder
```
studio/
  engine/style.css, runtime.js   viewer, editor, comments, presenting (no brand, no content)
  themes/<name>.json             design tokens, fonts, chrome text
  icons.json                     icon set
  components.py                  shared HTML building blocks
  layouts/                       one function per slide type, registered with @layout
  build.py, serve.py, __main__.py
decks/<name>/
  deck.json                      content: meta, cover, sections, slides
  assets/                        images and logos
  edits.json, comments.json      saved in the browser, kept attached to slides by id
  deck.html                      built output
```

## deck.json
```
meta      {title, theme, home (slide id for "Back to Contents"), output}
cover     {layout, props}
sections  [{tag, name}]
slides    [{id, label, section | tag, title, small?, layout, props}]
```
- Slide order is the list order. Page numbers, section ranges, the summary and the index are computed.
- To link to another slide inside raw HTML use `{{page:slide-id}}`.
- A slide in a section takes the section's tag; slides outside any section (summary, annexure) give their own `tag`.
- `raw` layout is the escape hatch (`props.html`). Prefer a typed layout.

## Add a layout
Add a function in `layouts/`, decorate it `@layout("name", doc=..., props={...})`, return `{"body": html}`. It then appears in `layouts`.

## Rules carried over from the first deck
- Type scale is fixed; never enlarge text to fill space (see DESIGN.md section 3).
- Case-study layout sizes are fixed (headings 20, bullets 18, numerals 40).
- Never invent facts; every number needs a source line.

## Blocks, charts and diagrams
Most slides use the `blocks` layout: a vertical list of blocks. `studio blocks` lists them all.

| Group | Blocks |
|---|---|
| Content | banner, note, lead, bullets, pills, image, cards, profiles, steps, step-list, versus-table, hbars, key-stat, panels, metric-columns, press-tiles, stat-rail, icon-label |
| Containers | split, column, divider, html |
| Charts | `chart` with bar, column, hbar (stacked or grouped), line, area, pie, donut, waterfall, funnel, scatter |
| Diagrams | `diagram` with process, timeline, cycle, tree, matrix2x2, venn, hub, nested, matrix |

```json
{"type": "chart", "chart": "bar", "categories": ["2023", "2024"], "series": [{"name": "Revenue", "values": [12, 38]}],
 "highlight": [1], "prefix": "$", "suffix": "M", "source": "Company MIS"}
{"type": "diagram", "diagram": "process", "steps": [{"label": "Source"}, {"label": "Screen"}, {"label": "Invest"}]}
```
- Data can be inline or `"data": "file:sales.csv"` (first column = labels, other columns = series).
- Charts are drawn in the browser from the spec, in theme colours and the fixed type scale. A chart with no `source` prints a build warning.
- In edit mode, hover a chart or diagram, click the table icon, edit the numbers, then Apply. Edits save by themselves, go to `edits.json` and survive rebuilds. Charts can also be moved, scaled, deleted and commented on like images.
- `decks/gallery` shows every chart and diagram with sample data: `studio build decks/gallery`.

## Check
`studio check decks/<name>` finds problems before anyone else does. It builds the deck in memory, then runs two groups of checks.

| Group | Rule | Severity |
|---|---|---|
| Static (instant) | render-error: a slide fails to build, such as a bad block or chart data | error |
| | chart-data: series length, non-numeric values, funnel that widens, bad 2x2 positions | error / warn |
| | missing-asset, dead-link (page number out of range), structure (`meta.home`), title (empty) | error |
| | long-title (over 120 characters), placeholder (TODO, TBD, lorem ipsum), stale-edit, orphan-comment | warn |
| | no-source (figures but no source line), unused-asset, open-comments, chart-source | info / warn |
| Rendered (headless Chrome) | overflow: content taller than the slide area, or running off the slide | error |
| | overflow: wider or lower than the content area but still on the slide | warn |
| | title-lines: title over two lines; broken-image; type-scale: text size not in the theme scale | error / error / warn |
| | stale-edit: a saved edit no longer matches its text, image or chart | warn |

Options: `--static` skips the browser, `--render` requires it, `--json` prints machine-readable findings, `--strict` makes warnings fail too. Exit code is 1 when any error is found (or any warning with `--strict`), so it can gate a script or CI run. The browser is found automatically (Chrome, Chromium, Edge, Brave, or a Playwright download); set `STUDIO_CHROME` to point at one. Without a browser it runs the static checks and says so.

To silence a figure-without-source note on one slide, set `"sources": false` on that slide. Allowed text sizes live in the theme's `type_scale`.

## New deck, agent guide, library
- `studio new <name> --title "T" --sections "A,B,C"` creates `decks/<name>/` with a cover, a contents slide and one placeholder slide per section. It builds at once. Placeholder text starts with TODO and `check` flags it until replaced.
- `studio guide` prints `AGENTS.md`: the brief-to-deck workflow, the deck.json format, which block to use for what, and how to read `check`. Point any agent harness at that file.
- `studio serve decks 8765` serves the whole folder as a **library** at `/`: every deck as a card (cover colour, title, slide count, last changed, check result, open comments) with one search box over titles and all slide text. A hit links to the exact page. Editing and saving work inside each deck as before. Stale decks are rebuilt when the library lists them. `studio serve decks/<name>` still serves a single deck.
- `studio library decks --out studio.html` writes the same page as a static file. It opens by double-click but is only as fresh as the last run.
- Other kinds of item (docs, sheets) plug in with `library.register_kind(name, label, detect, describe)`; see `library.py`. None exist yet.

## Saving without a server, export, and slide order (Phase 3)
**Where edits go.** With `studio serve`, edit and comment changes save to the deck folder. Opened from disk (or any host that cannot be written to), they save in that browser only, and **Download changes** appears in the edit bar: one `deck-changes.json` with edits and comments. Put it back with `studio import <deck-dir> deck-changes.json`, or use **Import changes** in the browser. Browser storage is kept per deck, so two decks on one host no longer mix. A host can supply its own storage by defining `window.DECK_STORE = {load(name), save(name, text)}` before the page script; that is the slot for a hosted API.

**Export.** `studio export <deck-dir> [--view] [--comments]` writes `deck-export.html` (or `deck-view.html` with `--view`) with the saved edits baked in, so the file shows the final state without a server. `--view` also removes editing and commenting. Images are still read from `assets/`, so the folder must travel with the file until single-file sharing (Phase 4).

**Slide order.** In edit mode, the **Slides** column on the left shows a live thumbnail of every page: drag to reorder, hover for Copy and Delete, or add a slide after the current one. This needs `studio serve`: the server changes `deck.json` (the old copy is kept as `deck.json.bak`), rebuilds, and reloads the page. Rules: a slide takes the section of the slide it lands next to; a section cannot be emptied; the home slide cannot be deleted; links must still resolve. A refused change says why and writes nothing. Edits and comments follow slide ids, so they stay with their slides. Same operations on the command line: `studio slides <deck-dir> move ID --after ID | dup ID | delete ID | add --after ID --title "..."`.

## Status
Every slide type is typed: cover, summary, section-index, closing-ask, case-study, and `blocks`. studio started as the tooling for one working deck and has grown into a library of decks and other documents, with agents connected over MCP.

## Agents over MCP

`studio mcp` is an MCP server, so an agent can read comments, change slides, run checks and create items without having the files.

### Connect an agent over MCP

studio works with any agent that supports MCP (Claude Code, Codex, opencode, Hermes, Cursor, your own). Nothing here is specific to one product. What an agent needs depends on what it can do:

| The agent can... | Give it | What happens |
|---|---|---|
| open a browser (most desktop agents) | the address `https://<host>/mcp` | it signs you in by browser, you press Approve |
| not open a browser, but implements OAuth device flow | the address `https://<host>/mcp` | it shows a code and link, you approve on any device |
| only send fixed HTTP headers (Hermes and many bots) | the address and three headers: `CF-Access-Client-Id`, `CF-Access-Client-Secret`, `Authorization: Bearer stu_...` | no sign-in; the admin creates the credentials |
| run on the same machine | the command `studio mcp --workspace <folder>` (stdio) | no sign-in at all |

The Claude Code commands below are examples; other agents have an equivalent "add a remote / streamable-HTTP MCP server" setting that takes the same address and headers.

**On your own computer** (the agent and studio on the same machine, no server):
```
claude mcp add studio -- studio mcp --workspace /path/to/your/workspace
```
Codex, opencode, Hermes and others: add a stdio MCP server with command `studio` and arguments `mcp --workspace /path/to/your/workspace`.

**To a hosted studio, by signing in** (the easy way; the server needs `STUDIO_PUBLIC_URL` set, see DEPLOY.md). Give the agent only the address:
```
claude mcp add --transport http studio https://studio.example.com/mcp
```
The agent opens your browser. You sign in the way you always do, see which agent is asking and which role it will have, and press Approve. The agent then holds its own token. Nothing is pasted or stored in a file. It acts as you, with your role as it is at that moment, and every change it makes shows in History as an agent. An admin can see and disconnect connected agents under People, Connected agents. Any MCP client that supports remote servers with sign-in works the same way (Claude Code, Cursor, VS Code, Claude Desktop connectors). Under the hood this is OAuth 2.1 with PKCE, dynamic client registration and refresh tokens that rotate.

**An agent with no browser** (a server, a chat bot, a script): the same sign-in with a code and a link (OAuth device flow, RFC 8628). The agent registers once (`POST /oauth/register`), asks `POST /oauth/device_authorization` with its `client_id`, and shows you a code like `WDJB-MJHT` and the link `https://studio.example.com/oauth/device`. You open the link on any device, sign in, check the code matches and press Approve. The agent polls `POST /oauth/token` (`grant_type=urn:ietf:params:oauth:grant-type:device_code`) every 5 seconds and receives its token. Tell such an agent: "Sign in to studio at https://studio.example.com using its OAuth device flow (see /.well-known/oauth-authorization-server), show me the code and link, then connect to /mcp with the token." Access tokens last an hour and come with a refresh token that rotates, so the agent must refresh; an agent that can only hold a fixed header should use pasted credentials instead.

**To a hosted studio, with pasted credentials** (for agents that cannot sign in with a browser). Whoever runs the server (the admin) hands you two credentials:
1. A **Cloudflare service token**: a Client ID and a Client Secret, made in Zero Trust under Access, Service credentials. It gets the agent past the login that people pass with an emailed PIN.
2. A **studio token** (starts with `stu_`), made on the server with `studio token add <agent-name> --scope write` (or `read`). It decides what the agent may do: `write` acts as an editor on every deck, `read` can only look.

Both are needed, so a leak of one alone gets nothing. Then, in Claude Code:
```
claude mcp add --transport http studio https://studio.example.com/mcp \
  --header "CF-Access-Client-Id: <client id>" \
  --header "CF-Access-Client-Secret: <client secret>" \
  --header "Authorization: Bearer <studio token>"
```
Other agents take the same URL and the same three headers in their MCP settings (a remote or streamable-HTTP server). If an agent cannot send headers, use SSH instead: `claude mcp add studio -- ssh you@server studio mcp --workspace /srv/studio`.

Check it worked by asking the agent to "list my decks". Keep the credentials in the agent's own settings, never in a repository. The admin can cut one agent off with `studio token revoke <agent-name>`.
(`studio mcp --http` is a simpler HTTP server for a trusted network only. For the internet use `studio host`, below.)

### How agents learn to use studio

An agent gets its instructions from three places, so it works whichever way it connects:
- **In the workspace:** `studio init` writes `AGENTS.md` (read by opencode, Codex and most agents) and `CLAUDE.md` plus a skill (Claude Code).
- **Over MCP:** the server sends short instructions when the agent connects, and the full guide is the resource `studio://guide`. The prompts `new-deck`, `new-template`, `work-comments` and one `new-<name>` per template start a guided task.
- **Rules every agent follows:** never invent facts, record every source, check before saying done, never overwrite edits or comments. They are the same text in all three places (`AGENTS.md` is the source).

An agent that only has MCP and no workspace files (a remote agent) still gets the rules and the guide.

Tools: `list_decks`, `get_open_comments`, `read_deck`, `read_slide`, `update_slide`, `add_slide`, `move_slide`, `delete_slide`, `build_deck`,
`check_deck`, `resolve_comment`, `add_source`, `create_deck`, `list_templates`, `get_template`, `add_template`, `delete_template`, `create_from_template`, `delete_item`, `list_layouts`, `list_blocks`.
For A4 docs: `list_docs`, `read_doc`, `create_doc`, `set_doc_meta`, `add_block`, `update_block`, `move_block`, `delete_block`, `build_doc`, `check_doc`.
`delete_template` and `delete_item` move things to the workspace `.trash` folder instead of erasing them, and `delete_item` needs its `confirm` argument to repeat the name. Built-in templates cannot be deleted.
Prompts: `new-deck`, `work-comments`, and `new-<template>` for every template you add. Resources: `studio://guide`, `studio://catalog`, `studio://template/<name>`.
Slide changes are validated by building the deck first, and nothing is written if that fails.

### Templates for other kinds of document

`add_template` (or a folder in `<workspace>/templates/<name>/`) defines a template: `template.json` (`name`, `kind`, `label`, `description`),
`instructions.md` (what the agent must ask and follow) and `starter/` (files the new item starts from). `create_from_template` makes
`decks/<item>/` with a `studio.json`, so the library lists the item under its kind (memo, research, and so on) with its Sources button.
A deck template builds a deck. For another kind, give the starter an `index.html` and set `"open": "index.html"` in `studio.json` so the library can open it.

## Docs (A4 documents)

Besides decks, studio makes **docs**: A4 documents (memos, research notes, reports) made of blocks that flow across pages. Make one with `studio new-doc <name> --template memo|research-note|report|doc-blank`, or ask your agent ("create a memo"). Open it from the library, click **Edit** to type in place, move, duplicate, delete or add blocks, and **Print / PDF** for the A4 pages. Agents use the MCP tools `create_doc`, `read_doc`, `add_block`, `update_block`, `move_block`, `delete_block`, `check_doc`. Every change is recorded in History. Reviewers click **Comment**, then a block, to pin a note; agents read and resolve them with `get_open_comments` and `resolve_comment`, exactly as for decks. Sheets are not built yet.

## Hosting online

`studio host` runs the library, the editor and `/mcp` for a server, behind Cloudflare Access with scoped agent tokens, an audit log and cross-site protection.
Step by step, with Docker and systemd files: `deploy/DEPLOY.md`. Test it with `python3 -m studio.tests.test_host` (needs openssl).

### People and history (hosted)

`studio user add EMAIL --role viewer|commenter|editor|admin [--decks deck=role]` decides what each signed-in person may do. The library shows who created each deck and the last change (person or agent), and keeps a version history you can restore. See `deploy/DEPLOY.md`.

### Docs: the same bars as decks

A doc works like a deck. It opens in **view mode**, with the same bottom bar as a deck: Studio, previous, `01`, a progress track, `03`, next, a **Contents** menu (the title and every heading with its page), full screen, and Print (specific to docs). The Contents menu is the doc's version of a deck's Sections menu.

Press **M** to switch to **edit mode**, which has the deck's edit bar: Studio, Add at start, Edit, Comment and **View** (back to view mode). Inside edit mode, **E** toggles text editing and **C** toggles commenting. Other keys match decks too: **F** full screen (for a doc: one page at a time, fitted to the screen on a dark background), the arrow keys turn pages, **Esc** leaves a mode. A viewer cannot enter edit mode; a commenter can comment but not edit.

### Sheets

A sheet is a spreadsheet kept as `sheet.json`: several tabs, formulas (about 45 functions, evaluated by studio's own safe engine), number formats, column widths and frozen rows. It appears in the library next to decks and docs, with history, restore, comments and templates.

Agents create and edit sheets with `create_sheet`, `set_range`, `set_cells`, `format_cells`, `set_columns`, `add_tab`, `check_sheet` and friends. **Excel and CSV:** `import_xlsx` and `import_csv` make a sheet from a file and report what could not be carried over (charts, images, macros, merged cells, conditional formatting, functions studio lacks); `export_xlsx` writes a real `.xlsx` with formulas and formats, and `export_csv` returns a tab as text. The read view is a styled table today; editing in the browser comes next.

**In the browser.** Opening a sheet shows the grid with a formula bar, a tab strip and the bottom bar. In view mode you can select cells, copy, step through tabs, print and download `.xlsx`. Press **M** (or Edit) for edit mode, if you have the editor role:

- Type to replace a cell, **Enter** or double-click to edit, **Tab/Enter** to move, **Esc** to cancel; `=` starts a formula and suggests functions as you type (Up/Down to choose, Tab or Enter to insert, Esc to close; inside brackets it shows the arguments). Arrows move, Shift extends the selection, **Delete** clears.
- Copy and paste, to and from Excel or Google Sheets (values paste as typed; pasting inside studio keeps formulas and formatting). Cut works too. **⌘Z / ⌘⇧Z** undo and redo.
- **B**, **I**, fill and text colour, alignment and number format (the bottom bar act on the selection). Drag a column border to resize it.
- The **+** tab adds a tab; double-click a tab to rename it (formulas that use it are rewritten); × deletes it.
- **C** or Comment, then click a cell to pin a comment to it. Agents read these with `get_open_comments`, like any other comment.

Every edit is saved at once and shows in History with who made it. Viewers and commenters get the same grid read-only (commenters can comment). Not in this version: inserting or deleting rows and columns, merged cells and charts.

### Export

Every deck, doc and sheet has an **Export** button (in the bottom bar, and on each card in the library) and agents have matching tools. Files are written from studio's own data, and each export reports what it could not carry over.

| | Word / PowerPoint | Markdown | Web page | Excel | CSV | PDF | PNG |
|---|---|---|---|---|---|---|---|
| Deck | native `.pptx` for PowerPoint | outline of every slide's text, saved edits applied, charts as tables | one view-only file, images embedded | | | every slide, 16:9 | one image per slide |
| Doc | native `.docx` | headings, lists, quotes, tables, charts as tables | one view-only file | | | A4, drawn like the page | one image per page |
| Sheet | | one table per tab, values as shown | one read-only file | formulas, formats, widths, frozen rows | one tab | every tab, A4 landscape | one image per tab |

Agent tools: `export_markdown(item)` returns the text; `export_html(item)` writes `<name>-export.html` next to the item. Over HTTP: `/<name>/export.md`, `.html`, and for sheets `.xlsx` and `.csv?tab=Name`; anyone who can view an item can export it, and each export is in the audit log. **Word (`.docx`) for docs** is a native Word file, not a conversion of the PDF: headings are Heading 1-3 (so the navigation pane and a table of contents work), lists are real lists, tables are real tables with a repeating header row, links and bold/italic are real, bar, column, line, area, pie and donut charts are native Word charts (right-click, Edit Data opens the numbers in Excel), and the footer has page numbers. A4, with the doc's margins, type sizes and theme colours. What it does not carry: diagrams and the other chart kinds (waterfall, funnel, scatter) are written as their text or a data table, and card or column layouts become plain paragraphs and lists; the export report says which. Fonts: headings use the theme's display font, with Georgia named as the fallback where it is not installed. Agents call `export_docx(doc)`. **PDF and PNG** are drawn by a real browser (Chrome or Chromium on the machine that runs studio), so they look like the page at its true size: a doc is A4 pages, a deck is 16:9 slides, one per page (PNG gives a zip of numbered images). The browser sees only that one page: every outside address is refused except Google Fonts, and each render uses a throwaway profile, one at a time with a time limit. No Chrome means only PDF and PNG are off. Agents call `export_pdf(item)` and `export_png(item)`. **Sheets** export to PDF and PNG with every tab on its own page, showing only the cells in use (no empty grid, no cursor), and the Excel file carries open cell comments as real Excel notes on their cells, prints landscape and one page wide, and uses the page's row height and column width. **PowerPoint (`.pptx`) for decks** is a native, editable file whose slides are measured from the real page, so they look like it: text is real text boxes (the slide title is the title placeholder, so the outline and slide navigator work), cards, panels, pills, rules and bars are real shapes with their fills, borders, rounded corners and shadows, tables are real tables, bar, column, line, area, pie and donut charts are native charts (right-click, Edit Data opens the numbers in Excel), icons are SVG pictures you can recolour, and the theme's colours and fonts are the file's theme. What stays a picture: diagrams, the waterfall, funnel and scatter charts, and any chart with a callout arrow or a donut centre label. What differs: each bullet is its own text box, fonts that are not installed on the computer are substituted (line breaks can shift), and there is no import back from PowerPoint. Agents call `export_pptx(deck)`; the report lists what became a picture. Like PDF and PNG it needs Chrome or Chromium on the machine that runs studio.

### The library: icon view and list view

The library shows your work as **icons** (tiles with a thumbnail) or as a **list** (a compact table with type, when it changed, who changed it last, and links to Sources and History). The toggle at the right of the search bar remembers your choice. Click a thumbnail or title to open an item.

Under **People** (admins) the **Connected agents** list shows every agent with access: those that signed in with a browser and those given a pasted token, with when each was last used and a Disconnect or Revoke button.

### Make a template from something you already made

Give your agent a deck or doc and say "make a template from this". The agent calls `template_from_item`: the structure, wording, styling and assets become the starter, while comments, sources and history stay behind, and the original is untouched. Decks and docs only; sheets are not supported yet.

### Logo and favicon

The studio mark (a serif s on a blueprint grid) is `studio/engine/logo.svg` and is the favicon of the library, every deck and every doc.

### Templates: view, edit, comment

In the library's **Templates** view, **View** opens a template: its name, description, the instructions an agent follows, its starter files, comments and history. Editors can change the name, description and instructions (built-in templates too: the first edit copies the built-in into the workspace and keeps the original as the first version; **Reset to the original** puts it back). Commenters can leave comments on the instructions, the details or a starter file. An agent reads them with `get_open_comments(template=…)`, changes the template with `update_template`, and closes each with `resolve_comment(template=…)`.

### One bottom bar for every document type

Decks, docs and any future kind use the same dark pill at the bottom of the page. It is built by one shared file, `engine/pill.js` (`StudioPill.build`, `StudioPill.setLabel`, one icon set), and styled by the `.edtb` rules in `engine/style.css`. A new kind of document should call `StudioPill.build` and add its own buttons, not draw a bar of its own.

## On a phone

In edit mode on a larger screen, a column of live slide thumbnails runs down the left: click one to go to that slide, drag to reorder, hover for duplicate and delete, and use Add a slide at the bottom. The Slides button hides or shows it, and it follows your edits as you type.

Decks open with a one-row bar that fits a phone: previous, the slide counter (tap it for a list of every slide), next, comments, and Export for people who are signed in. Swipe to change slide; turn the phone sideways for a bigger slide. People with comment access can tap Comment, tap the slide, pick a kind of change and save; they can read replies and mark comments done. Editing, reordering slides and the Context panel stay on larger screens. Docs and sheets get the same bar: the counter opens Contents (a doc) or Tabs (a sheet), and comments work the same way, from a bottom sheet.

## License

Copyright (C) 2026 Osborne Saldanha. studio is free software under the [GNU Affero General Public License v3.0](LICENSE) (AGPL-3.0-only). You can use, change and share it; if you run a modified version as a service for other people, you must offer them its source under the same license.
