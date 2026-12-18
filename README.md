# studio

**Stop editing by hand. Click the exact spot that's wrong, say what you want, and your AI agent makes the change.**

If you make a lot of decks, documents and spreadsheets, you know where the time goes. A first draft is quick now, from an agent or a template. The slow part comes after: nudging one number, rewriting one slide, fixing the table that moved, then doing it all again when someone says "can you also show the break-even month?"

studio is built for that slow part. You open your deck, memo or model in the browser, click the sentence, chart or cell that needs work, and write what you want. Your agent reads the comment, makes the change, and marks it done. You review the result instead of redoing the edit yourself.

![A comment pinned to a chart on a slide: "Can we show the break-even month on this chart? The board will ask."](docs/images/deck-comment.png)

Everything is a plain file on your computer or your own server. Decks, A4 documents and spreadsheets sit together in one library, and export to PowerPoint, Word, Excel and PDF when it's time to send them.

*The screenshots on this page are a made-up coffee company, Pinecrest, with fictional numbers.*

## Who it's for

People who make decks, documents and spreadsheets all the time: the working professional whose week is a board update, a client memo, a pricing model and another round of changes to all three.

You don't need to write code. You do need an agent that can run commands or talk MCP (Claude Code, Codex, opencode, Cursor and Hermes all work), because the agent is the one doing the editing. studio gives it a place to work and gives you a way to steer it.

## How a day with it goes

1. **Ask your agent for a first draft.** "Build a ten-slide board update from this brief." "Turn these notes into a decision memo." "Make a twelve-month model with three growth scenarios."
2. **Open it in studio** and read it the way your reader will.
3. **Point at what needs to change.** As you read, click any slide, paragraph or cell and say what you want, on the fly, as it occurs to you. Pick what kind of change it is (edit text, add something, delete something, restructure, or other) and keep reading. You don't stop to make the edit.
4. **Your agent gets to work** on everything you pointed at, makes the changes and marks each one done. You see them, and every edit is saved to a History you can restore from.
5. **Send it.** Export to PowerPoint, Word, Excel, PDF, PNG, Markdown or HTML, with the comments carried along if you want them.

## Decks you can fix without leaving them

![Deck edit mode: a column of live slide thumbnails on the left, the open slide on the right](docs/images/deck-edit.png)

Open a deck and press **Edit**. A column on the left shows every slide as it really looks, grouped by section. Click one to jump to it, drag to reorder, hover to copy or delete, and use *Add a slide* at the bottom. Click any text on the slide to change it yourself when that's quicker than asking.

Decks are built from a small set of layouts and a fixed type scale, so a slide made by an agent looks like it belongs next to one you made. Charts and diagrams are drawn from the data on the slide, and a check flags text that overflows, charts with missing data and claims with no source before the deck goes out.

## Spreadsheets your agent can work in

![A spreadsheet: a twelve-month model with subscribers, revenue, costs, net profit and cash balance](docs/images/sheet.png)

These are working spreadsheets, not tables with a formula box. Tabs, 45 functions, number formats, fills and text colours, frozen header rows, undo and redo, and copy and paste to and from Excel and Google Sheets. Typing `=SUM(` and then clicking or dragging cells writes the references for you, so you don't count columns by eye.

The difference is who else can work in them. Your agent can read a sheet, change cells, write formulas and build a new model from a brief, and you can open the same sheet and change a number yourself. Comment on a cell the way you would on a slide ("this should be 12% growth, not 8%") and the agent sees which cell you mean and changes it. Formulas recalculate as they go, so the totals you read are the totals in the file.

If you open an Excel file in studio, anything that can't be carried over, such as charts, images, macros, merged cells or conditional formats, is listed in a note, not dropped silently.

## Documents that look finished

![A decision memo on an A4 page, with a header table and a highlighted "Decision needed" line](docs/images/doc.png)

Memos, reports and research notes are laid out on A4 pages with a consistent type scale and themes, so they look like documents and not like web pages. Start from a template (memo, report, research note) or from blank, and add your own templates for the kinds of document you make every week.

**Make your own templates.** Ask your agent: "make a template for our weekly client update", or point it at a deck or document you already like and ask it to turn that into a template. It keeps the structure, wording and styling, and tells itself what to ask you each time it fills the template in. Your templates appear in the library next to the built-in ones, and you can change them later by asking.

## Send it in the format your reader uses

![The Export menu on a spreadsheet: Excel, CSV, PDF, PNG images, Markdown and a web page](docs/images/export.png)

Nobody on the other end needs studio. Export gives you real Office files that open and edit normally:

- **Decks become PowerPoint (.pptx).** Text is real text boxes, the slide title is the title placeholder, tables are real tables, and bar, column, line, area, pie and donut charts are native charts whose data opens in Excel. Cards and panels come across as shapes, and the theme's colours and fonts become the file's theme, so anything new you add in PowerPoint matches.
- **Documents become Word (.docx).** Headings use Heading 1 to 3, so the navigation pane and a table of contents work. Lists, tables, bold, italic and links are the real thing, charts are native Word charts, and the footer carries page numbers.
- **Sheets become Excel (.xlsx).** Formulas stay formulas, with their formats, column widths and frozen rows. Or export CSV for one tab.
- **Everything also exports to PDF, PNG images, Markdown or one self-contained web page.**

