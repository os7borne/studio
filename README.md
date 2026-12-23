![studio: where you and your agents get work done together](docs/images/header.png)

# Studio

**Where you and your agents get work done together.**

**[workwithstudio.app](https://workwithstudio.app)** · [Live demo](https://workwithstudio.app/demo) · [Install](#install)

Studio is a lightweight, browser-based workspace for creating, editing and refining presentations, documents and spreadsheets with AI agents.

Work happens directly in your browser. Studio uses HTML-native artefacts, making documents fast to open, easy to edit and simple to share. You don't need heavyweight desktop software to work on them.

Bring the agents you already use — Hermes, Grok Bot, dots and others. Through MCP, they can create and edit documents in your Studio workspace while you work alongside them. Review a slide, click a paragraph or select a cell, leave an instruction, and let your agent make the change. Or make the edit yourself.

Make Studio your own. Define your design system, workspace context, reusable templates and instructions. Give your agents the standards, structure and knowledge they need to produce work that feels like yours.

When you're ready to share, export to standard formats: PowerPoint, Word, Excel, PDF, PNG, Markdown, HTML and more. Your collaborators can open and edit the files in the tools they already use. They don't need Studio.

You bring the judgement, context and direction. Your agents bring the execution. Studio gives you both a shared place to get the work done.

*The examples throughout this README use Pinecrest, a fictional coffee company with fictional data.*

---

## Install

The easiest way to get started is with an AI coding agent.

Open your agent in an empty folder (it needs to be able to run commands on your computer) and paste:

```text
Install Studio and get me started.

1. Check for Python 3.9 or newer and a Chrome-family browser.
   Ask before installing anything system-wide.
2. Install Studio from PyPI: pipx install studio-work (or pip).
3. Confirm that studio --help works.
4. Ask me where I want my workspace and run studio init there.
5. Read AGENTS.md and explain how Studio works.
6. Ask whether I want to create a template or a document.
   If a document, ask whether it should be a presentation,
   memo, research note or something else.
7. Collect the brief and create the first document.
   Never invent facts. Ask me for anything missing.
8. Explain how to connect an agent to a hosted Studio over MCP.
```

Without an agent:

```bash
pipx install studio-work                  # any system with Python 3.9+
# or, with Homebrew:
brew install os7borne/tap/studio-work
# or, with npm (still needs Python 3.9+):
npm install -g studio-work

mkdir my-workspace
cd my-workspace

studio init
studio open
```

`studio init` creates the workspace structure, agent instructions, built-in templates, design gallery and sample documents.

## Contents

- [Install](#install)
- [How it works](#how-it-works)
- [One library for all your work](#one-library-for-all-your-work)
- [Decks: Make your case, one slide at a time](#decks-make-your-case-one-slide-at-a-time)
- [Docs: Turn ideas into polished, structured documents](#docs-turn-ideas-into-polished-structured-documents)
- [Sheets: Turn assumptions into working models](#sheets-turn-assumptions-into-working-models)
- [Templates and house rules](#templates-and-house-rules)
- [Humans and agents, working together](#humans-and-agents-working-together)
- [Export to the formats everyone uses](#export-to-the-formats-everyone-uses)
- [Review your work from your phone](#review-your-work-from-your-phone)
- [Keyboard shortcuts](#keyboard-shortcuts)
- [Why Studio?](#why-studio)
- [Studio and Claude Docs](#studio-and-claude-docs)
- [Start working](#start-working)
- [Updating](#updating)
- [Connect your agent over MCP](#connect-your-agent-over-mcp)
- [Hosting Studio](#hosting-studio)
- [Developer reference](#developer-reference)

---

## How it works

Studio is built around a simple collaboration loop.

### 1. Create with your agent

Start with a brief, a set of notes, source material or a template. Ask your AI agent to create a presentation, memo, research report or spreadsheet.

### 2. Review in Studio

Open the result in your browser. Read the document, navigate the slides, inspect the charts and work through the spreadsheet. Make edits yourself when that's quicker.

### 3. Point to what needs changing

Click the exact element that needs attention. Leave an instruction in plain English.

It could be:
- Rewrite this paragraph to make the argument clearer.
- Add a chart showing monthly revenue growth.
- Change this assumption from 8% to 12%.
- Move this slide before the market opportunity section.
- Add a sensitivity analysis to this model.

Comments are attached to the elements they refer to, not buried in a conversation.

### 4. Let your agent do the work

Your agent picks up the comments, understands the context, makes the changes and marks each one done. You can review the results, leave further instructions and keep iterating.

### 5. Share the finished work

Every change is recorded in History. Restore an earlier version whenever you need to. Export to PowerPoint, Word, Excel, PDF and other formats.

Nobody receiving your work needs Studio.

---

## One library for all your work

Decks, Docs and Sheets share one library, with the same interface for people and agents.

![The library showing a spreadsheet, two documents and a deck](docs/images/library.png)

Each item shows a preview of its contents, when it was last changed and how many comments remain open.

Search across titles, slide text and sources to find what you're looking for.

Switch between a visual thumbnail view and a compact list view. Open an item to read, edit, present or review it.

The library also brings together:
- Sources attached to each item.
- Templates and workspace instructions.
- Comment threads and their status.
- Version history and restore.
- People, permissions and agent access (on hosted Studio).

## Decks: Make your case, one slide at a time

![Deck edit mode: live slide thumbnails on the left and the open slide on the right](docs/images/deck-edit.png)

Create, review and edit presentations without leaving the browser.

**Work with slides directly.**
- Navigate using live slide thumbnails, grouped by section.
- Drag slides to reorder them.
- Add, duplicate and delete slides.
- Edit text directly on the slide.
- Pin comments to specific elements and ask your agent to make changes.

![A comment pinned to a chart on a slide: "Can we show the break-even month on this chart? The board will ask."](docs/images/deck-comment.png)

**Consistent design, without the manual formatting.**

Presentations use a library of layouts, reusable components, themes and a fixed type scale. Your agent can create new slides that look like they belong alongside the rest of the deck.

Charts and diagrams are generated from structured data. Edit their underlying numbers without rebuilding them.

**Catch problems before sharing.**

`studio check` checks for rendering errors, missing assets, broken links, text overflow, missing sources, invalid chart data, placeholder text and unresolved comments.

## Docs: Turn ideas into polished, structured documents

![A decision memo on an A4 page, with a header table and a highlighted decision line](docs/images/doc.png)

Create polished A4 documents for the work that doesn't belong in a slide deck.

Use Studio for:
- Investment and decision memos.
- Research reports and industry notes.
- Client updates and proposals.
- Internal reports and operating documents.

Documents are built from reusable blocks that flow across A4 pages. Start with a built-in template or create your own.

Edit text in place, move or duplicate blocks, and add comments to specific sections. Your agent can read the document, modify individual blocks, add new sections and run checks.

Export to Word, PDF, Markdown or HTML.

## Sheets: Turn assumptions into working models

![A spreadsheet showing a twelve-month model with subscribers, revenue, costs, net profit and cash balance](docs/images/sheet.png)

Build and work with spreadsheets alongside your other documents.

Studio spreadsheets support:
- Multiple tabs.
- Formulas with 48 functions ([the full list](docs/FUNCTIONS.md), including what isn't supported yet).
- Number formats, fills and text colours.
- Column widths and frozen header rows.
- Undo and redo.
- Copy and paste to and from Excel and Google Sheets.
- Formula suggestions and cell references.

Your agent can read a sheet, change cells, write formulas, build models and update assumptions. You can open the same sheet and edit it yourself.

Leave a comment on a cell to explain what needs changing. Your agent sees the cell reference and the instruction, then makes the change. Formulas recalculate as edits happen.

Import existing Excel files and export real `.xlsx` workbooks with formulas and formatting. Studio is not a full Excel replacement: the [function list](docs/FUNCTIONS.md) says what is covered, and an import reports anything it cannot carry over rather than silently dropping it.

---

## Templates and house rules

![The Templates view of the library: blank deck, blank sheet, shareholding pattern, investment return projection, blank doc and memo](docs/images/templates.png)

The best workspaces don't start from scratch every time.

Studio lets you create reusable templates for the documents and workflows you repeat.

Start with a built-in template, create one yourself, or give your agent an existing presentation or document and ask it to turn it into a template.

A template can carry:
- Document structure and layout.
- Default wording and formatting.
- Assets and design conventions.
- Instructions for what the agent should ask before starting.
- Rules the agent should follow when filling it in.

For example, create a template for your weekly investor update, monthly board deck or standard investment memo.

Your agent can use these templates whenever it creates a new document. On a hosted Studio, templates are shared across the workspace, so everyone starts with the same standards.

Templates are editable and versioned. You can also comment on a template and ask your agent to improve it.

---

## Humans and agents, working together

Studio is designed to work with the AI agent you already use.

It doesn't require a particular model or lock you into a single AI provider. If your agent can work with files in your workspace or connect over MCP, it can work with Studio.

Examples include Hermes, Grok Bot and dots, and any other agent that supports MCP.

### Bring your own agent

Your agent can:
- Create presentations, documents and spreadsheets.
- Read documents and inspect individual slides, blocks or cells.
- Read comments and respond to feedback.
- Add, update, move and delete content.
- Create and use templates.
- Run checks before marking work complete.
- Export finished work.

Studio provides the tools and context. Your agent decides how to use them to complete the task.

### Instructions that travel with the workspace

When you initialise a workspace, Studio creates instruction files for your agent:

- `AGENTS.md`, the instructions file that many agents read.
- `CLAUDE.md` and a skill file, for agents that read Claude-style instruction files.

These instructions describe how to create documents, use layouts, follow templates, record sources and handle feedback.

The rules are consistent across agents:

- Never invent facts.
- Record sources for claims and figures.
- Check the work before saying it is done.
- Never overwrite existing edits or comments.

The full guide is also available over MCP, so remote agents can access the same instructions without having the workspace files locally.

### Comments are actionable work

Comments in Studio aren't just annotations.

They're a way to delegate specific pieces of work to an agent, with the context attached.

A reviewer can point to a chart, paragraph or cell, explain what needs changing, and let the agent handle it. The agent can resolve the comment once the change is complete.

This makes review and revision part of the same workflow.

---

## Export to the formats everyone uses

![The Export menu on a spreadsheet: Excel, CSV, PDF, PNG images, Markdown and a web page](docs/images/export.png)

Your collaborators don't need Studio.

Export standard, editable files that open in the applications people already use.

| Format | Presentations | Documents | Spreadsheets |
|---|---|---|---|
| PowerPoint (`.pptx`) | Native, editable slides | — | — |
| Word (`.docx`) | — | Native, editable documents | — |
| Excel (`.xlsx`) | — | — | Formulas and formatting |
| CSV | — | — | Individual tabs |
| PDF | Slides | A4 pages | Spreadsheet tabs |
| PNG | One image per slide | One image per page | One image per tab |
| Markdown | Slide text and tables | Structured document | Tables |
| HTML | Standalone web page | Standalone web page | Read-only web page |

PowerPoint exports use real text boxes, tables, shapes and native charts wherever possible. Word exports preserve heading hierarchy, lists, tables, links and supported charts. Excel exports retain formulas, number formats, column widths and frozen rows.

Each export includes a report of anything that couldn't be carried over, so you know what changed during conversion.

You can also include comments when exporting, which is useful when handing a draft to someone else for review.

---

## Review your work from your phone

<p align="center">
  <img src="docs/images/phone-library.png" width="250" alt="The library on a phone">
  &nbsp;&nbsp;&nbsp;
  <img src="docs/images/phone-comment.png" width="250" alt="Commenting on a slide on a phone">
</p>

Studio works in a mobile browser.

> **Phone access needs a hosted Studio.** Your phone opens Studio at its web address, so it works when Studio is hosted online (see [Hosting Studio](#hosting-studio)). A Studio running only on your own computer isn't reachable from your phone.

Read documents, present slides, navigate your work and leave comments from your phone. The mobile interface uses a compact bottom bar, with menus for slides, document contents and spreadsheet tabs, and swipe navigation between slides.

Commenters can leave feedback on individual elements and read replies.

Full editing, slide reordering and the larger editing controls are designed for desktop screens.

---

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

---

## Why Studio?

Most document editors are built around the assumption that a person does the editing. Most AI interfaces are built around the assumption that you describe the work in a chat.

Studio brings the two together.

| | |
|---|---|
| **Edit in context** | Point to the exact slide, paragraph, block or cell that needs changing. |
| **Bring your own agent** | Work with the AI agent and model you already use. |
| **Work across formats** | Presentations, documents and spreadsheets share one library and review workflow. |
| **Keep control** | Review every change, maintain a history and restore earlier versions. |
| **Own your files** | Work with files on your computer or host Studio on your own infrastructure. |
| **Use standard formats** | Export editable PowerPoint, Word and Excel files. |
| **Make it yours** | Define your own templates, themes, layouts and workspace instructions. |

Studio isn't trying to replace your AI agent or lock you into another document format.

It's the workspace where you and your agent get the work done.

## Studio and Claude Docs

They solve different problems and either can be the right tool. This is what each says about itself; where the Claude Docs guidance says nothing, the cell says "not stated", and you should check it in Claude before quoting it. Read on 18 December 2026.

| | Studio | Claude Docs |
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

Claude Docs is the quickest way to write and share one document inside claude.ai. Studio is for people who make decks, documents and spreadsheets all the time, want them as files they own, want templates and house rules that every document starts from, and want an agent working on them through comments.

> **New here?** Ask the admin to add your email, open your studio's address, sign in with the emailed PIN, then open a deck (comment, edit or present, depending on your role). To work from your own computer instead, see Install below.

---

# Getting started

## Start working

```bash
mkdir my-workspace
cd my-workspace

studio init
studio open
```

Open the library in your browser. Start your agent in the same workspace and ask it to create a presentation, document or spreadsheet.

Your agent reads the workspace instructions and knows how to work with Studio.

## Updating

Studio can check for and install new releases.

```bash
studio update
```

Other options:

```bash
studio update --yes
studio update --check --json
studio update --auto off
studio update --checks off
```

Updates come from the latest GitHub release. They also refresh workspace instruction files, rebuild pages and show what's new.

Files you've edited are never overwritten. Updated instruction files are written alongside the existing ones with a `.new` suffix.

Your agent can check for updates at the start of a session, at most once a day. You decide whether to install them.

The update check makes a request to GitHub's public release page. It does not send information about you or your files.

---

# Connect your agent over MCP

Studio includes an MCP server that allows an AI agent to work with your workspace without needing direct access to its files.

Agents can create items, read documents, inspect comments, make changes, run checks and use templates.

There are two ways to connect.

## Local workspace

If your agent and Studio are running on the same computer, use a stdio MCP connection.

Add Studio as a local (stdio) MCP server in your agent's MCP settings, with these details:

```text
Name:      studio
Command:   studio
Arguments: mcp --workspace /path/to/workspace
```

Agents that read a JSON configuration file usually take the same details in this shape (key names vary between agents):

```json
{
  "mcpServers": {
    "studio": {
      "command": "studio",
      "args": ["mcp", "--workspace", "/path/to/workspace"]
    }
  }
}
```

Use these wherever your agent, for example Hermes, Grok Bot or dots, adds MCP servers.

No hosted server or additional sign-in is required.

## Hosted Studio

For a hosted instance, add its MCP endpoint as a remote (HTTP) server in your agent's MCP settings:

```text
Name: studio
Type: HTTP
URL:  https://studio.example.com/mcp
```

With OAuth support, your agent opens a browser for sign-in. You authenticate, review the requested access and approve the connection.

The agent receives its own token, and its activity appears in History as an agent.

For agents that cannot complete browser-based authentication, an administrator can issue:

1. A Cloudflare service token, consisting of a Client ID and Client Secret.
2. A Studio token, created using `studio token add`.

Example:

```bash
studio token add my-agent --scope write
```

The token scope determines what the agent can do.

Then add these HTTP headers to the same server entry:

```text
CF-Access-Client-Id:     <client id>
CF-Access-Client-Secret: <client secret>
Authorization:           Bearer <studio token>
```

Keep credentials in your agent's configuration, never in a repository.

An administrator can revoke a token at any time:

```bash
studio token revoke my-agent
```

### What agents can do

The MCP server exposes tools for:

- Creating and managing presentations.
- Reading and editing slides.
- Creating and managing A4 documents.
- Creating and editing spreadsheets.
- Reading and resolving comments.
- Creating and using templates.
- Running document checks.
- Exporting documents.
- Accessing workspace instructions and design information.

The complete agent guide is available as the MCP resource:

```text
studio://guide
```

Other resources include:

```text
studio://catalog
studio://template/<name>
```

---

# Hosting Studio

Studio can run locally or on your own infrastructure.

The hosted version provides a shared library, browser-based editing, user authentication, permissions, version history and remote MCP access.

The hosting implementation uses Cloudflare Access, scoped agent tokens, an audit log and cross-site request protection.

### Local or hosted?

| | Local Studio | Hosted Studio |
|---|---|---|
| Edit in the browser, comment, History, export | Yes | Yes |
| Where the files live | A folder on your computer | The server's workspace |
| How your agent connects | The files directly, or a local MCP connection | Remote MCP |
| Sign-in | None | Required (Cloudflare Access) |
| More than one person, with roles | — | Yes: viewer, commenter, editor, admin |
| Shared library and shared templates | Yours alone | Shared across everyone with access |

### Joining a hosted Studio

Ask the admin to add your email, open your Studio's address, sign in with the emailed PIN, then open an item. What you can do there (comment, edit or present) depends on your role.

Deployment instructions, including Docker and systemd configuration, are in:

[`deploy/DEPLOY.md`](deploy/DEPLOY.md)

Start the hosted instance using:

```bash
studio host
```

### People and permissions

Administrators can create users and assign roles:

```bash
studio user add EMAIL --role viewer
studio user add EMAIL --role commenter
studio user add EMAIL --role editor
studio user add EMAIL --role admin
```

Roles determine what people can do:

- **Viewer:** Read and present documents.
- **Commenter:** Review documents and leave comments.
- **Editor:** Make changes and manage content.
- **Admin:** Manage users, permissions and the workspace.

Access can also be scoped to individual decks.

The library records who created and last changed an item, whether that was a person or an agent. Version history lets you inspect and restore earlier versions.

---

# Developer reference

The following sections cover the underlying document model, CLI and extension points.

## CLI

Studio provides commands for building, serving, checking and exporting documents.

### Library

```bash
studio init
studio open
studio serve decks
studio library decks --out studio.html
```

### Presentations

```bash
studio new quarterly-review \
  --title "Quarterly Review" \
  --sections "Performance,Market,Outlook"

studio build decks/quarterly-review
studio serve decks/quarterly-review 8765
studio check decks/quarterly-review
studio export decks/quarterly-review
```

### Documents

```bash
studio new-doc product-memo --template memo
```

Available document templates include:

- `memo`
- `research-note`
- `report`
- `doc-blank`

### Spreadsheets

Studio supports spreadsheet creation and editing through its browser interface and agent tools, including formula evaluation, formatting, import and export.

### Help

```bash
studio --help
studio layouts
studio blocks
studio guide
```

## Presentation structure

A presentation is stored as structured JSON in a deck directory.

```text
decks/<name>/
  deck.json
  assets/
  edits.json
  comments.json
  deck.html
```

A `deck.json` contains:

```json
{
  "meta": {
    "title": "Quarterly Review",
    "theme": "default",
    "home": "contents"
  },
  "cover": {
    "layout": "cover",
    "props": {}
  },
  "sections": [
    {
      "tag": "performance",
      "name": "Performance"
    }
  ],
  "slides": [
    {
      "id": "revenue",
      "section": "performance",
      "title": "Revenue Growth",
      "layout": "blocks",
      "props": {}
    }
  ]
}
```

Slide order is determined by the list order. Page numbers, section ranges, summaries and indexes are computed automatically.

Slides use typed layouts and reusable blocks rather than arbitrary HTML wherever possible.

## Layouts, blocks, charts and diagrams

Studio provides a set of reusable layouts and components.

The `blocks` layout supports a vertical list of content blocks.

| Group | Components |
|---|---|
| Content | banner, note, lead, bullets, pills, image, cards, profiles, steps, step-list, versus-table, hbars, key-stat, panels, metric-columns, press-tiles, stat-rail, icon-label |
| Containers | split, column, divider, html |
| Charts | bar, column, hbar, line, area, pie, donut, waterfall, funnel, scatter |
| Diagrams | process, timeline, cycle, tree, matrix2x2, venn, hub, nested, matrix |

Charts are generated from structured data and use the active theme's colours and type scale.

Example chart:

```json
{
  "type": "chart",
  "chart": "bar",
  "categories": ["2023", "2024"],
  "series": [
    {
      "name": "Revenue",
      "values": [12, 38]
    }
  ],
  "prefix": "$",
  "suffix": "M",
  "source": "Company MIS"
}
```

Example diagram:

```json
{
  "type": "diagram",
  "diagram": "process",
  "steps": [
    {"label": "Source"},
    {"label": "Screen"},
    {"label": "Invest"}
  ]
}
```

Data can be supplied inline or loaded from a CSV file:

```json
{
  "data": "file:sales.csv"
}
```

Use `studio layouts` and `studio blocks` to inspect the available components.

### Adding a layout

Add a Python function in `layouts/` and register it using the `@layout` decorator.

```python
@layout(
    "my-layout",
    doc="Description of the layout",
    props={}
)
def my_layout(props):
    return {"body": html}
```

The layout becomes available to the presentation builder.

## Checking presentations

Use:

```bash
studio check decks/<name>
```

Studio checks documents before they're shared.

Checks include:

| Category | Examples |
|---|---|
| Rendering | Build errors, broken images |
| Structure | Missing titles, invalid references |
| Charts | Invalid data, mismatched series, missing sources |
| Layout | Text overflow, title wrapping, type-scale violations |
| Content | Placeholder text, missing sources |
| Collaboration | Unresolved comments, stale edits |

Options:

```bash
studio check decks/<name> --static
studio check decks/<name> --render
studio check decks/<name> --json
studio check decks/<name> --strict
```

The command exits with a non-zero status when errors are found, making it suitable for scripts and CI workflows.

## Version history and changes

Studio records edits and comments separately from the original document structure.

With a local server, changes are saved to the workspace. When opened from a static file or an unwritable host, browser changes can be downloaded and imported.

```bash
studio export decks/<name>
```

The browser also provides download and import options for changes.

Slide operations are available from the interface and command line:

```bash
studio slides <deck-dir> move ID --after ID
studio slides <deck-dir> dup ID
studio slides <deck-dir> delete ID
studio slides <deck-dir> add --after ID --title "New Slide"
```

Slide identity is preserved, so comments and edits remain attached to their original slides when the order changes.

## License

Copyright (C) 2026 Osborne Saldanha.

Studio is free software released under the [GNU Affero General Public License v3.0](LICENSE) (AGPL-3.0-only).

You can use, modify and distribute Studio under the terms of the license. If you run a modified version as a service for other people, you must offer those users access to its corresponding source code.
