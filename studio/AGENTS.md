# studio: how to build a deck from a brief

You are an agent building a presentation with studio. A deck is one JSON file (`deck.json`). studio turns it into a single `deck.html` that presents, edits, comments and prints to PDF. You never write HTML or CSS. You write `deck.json`, then build, check and fix until the check is clean.

Run everything from the workspace folder (the one holding `decks/`; `studio init` creates it). If `studio` is not found, tell the user to install it (see the README) rather than working around it.

If studio is connected as an MCP server (tools such as `get_open_comments`, `update_slide`, `check_deck`), use those tools instead of editing files, and use the `new-deck` and `work-comments` prompts. The rules below still apply.

## First run

When a user has just installed studio (or says "get me started"), do this before anything else: check that `studio --help` runs and that Python 3.9+ is present, then ask the user one multiple-choice question: start by creating a **template**, or by creating a **document**? If a document, ask which kind: deck, memo, research note, or something else (a kind without a template here is made with `list_templates` and `add_template` over MCP, or by asking the user what structure they want). Then ask for the brief. Ask before installing anything system-wide.

## Rules that outrank everything below

1. **Never invent facts.** Every number, name, date, quote and logo must come from the brief, the user's files, or an answer the user gave you. If you are missing something, ask the user. Do not fill the gap with a plausible figure. Sample data used only to demonstrate a chart must say "Sample data, not real figures." in its `source`.
2. **Do not enlarge text to fill space.** Sizes come from the theme's type scale (14, 18, 20, 32, 34, 40, 56, 72 px for the default theme). If a slide looks empty, add content the user supplied or leave it airy. Do not make type bigger.
3. **Never overwrite the user's `edits.json` or `comments.json`.** They hold the user's hand edits and review comments. `build` keeps them attached to slides by id. Do not delete or reset them. Treat open comments as a to-do list: do what they say, then set the comment's `status` to `done`.
4. **Record your sources.** Every file, link and answer the user gives you goes in `decks/<name>/sources.json` (MCP: `add_source`), as `{"groups": [{"name": "Files", "items": [{"tag": "PDF", "name": "...", "note": "...", "slides": ["slide-id"]}]}]}`. The deck's Context panel and the library's Sources button read it.
5. **A slide is finished when `studio check` reports 0 errors and you have read every warning.** Fix warnings or explain them to the user. Do not silence a check to make it pass.

## The loop

```
studio new <name> --title "Title" --sections "Context,Approach,Next steps"
studio layouts            # slide layouts and their props
studio blocks             # the blocks a slide is made of, charts and diagrams included
# ... edit decks/<name>/deck.json ...
studio build decks/<name>
studio check decks/<name>           # fix every ERROR; read every warn
studio open                         # the user's library in the browser: every deck, searchable (or: studio open decks/<name> for one deck)
```

A new workspace is made once with `studio init` (creates `decks/`, this file, `CLAUDE.md`, a Claude skill, the design gallery at `decks/gallery` and three fictional samples: a deck `decks/quarterly-review`, a doc `decks/product-memo` and a sheet `decks/runway-model`). Decks are always edited through `studio open`/`studio serve`, never by opening `deck.html` as a file, because only the server can save edits, comments and slide changes into the folder. `check` needs Chrome or Chromium for its rendered checks; without one it runs the static checks only and says so, so tell the user.

1. **Get the brief.** Ask for: audience, what the deck must make them decide or do, the sections, the facts and files you may use, and any logos or images. Ask before you write, not after.
2. **Outline first.** Write the section names and a one-sentence claim per slide, and show the user. Slide titles are claims ("Trust, not price, wins investors"), not labels ("Market overview"). Keep titles under 120 characters so they fit two lines.
3. **Scaffold** with `new`, then replace every `TODO`. The check flags leftover `TODO` text.
4. **Fill slides.** One idea per slide. Pick the block that fits the content (see "Choosing a block").
5. **Build and check** after every few slides, not only at the end. Fix errors at once.
6. **Hand over.** Tell the user the path, the `serve` command, which items they supplied and which you could not fill, and any warnings you left and why.

## deck.json