These are standard Office files, so they open in Microsoft Word, PowerPoint and Excel, and in Google Drive, where you can open them with Docs, Slides and Sheets and carry on editing. Icons in decks are saved as pictures with a PNG fallback so older versions of PowerPoint still show them.

Each export comes with a short report of anything that couldn't be carried over, such as a web font that isn't installed or a chart type PowerPoint doesn't have, so the file never surprises you. You can also export with the comments included, which is useful when you're handing a draft to someone else to review.

## One library for all of it

![The library: a spreadsheet, two documents and a deck, each shown by a picture of its first page](docs/images/library.png)

Decks, documents and spreadsheets live in one library with a picture of what's inside each, when it last changed and how many comments are still open. Search covers titles, slide text and sources, so "that slide about churn" is one search away. Decks are orange, documents blue, sheets green.

## On your phone

<p align="center">
  <img src="docs/images/phone-library.png" width="250" alt="The library on a phone">
  &nbsp;&nbsp;&nbsp;
  <img src="docs/images/phone-comment.png" width="250" alt="Commenting on a slide on a phone">
</p>

Read, present and comment from your phone, with one row of controls at the bottom. On a studio you host, that means you can leave a comment on the train and your agent can act on it before you're back at your desk. Editing on a phone isn't built yet.

## Keyboard shortcuts

Hover over any button to see its shortcut. The ones worth learning:

**Decks**

| Key | What it does |
|---|---|
| `→` `Space` `Enter` `Page Down` | Next slide |
| `←` `Backspace` `Page Up` | Previous slide |
| `Home` `End` | First or last slide |
| `F` | Full screen |
| `M` | Switch between presenting and editing |
| `E` | Turn text editing on or off (in edit mode) |
| `C` | Turn commenting on or off (in edit mode) |
| `Enter` | Finish editing a piece of text (`Shift` `Enter` for a line break) |
| `Delete` | Remove the selected image or shape |
| `Esc` | Leave editing or commenting |
| `⌘ S` / `Ctrl S` | Save |
| `⌘ P` / `Ctrl P` | Export as PDF |

**Documents**

| Key | What it does |
|---|---|
| `←` `→` | Previous or next page |
| `M` | Switch between reading and editing |
| `E` | Turn text editing on or off |
| `C` | Turn commenting on or off |
| `F` | Reading view |
| `Enter` | Finish editing a block |
| `Esc` | Leave editing or commenting |

**Spreadsheets**

| Key | What it does |
|---|---|
| Arrow keys | Move between cells (`Shift` to select a range) |
| `Tab` / `Shift Tab` | Move right or left |
| `Enter` | Start editing the cell; while editing, save it and move down |
| `F2` | Edit the cell you're on |
| Just start typing | Replace the cell's contents |
| `Esc` | Cancel the edit |
| `Delete` | Clear the selected cells |
| `Home` | Start of the row |
| `Page Up` / `Page Down` | Up or down 20 rows |
| `⌘ A` | Select everything |
| `⌘ Z` / `⌘ ⇧ Z` (or `⌘ Y`) | Undo / redo |
| `⌘ B` / `⌘ I` | Bold / italic |
| `M` | Switch between viewing and editing |
| `C` | Turn commenting on or off |
| `↑` `↓` then `Tab` | Pick a formula suggestion while typing a function name |

On Windows and Linux use `Ctrl` where this page says `⌘`.

## Why not just use a document editor?

You can, and for one document written in one place it may be the quickest way. studio is for when you make many of them, and you want an agent to do the editing.

- **You don't do the edit.** Pointing at the problem is faster than opening the file, finding the line and fixing it.
- **The agent knows where you mean.** A comment is attached to a slide, a paragraph or a cell, not to a vague instruction in a chat.
- **Nothing is locked in.** Files are plain files in a folder. Export to the formats your clients use.
- **You can always go back.** Every change is in History.
- **It runs where you choose.** On your computer, with no sign-in, or on your own server with sign-in and a role for each person: viewer, commenter or editor.

### Compared with Claude Docs

They solve different problems and either can be the right tool. This is what each says about itself; where the Claude Docs guidance says nothing, the cell says "not stated", and you should check it in Claude before quoting it. Read on 18 December 2026.

| | studio | Claude Docs |
|---|---|---|
| Kinds of file | Decks, A4 docs and spreadsheets in one library | Docs, with tabs holding text, tables and charts |
| Where it lives | Plain files on your machine or your own server | In claude.ai |
| Spreadsheets | Live formulas, tabs, Excel import and export | Not part of the Docs guidance |
| Your own templates | Yes. Ask your agent to make one, or turn a deck or document you like into one. Templates are kept in the workspace, so a team or a whole company shares them on a hosted studio, and each carries the instructions the agent follows when it fills it in | Not stated |
| Your own context | Yes. Sources attached to every item, house rules in the workspace instructions your agent reads each session (tone, what to ask, what never to say), and templates that carry their own instructions | Not stated |
| Comments | Pinned to a slide, block or cell and tagged with the kind of change; an agent acts on them | On words, with replies; Claude can be asked to act from a comment |
| Version history | Every edit saved and restorable | Version history, where listed |
| Export | Markdown, HTML, Word, PowerPoint, PDF, PNG, Excel | Word, PDF, Markdown, HTML, text; a copy to Google Docs or Notion |
| Agent access | An MCP server any MCP agent can use | Claude edits inside claude.ai |
| On a phone | Read, present and comment | Phone apps with Share and Export |
| Ownership | Open source (AGPL-3.0); self-host | A hosted Anthropic product |

