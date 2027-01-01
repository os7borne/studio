# Changelog

## Unreleased
- **Folder addresses:** opening a document's folder (such as `/my-deck/`) now opens the document. Before, it showed a plain list of its files. Other folders answer "not found".

## 0.4.0
- **Docs, typing:** Enter starts a new paragraph (or bullet) and Shift+Enter a new line, Backspace at the start joins a block to the one above, Enter on an empty bullet leaves the list, and the arrow keys move from block to block. A save that fails is sent again with the next change.
- **Docs, tables:** click any cell to type in it, Tab and Enter move between cells, and a Table list in the top bar adds and deletes rows and columns.
- **Docs, paste:** text from Word, Google Docs or a web page keeps its headings, lists, tables, bold, italic and links, and leaves its fonts, sizes and colours behind.
- **Docs, pictures:** insert one from the top bar or the Add menu, or paste it. The bar above a picture replaces it or changes its size.
- **Decks, saving:** changes save by themselves a moment after you make them, and the Save button is gone. Only what you changed is sent, so two open tabs no longer overwrite each other, and a save that fails is sent again. Cmd or Ctrl S saves at once.
- **Decks, text boxes and pictures:** add either from the top bar, or paste a picture. Move, resize, delete and undo work as they do for every other box, and they carry into PowerPoint, PDF, Markdown and the web page. The bar above a picture has a button that replaces it.
- **Decks, copies:** duplicating a slide now keeps the edits made on it by hand. Before, the copy went back to the slide as it was built.
- **Decks, web page export:** pictures you moved, resized or deleted stay that way in the exported page. Before, they went back to where they were built.
- **Sheets, filter:** a Filter button puts a funnel on each heading of a list; tick the values to show. Hidden rows are skipped by the arrow keys, by copy and paste, by formatting and clearing, and by the Sum readout. Formulas still count them. Filters go to Excel and come back from it.
- **Sheets, sort:** lists with formulas can be sorted. Each formula keeps pointing at its own row; a list whose formulas use its other rows, such as a running total, is refused with the reason. With one cell selected, Sort now takes the list around it and keeps its heading on top.
- **Sheets, formats:** Paint format copies the look of cells onto others. New number formats: euro, pound, rupee, yen, negatives in brackets and "31 Dec 2026". Formats with a part for negatives are now shown properly, and brackets survive an Excel import.
- **Agents:** `sort_rows` and `set_filter` for sheets.
- **Ask agent:** a button in the top bar of docs, decks and sheets that leaves a request for your agent on what you have selected (the words, the text box or the cells). It is an ordinary comment, so the agent finds it with `get_open_comments`.
- **Top bar:** tools that are rarely needed, or that do not fit the window, sit under More instead of running off the edge.
- **Safety:** text saved into docs, and text typed into slides, is cleaned on the server: scripts, event handlers, frames and unsafe links are removed. Formatting stays.

## 0.3.4
- **Library, "Changed" time:** a sheet no longer looks freshly edited after an update or a deploy. Rebuilding a sheet's page to catch up with newer code used to rewrite `sheet.json` and move its time to now, which put every sheet at the top of the list. A rebuild now leaves the file alone when nothing changed, and keeps the sheet's real last-changed time when it did.
- **Library, pictures:** the library no longer waits for the first-page pictures of docs, sheets and decks to be drawn. It opens at once, draws any missing or out-of-date picture in the background one at a time, and the page swaps each one in as it is ready.

## 0.3.3
- **Docs, no more reloads:** moving, duplicating, deleting, adding, replacing or retyping a block (and Undo and Redo) now updates the open page in place. The page keeps its scroll position, and a block you move stays where your eye was. If the page cannot apply a change it still reloads, and it now returns to where you were once fonts and images have loaded, not to the top.
- **Docs, view and edit:** switching between them now eases. The page makes room for the tool bar gradually, the tool bar and the bottom bars fade in, and rebuilding the pages no longer jumps the scroll. Reduced-motion settings turn the animation off.
- **Decks, no more reloads:** adding, duplicating, deleting and moving slides updates the open page in place. Only the slides that changed are sent (the new slide, and the contents and later slides whose page numbers moved). Edit mode, the slide rail and its scroll position stay, and the page moves to the slide you worked on. Undo history is cleared after a slide change, as the reload did before.

## 0.3.2
- **npm:** `npm install -g studio-work` (Python 3.9 or newer is still needed). On an npm install, `studio update` tells you the commands to run.

## 0.3.1
- **Homebrew:** `brew install os7borne/tap/studio-work`. On a Homebrew install, `studio update` tells you the commands to run.