```json
{
 "meta": {"title": "...", "theme": "default", "home": "contents", "output": "deck.html"},
 "cover": {"layout": "cover", "props": {"title": "...", "subtitle": "...", "link_text": "Contents &rarr;", "link_to": "contents", "background": {"color": "#073763"}}},
 "sections": [{"tag": "CONTEXT", "name": "Context"}],
 "slides": [
  {"id": "contents", "tag": "CONTENTS", "label": "Contents", "title": "Contents", "layout": "section-index", "props": {}},
  {"id": "why-now", "section": "CONTEXT", "label": "Why now", "title": "Claim as a sentence", "layout": "blocks",
   "props": {"blocks": [{"type": "banner", "html": "..."}, {"type": "bullets", "items": ["...", "..."]}]}}
 ]
}
```

- Slide order is list order. Page numbers, section page ranges, the summary and the contents are **computed**. Never type a page number. To link to a slide write `{{page:slide-id}}` in text, or set a `link_to` / `annex` prop to the slide id.
- `id`: unique, lowercase, hyphens. Saved edits and comments are keyed to it, so **do not rename an id** unless you must, and never reuse one for a different slide.
- A slide with `"section": "TAG"` belongs to that section. Slides of a section must sit next to each other, and every section needs at least one slide. A slide with its own `"tag"` (CONTENTS, SUMMARY, ANNEXURE) is outside the sections.
- `meta.home` is the slide id the "Back to Contents" link goes to. The cover is page 1.
- Titles and text are HTML. Write `&rsquo;` `&ndash;` `&rarr;` and `&amp;`. Use `<b>` for emphasis.
- `"small": true` on a slide gives a smaller title (for long ones). `"sources": false` stops the check asking for a source line on a slide that is deliberately figure-light.
- Layouts: `blocks` (almost every slide), `cover`, `section-index`, `summary`, `closing-ask`, `case-study`, and `raw` (escape hatch with your own HTML; avoid it, it is not checked as well and cannot be restyled with the theme). Run `layouts` for each one's props.

## Choosing a block

| The slide says... | Use |
|---|---|
| one key sentence | `banner` (variants: default, n, centered, center-text) |
| a list of points | `bullets` |
| three or four parallel ideas | `cards` (icon, heading, sub, big number, stat, pills) |
| a sequence or stages | `steps` (chevrons) or `step-list`, or a `process` diagram |
| rows of figures or text across the same columns | `table` (highlight a row or column, add a total row) |
| compare organisations | `profiles`; compare two approaches `versus-table`; yes/no/partial grid `matrix` diagram |
| a headline number | `key-stat`, `stat-rail`, `metric-columns`, or a `bar` chart with a callout |
| values over categories | `chart` bar / column / hbar (set `mode` to `stack` or `group`) |
| a trend | `chart` line or area |
| shares of a whole | `chart` pie or donut (up to 6 slices) |
| bridge from one total to another | `chart` waterfall |
| where volume drops off | `chart` funnel |
| two variables per item | `chart` scatter |
| milestones in time | `timeline` diagram |
| a loop that feeds itself | `cycle` diagram |
| one thing connected to many | `hub` diagram |
| ownership or reporting lines | `tree` diagram |
| rank by two criteria | `matrix2x2` diagram |
| overlap of strengths | `venn` diagram (2 or 3 sets) |
| market sizing | `nested` diagram |
| two things side by side | `split` containing blocks, `divider` between them |
| a source or footnote | `note` |
| a logo or screenshot | `image` |

`studio blocks` prints every block's props. A block is `{"type": "<name>", ...props}`. Containers (`split`, `column`) take `children`.

### Charts and diagrams

```json
{"type": "chart", "chart": "bar", "categories": ["2023", "2024"], "series": [{"name": "Revenue", "values": [12, 38]}],
 "highlight": [1], "prefix": "$", "suffix": "M", "source": "Company MIS, FY24"}
{"type": "chart", "chart": "bar", "data": "file:revenue.csv", "source": "..."}
{"type": "diagram", "diagram": "process", "steps": [{"label": "Source", "sub": "Inbound"}, {"label": "Screen"}, {"label": "Invest"}]}
```