Claude Docs is the quickest way to write and share one document inside claude.ai. studio is for people who make decks, documents and spreadsheets all the time, want them as files they own, want templates and house rules that every document starts from, and want an agent working on them through comments.

> **New here?** Ask the admin to add your email, open your studio's address, sign in with the emailed PIN, then open a deck (comment, edit or present, depending on your role). To work from your own computer instead, see Install below.

## Install (paste this into your agent)

Open Claude Code, Codex, opencode or any coding agent in an empty folder and paste:

```
Install studio and get me started.
1. Copy the files from https://github.com/os7borne/studio into this folder (git clone, or download the zip if git is missing).
2. Check what is needed and install anything that is missing: Python 3.9 or newer, git, and a Chrome-family browser (used for layout checks and thumbnails; tell me if there is none and carry on without it). Ask me before installing anything system-wide.
3. Install studio (pipx install, or pip install --user) and confirm `studio --help` runs.
4. Make a workspace folder (ask me where) and run `studio init` in it.
5. Read AGENTS.md in the workspace. Then ask me, as a multiple-choice question: do I want to start by creating a template, or by creating a document? If a document: a deck, a memo, a research note, or something else? Then ask for the brief and build it by AGENTS.md. Never invent facts; ask me for anything you are missing.
6. Last, ask me if I also want to connect you to a hosted studio over MCP. If yes, ask for its address, Cloudflare Client ID and Secret, and studio token, add them with the `claude mcp add` command in "Connect an agent over MCP" (or your own agent's equivalent), and keep them out of any file that gets committed.
```
Replace `https://github.com/os7borne/studio` with the studio repository address. Without an agent: `pipx install .` from a clone, then `studio init`.

## Updating

```
studio update            # shows what is new and asks before installing
studio update --yes      # installs without asking (this is what an agent runs after you say yes)
studio update --check --json
```

Updates come from the latest GitHub release. Installing also refreshes the instruction files in your workspace (`AGENTS.md`, `CLAUDE.md`, the Claude skill), rebuilds your pages, and prints what is new. A file you have edited is never overwritten: the new text is written beside it as `<name>.new`.

**Through your agent.** The instruction files tell your agent to run `studio update --check --json` at the start of a session, at most once a day. If there is a new version it tells you what it adds and offers three choices: update now; update now and update automatically from here on (with a summary after each one); or not now (it asks again in three days). If the agent runs somewhere that cannot reach your files, it tells you to run `studio update` yourself. Restart the agent after an update so it loads any new tools.

The check is one plain request to GitHub's public release page and sends nothing about you or your files. Turn automatic updates off with `studio update --auto off`, and the check itself with `studio update --checks off`.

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
- In edit mode, hover a chart or diagram, click the table icon, edit the numbers, Apply, then Save. Edits go to `edits.json` and survive rebuilds. Charts can also be moved, scaled, deleted and commented on like images.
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

**On your own computer** (the agent and studio on the same machine, no server):
```
claude mcp add studio -- studio mcp --workspace /path/to/your/workspace
```
Codex, opencode, Hermes and others: add a stdio MCP server with command `studio` and arguments `mcp --workspace /path/to/your/workspace`.

**To a hosted studio** (for example `https://studio.example.com`). Whoever runs the server (the admin) hands you two credentials:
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
`check_deck`, `resolve_comment`, `add_source`, `create_deck`, `list_templates`, `get_template`, `add_template`, `create_from_template`, `list_layouts`, `list_blocks`.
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

## On a phone

In edit mode on a larger screen, a column of live slide thumbnails runs down the left: click one to go to that slide, drag to reorder, hover for duplicate and delete, and use Add a slide at the bottom. The Slides button hides or shows it, and it follows your edits as you type.

Decks open with a one-row bar that fits a phone: previous, the slide counter (tap it for a list of every slide), next, comments, and Export for people who are signed in. Swipe to change slide; turn the phone sideways for a bigger slide. People with comment access can tap Comment, tap the slide, pick a kind of change and save; they can read replies and mark comments done. Editing, reordering slides and the Context panel stay on larger screens. Docs and sheets get the same bar: the counter opens Contents (a doc) or Tabs (a sheet), and comments work the same way, from a bottom sheet.

## License

Copyright (C) 2026 Osborne Saldanha. studio is free software under the [GNU Affero General Public License v3.0](LICENSE) (AGPL-3.0-only). You can use, change and share it; if you run a modified version as a service for other people, you must offer them its source under the same license.