## 0.3.0
- **Install from PyPI:** studio is published as `studio-work` (the command is still `studio`), so `pipx install studio-work`, `uv tool install studio-work` and `uvx studio-work` work without git. `studio update` now installs with the tool you used. An older pipx or uv install needs one reinstall; studio prints the command.
- **Tool bar:** edit mode now has a light tool bar across the top, inside the blue frame, built once and shared by every kind of document.
  - **Docs:** a block type menu (paragraph, headings 1 to 3, quote, bulleted and numbered list), Bold, Italic, Underline, Link (Ctrl or Cmd K), the list buttons and Clear formatting. The tools match the text you have selected and keep your selection while you use them. Links accept web, mail, phone and page links only.
  - **Sheets:** the formatting tools moved up from the bottom pill: Undo, Bold, Italic, fill and text colour, remove colour, Align, Freeze and Number format. The pill keeps Studio, Comment, Export and View.
  - **Docs, more:** Undo and Redo buttons at the start of the bar. They undo your typing in the block you are in, then any change to the document (move, delete, add, turn into a list). They are kept for the tab, so a reload does not lose them.
  - **Decks:** the bar now shows in edit mode with Bold, Italic, Underline, Link and Clear formatting for the text box you are in; the slide makes room for it.
  - **Save status:** the right end of the top bar shows Saving…, then ✓ Saved (it fades after a moment), or Not saved if it failed. Docs and sheets save on every edit; in decks it reads ● Unsaved changes until you press Save.
  - **Decks, Undo and Redo:** the top bar has them too, up to 30 steps of text, size and position changes (kept until the page reloads). An undone change still counts as unsaved until you press Save.
  - **Streamlined bars:** in decks, Save and Reset edits moved from the bottom pill to the top bar, next to the save status, and Undo delete went away because Undo now covers deleting a box. Decks and docs now have Export in the edit bar, as sheets already did, and the way back to viewing is called View in all three (it was Present in decks).
  - **Sheets, Redo:** the top bar has a Redo button next to Undo (Cmd+Shift+Z still works). The sheet's dropdowns (Align, Freeze, Number format) and colour buttons are now built by the shared bar as ordinary items, so docs and decks can use them too.
  - **Align and Text colour (docs and decks):** a colour button and an Align list in the top bar. In docs, Align is per block (paragraphs, headings and quotes can be left, centre or right, and it carries into the Word file) and colour is applied to the selected words as a hex colour the Word file reads. In decks both apply to the selected text and are kept with the text box; the PowerPoint export carries them.
  - **Docs text extras:** Strikethrough, Superscript, Subscript, Highlight and Indent / Decrease indent in the top bar. Highlight and strike-through carry into the Word file; indent is per block (paragraphs and quotes, up to four steps) and carries into Word too.
  - **Decks, font size and lists:** a Size list (12 to 64) for the selected text and bulleted and numbered list buttons. The PowerPoint export carries the sizes; lists come out as plain lines, without bullets or numbers.
  - **Sheets, formatting:** Underline (Cmd or Ctrl U), Wrap text, Borders (all, outer, top, bottom, none) and More / Fewer decimals in the top bar. All of them carry into the Excel export and come back on import.
  - **Sheets, structure:** a Rows & columns list (insert row above or below, insert column left or right, delete row, delete column) and a Sort list (A to Z, Z to A) in the top bar. Formulas on every tab follow the cells they pointed at, references to deleted cells become #REF!, column widths and comment pins move with their columns, and Undo and Redo cover all of it. Sorting needs plain values: a range with formulas is refused, because moving them would change what they refer to.
  - **Links:** pasting a web address over selected text turns the text into a link, in docs and decks.
- **Docs:** only the block under the pointer shows its bar and outline, one at a time (before, the bar could stay on several blocks while the pointer moved). The light dashed boxes around every block are gone; a block outlines only when you point at it.
- **Docs:** the bar above a block in edit mode is redesigned: a navy bar with line icons (move up, move down, duplicate, edit all settings, delete) and a blue Add block button. Each icon shows its name when you hover it or tab to it, and the bar stays reachable for a moment after the pointer leaves the block.

## 0.2.5
- **Sheets:** select two or more cells and a readout at the right of the tab bar shows Average, Count, Sum, Min and Max (and how many of the cells are numbers when some hold text), like the status bar in Excel. It adds up the real values, not the rounded text on screen.

## 0.2.4
- **Speed:** the library page loads faster on a hosted Studio. Cover pictures are now kept by the browser, with a new picture fetched whenever an item changes, and the page and library list are sent compressed.

## 0.2.3
- **Edit mode:** the viewport is now framed in edit mode, with a margin, a rounded blue outline and a small EDITING tag, on decks, docs and sheets. The frame eases in and out when you switch modes (no motion if your system is set to reduce motion), and is hidden when printing and on phones. View mode is unchanged.

## 0.2.2
- **Project:** Studio now has a website at workwithstudio.app, with a read-only demo, and the README links to it. No changes to the app itself.

## 0.2.1
- **Sheets:** a Freeze control in the edit toolbar (none, 1 to 3 rows, 1 column, or 1 row and 1 column), with undo. A frozen row now keeps its row number in view while the rows below scroll.

## 0.2.0
- **Updates:** `studio update` checks for a newer release and installs it, refreshes the agent instruction files without touching ones you edited, rebuilds your pages and prints what is new. Your agent can offer the update, or update automatically once you say so.
- **Decks:** in edit mode, a column of live slide thumbnails on the left. Click to jump, drag to reorder, hover to copy or delete.
- **Library:** cards show a real picture of a deck's cover, a doc's first page and a sheet's first tab. Deck cards are orange, docs blue, sheets green. Footer buttons show icons with counts on narrow cards.
- **Sheets:** click or drag cells while typing a formula to insert references. Labelled fill and text colour buttons with a colour palette.
- **Phones:** a one-row bar to read, present and comment on decks, docs and sheets. The library fits a phone screen.
- **Export:** Word, PowerPoint, PDF, PNG, Markdown, HTML and Excel, with comments carried along. Export shows for people signed in to the library.
- **New workspaces:** `studio init` now also creates three fictional samples (a deck, a doc and a sheet), and the example theme in `AGENTS.md` is called `default`. This applies to new workspaces only: `studio update` never adds samples and never removes or changes your own items.

## 0.1.0
- First version: decks from `deck.json`, A4 docs, spreadsheets, a library, comments, history, an MCP server and hosted mode.