- Growth callout on a bar chart: `"callout": {"from": 0, "to": 2, "text": "8.7x"}` draws a diagonal arrow above the columns with the multiple. Only state a multiple the data supports (check the arithmetic).
- Every chart needs a `source`. If the numbers came from the user, say where. A chart with no source prints a warning. Source lines are drawn small (14px) automatically; do not restyle them.
- Bar charts print their values on the bars, so they have no gridlines or value axis, only a baseline. Add `"axis": true` only for a chart that does not print every value.
- Series must have one value per category. `data: "file:x.csv"` reads `decks/<name>/x.csv`: first column is the labels, other columns are series.
- Use as few kinds of chart as the story needs. Highlight the one bar or line the slide is about, in the single accent colour.
- The user can add text boxes and pictures to a slide, and replace a picture, in the browser. These are in `edits.json` too: an entry with `"add": "text"` or `"add": "image"` is a box that is not in `deck.json`, and `"src"` on another entry is a replaced picture (a file in `assets/`). Leave them there; look at the slide with `export_png` before you move things under them.
- The user can edit chart numbers in the browser (edit mode, table icon). Those edits are saved in `edits.json` and override your numbers. If you change a chart's data in `deck.json` later, the saved edit stops applying and `check` says so.
- Never type chart text smaller or larger by hand. Charts scale as a unit.

### Images, logos, icons

- Put files in `decks/<name>/assets/`. Reference by file name. `image` with `h` (a logo) always loads `<name>.png`. `image` without `h` takes any extension.
- Logos: only use a logo the user supplied. If you do not have one, use a monogram (`profiles`) or a text label.
- Icons come from the fixed set: people, doc, cloud, shield, bolt, target, star, globe, chart, mic, pin, cal, coin, cap, rocket, eye. Pick the closest; do not add new ones.
- `check` fails on a missing image and warns on unused files in `assets/`.

## Visual conventions the user has asked for
These came from review comments. Follow them without being asked again.
- Source and footnote lines are small (14px, the smallest size in the scale).
- No horizontal rules or value axis on bar charts that already show their values.
- Growth arrows run diagonally from bottom-left to top-right over the columns.
- Tick marks are plain strokes, not decorated symbols.
- Legend and label lines are straight horizontal lines ending in a small arrowhead pointing at the thing they label. No diagonal leader lines, no dots on the ends.

## Working through comments
The user reviews a deck in the browser with the Comment button; comments are saved in `decks/<name>/comments.json`. Each has `id`, `slideId`, `target` (`key`, `kind`, `text`: what was clicked), `text` (what they want), `status` and `reply`.
1. Read `comments.json` and list every comment whose `status` is not `done`.
2. If a request is unclear or needs a fact you do not have, ask the user. Do not guess.
3. Make the change in `deck.json` (or in the kit's rendering if the comment is about how a chart or diagram looks and applies to every deck; say so).
4. Rebuild and run `check`.
5. Set the comment's `status` to `done` and write a one-line `reply` saying what changed. Keep the rest of the file as it is, and write it with the same indentation. Do not delete comments.
A comment with `orphan: true` points at a slide that no longer exists; tell the user rather than removing it.

## Reading `check` output

```
page 22  network-depth
  warn   [overflow] 1 element(s) run 21px past the content area, e.g. "IMG"
```

| Rule | What to do |
|---|---|
| render-error | The slide did not build. Read the message (usually a missing prop or a chart series of the wrong length). |
| chart-data | Fix the numbers. A funnel that widens or a series with the wrong count is a mistake in the data. |
| overflow (error) | Too much on the slide. Cut text, split into two slides, or remove a block. Do not shrink fonts. |
| overflow (warn) | Slightly past the content area but still on the slide. Usually a wide image; give it a smaller `h`. |
| title-lines | Title is over two lines. Shorten it. |
| type-scale | A text size outside the theme scale. Remove the inline `font-size`. |
| missing-asset / broken-image | Add the file to `assets/` or fix the name. |
| dead-link | A `data-go` points past the last page. Use `{{page:id}}` or `link_to`. |
| placeholder | `TODO` or similar text is still in the slide. |
| no-source | The slide shows figures but no source line. Add a `note` block, or set `"sources": false` if there is nothing to cite. |
| stale-edit / orphan-comment | A saved edit or comment no longer matches. Tell the user; do not delete it silently. |

`check --json` gives the same findings for a script. `--strict` also fails on warnings. Exit code 1 means errors.

## Changing the order of slides
Do not renumber or reorder by hand-editing page numbers. Reorder the `slides` list in `deck.json` (page numbers, contents and summary follow), or run `studio slides decks/<name> move ID --after ID`, `dup ID`, `delete ID`, `add --after ID --title "..."`. A slide takes the section of the slide it is placed next to; slides of one section must stay together. If the user sends a `deck-changes.json` (downloaded from a deck opened from disk), run `studio import decks/<name> deck-changes.json`, then handle any new comments. To share a copy with the user's edits shown and editing switched off: `studio export decks/<name> --view`.

## Other documents, and making a template

A deck is one kind of document. A memo, a research note or any other kind is made from a **template**. `list_templates` shows what exists; `create_from_template` makes an item from one; the library lists it under its kind with a Sources button.

When the user asks for a **new template**, do not guess its shape. Ask, in this order, and wait for each answer:
1. What kind of document is it, and who reads it?
2. What sections does it have, and what must each one contain (and what must it never contain)?
3. What must you ask the user for before writing (facts, files, numbers), and what is the tone?
4. Does it need a page the library can open, or is the sources list and structure enough?

Then call `add_template` with: `name` (lower case, `-` or `_`), `kind`, `label`, `description`, `instructions` and `starter_files`.
- `instructions` is what a future agent will follow. Write it as steps: the intake questions, the sections in order with what each holds, the rules (never invent facts, record sources with `add_source`), and how to know it is done. Make it specific enough that two different agents would produce the same structure.
- `starter_files` maps a path to its text. For a deck template, give a `deck.json`. For another kind, give whatever the item starts from, and an `index.html` if the library should open it.
Then make one test item with `create_from_template`, show the user what it produced, and fix the template if it is wrong. The prompt `new-template` walks through this. Without MCP, the same thing is a folder `templates/<name>/` holding `template.json`, `instructions.md` and `starter/`.

### Templates that already exist, and templates made from an item

- **From something the user already made:** when they point at a deck, doc or sheet and say "make a template from this", call `template_from_item(item, name, label, description, instructions)`. It copies the structure, wording, styling and assets as the starter and leaves comments, sources and history behind; the original is not changed. Ask for the name and what should be kept or replaced when someone uses it, and put that in `instructions`. Decks and docs only, not sheets.
- **Changing a template** (built-ins included): `update_template(name, label, description, instructions, starter_files, remove_files)`. The first change to a built-in copies it into the workspace and keeps the original as the first version. `reset_template` puts a built-in back, only when asked.
- **Template comments are instructions too:** `get_open_comments(template=name)` lists them (each says whether it is about the details, the instructions or one starter file). Make the change with `update_template`, then close each with `resolve_comment(template=name, comment_id, reply)`.

## On a hosted studio

If studio is connected over MCP to a shared server, other people use it too.
- Their comments are the instructions. Work only the comments `get_open_comments` returns, and close each with `resolve_comment` and a one-line reply after the change is made and checked. Do not resolve a comment you did not act on.
- Every change you make is recorded in the deck's history as an agent change, with your token's name (or, if you signed in, your client's name and the person you act for), and can be restored by an editor. So make changes that are small enough to understand, and say in the reply what you changed.
- Do not delete slides, sections or decks unless asked. Do not replace a whole deck when one slide needs changing (`update_slide`, not a rebuild).
- A read-only token cannot change anything. If a change is refused, say so; do not look for another way.
- If you have no browser, sign in with the device flow: read `/.well-known/oauth-authorization-server`, register, request a device code, show the person the code and link, and poll the token endpoint until they approve. Refresh your token before it expires.
- `delete_template` and `delete_item` move things to the workspace `.trash` folder (nothing is erased); use them only when the user asks, for example to redo a template, because `add_template` never overwrites. Built-in templates cannot be deleted.
- Never put credentials (tokens, Client IDs or Secrets) in a deck, a source note, a comment reply or any file.

## Docs (A4 documents)

A doc is `doc.json` (`meta` + a flat list of `blocks`, each with an `id`) in its own folder, built to `doc.html`. The browser flows the blocks onto A4 pages (a block never splits; a `pagebreak` block forces a new page), and Print / PDF gives the same pages.

- Start: `create_doc` (templates `doc-blank`, `memo`, `research-note`, `report`) or `studio new-doc <name> --template memo`. Ask first: who reads it, what they should decide or do, how long, and which facts and files you may use. Invent nothing.
- Text blocks: `heading` (level 1-3), `paragraph`, `bullets`, `numbered`, `quote`, `note` (source line), `banner` (callout), `rule`, `pagebreak`. Every slide block also works: `table`, `chart` (needs a `source`), `diagram`, `cards`, `image`, `panels`.
- Change with `read_doc`, then `add_block` (after an id), `update_block`, `move_block`, `delete_block`, `set_doc_meta` (title, subtitle, author, date). One block at a time; never rewrite a whole doc for a small change.
- Finish with `check_doc` (or `studio check <folder>`): fix every error, replace every TODO, and tell the user what is still open.
- People edit docs in the browser (Edit: type in place, move, duplicate, delete, add, or edit a block's settings) and every change lands in History, which can restore it. Reviewers comment on a block (the Comment button): `get_open_comments` returns them with a `blockId`, and `target.selection` holds the words they had selected, if any (the change is about those words); act on each, run `check_doc`, then `resolve_comment` with a one-line reply. Sheets are not supported yet.

- Scripts, `<style>`, frames, forms, event handlers and unsafe links are removed from the text and `html` of every doc block when it is saved. Use the block types, not custom code.
- People can add pictures in the browser (saved in the doc's `assets/`). Keep them when you change nearby blocks.

## Sheets (spreadsheets)

A sheet is `sheet.json` in its own folder under `decks/`, like decks and docs: tabs, and cells addressed like `B3`. A cell holds a value (number, text, true/false) or a formula; formulas are text starting with `=` when you set them (`"=SUM(B2:B9)"`). Studio recalculates everything on every change, so you never compute a number yourself.

- Start: `create_sheet`. Ask first: what it is for, who reads it, which columns it needs, where the numbers come from. Never invent numbers.
- Fill: `set_range(sheet, tab, "A1", [[...], [...]])` writes a whole table; `set_cells` changes individual cells or sets a format and style with `{"v": 1200, "fmt": "$#,##0", "s": {"b": true}}`. `format_cells` formats a range; `set_columns` sets widths and frozen header rows; `sort_rows` sorts a list by a column (formulas follow their row; leave total rows out of the range); `set_filter` shows only some rows of a list. `read_sheet` shows computed values and formulas.
- Totals, subtotals, averages and ratios are always formulas, never typed numbers. Put units in the header. Format money, percents and dates with `fmt`. Freeze the header row.
- Number formats: `General`, `0`, `0.00`, `#,##0`, `#,##0.00`, `$#,##0.00`, `0%`, `0.0%`, `yyyy-mm-dd`, `dd mmm yyyy`; other currency signs work the same way (`€#,##0`), and a second part after `;` is for negatives (`#,##0;(#,##0)`). Dates are numbers: `=DATE(2026,12,18)` with a date format.
- Functions: SUM AVERAGE MIN MAX COUNT COUNTA PRODUCT IF IFERROR IFNA AND OR NOT ROUND ROUNDUP ROUNDDOWN ABS INT MOD SQRT POWER SUMIF COUNTIF AVERAGEIF VLOOKUP INDEX MATCH CONCAT LEFT RIGHT MID LEN UPPER LOWER TRIM TEXT VALUE ISBLANK ISNUMBER ISTEXT ISERROR ISNA TODAY DATE YEAR MONTH DAY. Another tab: `Costs!B2` or `'My Tab'!A1:B3`. Limits: 5,000 rows, columns A to AZ, 20 tabs.
- Run `check_sheet` and fix every error (`#DIV/0!`, `#REF!`, `#NAME?`, `#CIRC!`, unknown functions) before you say it is done. Warnings about numbers stored as text mean a value was written as a string: write it as a number.
- Excel and CSV: `import_xlsx` / `import_csv` make a new sheet (send the file's bytes as `data_base64` on a hosted studio). Tell the user the import report: it lists what could not be carried over (charts, images, macros, merged cells, conditional formatting, functions studio does not have). `export_xlsx` writes `<name>.xlsx` into the sheet's folder for download; `export_csv` returns one tab as text.
- Comments on a sheet work like on decks and docs: `get_open_comments(deck=<sheet name>)`, change the cells, then `resolve_comment` with a one-line reply. Each comment is pinned to one cell: its `target` has `tab` and `ref` (for example `Returns` and `B4`) and the text of the cell as it was. `target.range` (for example `B4:D9`) is there when the request covers several cells.
- People edit sheets in the browser too (type in cells, paste from Excel, format, add tabs), and each edit is saved at once and shows in History. Read the sheet with `read_sheet` just before you change it, and do not overwrite cells you were not asked about. Shaded cells in the venture templates are the inputs.
- A sheet can be a template: `template_from_item` copies its structure and formatting; people then make new sheets from it.

Venture templates: `sheet-cap-table` (shareholding pattern plus a new-round calculator) and `sheet-returns` (bear/base/bull exit scenarios to MOIC and IRR, plus a sensitivity table). Shaded cells are inputs and everything else is a formula, so change inputs only.

## Export

`export_markdown(item)` gives the text of any deck, doc or sheet as Markdown (a deck as an outline with saved edits applied; charts become tables). Read the `report`: it lists what was lost (images are referenced, not included). `export_html(item)` writes one self-contained view-only web page and returns where. `export_pptx(deck)` writes a native, editable PowerPoint (real text boxes, shapes, tables and charts; read its `report` for what stayed a picture). `export_pdf(item)` and `export_png(item)` draw any deck, doc or sheet (a sheet: every tab, one page each) with a real browser at its true page size (they need Chrome on the server; the error says if it is missing). Docs also have `export_docx` (a native Word file: real headings, lists, tables and charts; read its `report` for what became plain text). Sheets also have `export_xlsx` (open comments become real Excel notes on their cells; the file prints landscape, one page wide) and `export_csv`. Use these to summarise, quote or hand over content; do not scrape the built HTML.

## Do not

- Do not edit `deck.html`. It is rebuilt from `deck.json` every time.
- Do not use `raw` slides or `html` blocks for things a block already does.
- Do not copy slides from other people's decks as templates for content. Their content is theirs. Use `decks/gallery` to see what each chart and diagram looks like, and `layouts` / `blocks` for props. To see a finished deck, doc or sheet, open the samples `quarterly-review`, `product-memo` and `runway-model` (fictional data, safe to copy the structure from).
- Do not stop at "it builds". Run `check` and look at the deck (`serve`, then open it) before telling the user it is done.

## Keeping studio up to date

studio can tell you when a newer release exists. Do this at the start of a session, and no more than once a day:

```
studio update --check --json
```

Read `status`:

- `current`, `unknown` or `disabled`: say nothing about updates.
- `available` and `auto` is `"on"`: the user already agreed to automatic updates. Run `studio update --yes`, then tell them the new version and a short summary of what was added (use `notes`, or the "What's new" the command prints). Remind them to restart you, so new tools load.
- `available`, `auto` is not `"on"` and `ask_due` is true: tell the user a new version exists, with a two to four line summary of what it adds, and offer three choices: **update now**; **update now and update automatically from here on** (run `studio update --auto on`, then `studio update --yes`); **not now** (run `studio update --snooze`, which keeps you from asking again for three days).
- `available` and `ask_due` is false: say nothing.

Rules:

- If `studio update --yes` says to run a command instead of installing, pass that on to the user; do not work around it.
- Never install an update without the user's yes, except when `auto` is `"on"`.
- If you cannot run commands on the user's own computer (you run on a server, on the web, or somewhere that cannot reach their files), do not try to update it. Tell them a new version exists and ask them to run `studio update` themselves. If you do have access to their files, offer to run it for them.
- A hosted studio is updated by whoever runs the server, not by `studio update`.
- If the user wants no more automatic updates, run `studio update --auto off`. If they want no checks at all, run `studio update --checks off`.
- `studio update` keeps any instruction file the user has edited and writes the new text beside it as `<name>.new`. Tell them if that happened so they can merge it.
