# Journal: notes pages, screenshots, editable details, trades by hand

Approved by Jas on 27 Dec 2026 ("Build your design"). Builds on `2026-12-11-trading-journal-design.md`.

## Why
The journal logs trades by itself, but there is nowhere to write freely, no pictures, and what it logged can't be corrected. Jas keeps that part in Notion today.

## What it does
1. **A notes page on every trade and every day**: headings, bold, lists, checkboxes, saved as you type. A new page starts from a template Jas can change (one for trades, one for days). The defaults follow the Notion sections: Pre-market, Entry, Exit, Reflection, Hindsight.
2. **Screenshots in the notes**: paste, drag in or pick; caption, enlarge, delete. "Add this chart" puts the trade's chart in.
3. **Edit the details**: setup, stop, target, session. An edited value is marked, with "Use what was logged". Own tags, mistakes and moods.
4. **Trades by hand**: backtests, other brokers. Edited and deleted freely. Out of the results until "Count it in my live results" is ticked.
5. **Locked**: the broker's entry, exit, size and profit; a trade the broker logged can't be deleted.

Not in this piece: sharing, export, tables, video, pictures on the Charts page's own toolbar.

## Approaches
- **Chosen: an editor of our own on a flat list of lines, saved as plain data.** Nothing saved is HTML, so nothing pasted or synced can run on the page where orders are placed.
- A ready-made editor library: more features, but 100+ KB of outside code on the trading page.
- Linking each trade to a Notion page: no building, but notes live outside the journal, and stats can't use them.

## Decisions
- **Page** = `page` on the trade or day record: `[{k:"h"|"p"|"li"|"ck", x:[text | [text,"b"|"i"|"bi"]], d?, hint?} | {k:"pic", id, w, h, c}]`. Read through core `jnBlocks`, which drops anything it doesn't know. Limits: 20,000 characters, 30 pictures; at 20,000 the page stops taking more text and says it is full (a paste is cut there), so nothing is ever left unsaved. The template isn't saved until something is changed. Old "Anything else" text becomes the first lines of the page.
- **Undo** (Ctrl+Z / Ctrl+Y) works inside the page.
- **Pictures**: shrunk in the browser (longest side 1600, about 500 KB), stored under `journal/pics/` in the same private store, Blob when connected. Actions `picPut`, `picGet`, `picDel`, all behind the login; type checked by its first bytes, 1.5 MB at most. Shown as `data:` URLs (the page's security rules stay as they are). Added offline: kept on the device and sent later. Removed from a page: deleted from the store 30 s later, so undo works. Log out wipes the device's copies.
- **Edits are a layer**: `edSetup`, `edStop`, `edTarget`, `edSession` = `{v}` or null. Core `jnEff(t)` = the trade with its edits; an edited stop also moves the risk, R, best, worst and kept. The trade watcher never writes these fields, so what was logged is always there to go back to. An edit never gives a plan score to a trade The Finder didn't see open.
- **Hand-added trades**: id `me:<random>`, `hand: true`, `inc` = counted. Never a plan score. Deleting leaves `{month, hand, del}` with everything else emptied, so another device can't bring it back. A third view "By hand" next to Live and Demo lists them.
- Target is now logged from the broker too.

## Build steps (test first, in this order)
1. Server: `del` on both stores, the three picture actions. `tests/journal_test.mjs`: PIC_ROUNDTRIP, PIC_AUTH, PIC_BAD (wrong type, too big, bad id), PIC_DEL, PIC_BLOB_FIRST.
2. Core: `jnBlocks`, `jnPageHas`, `jnPageText`, `jnNoted`, `jnEff`, `jnCounts`, splits by tag and mistake. `tests/jnotes_test.mjs`.
3. App: editor, template, pictures, edits, lists, hand trades. `tests/t_jnotes.py`, with the picture actions in `tests/mock.py`.
4. Old suites (t_journal, t_phone, t_smoke, t_guard, t_settings), a look at desktop and phone, CLAUDE.md, version.

## Most likely to bite
- A save or another device's change redraws the page while you type: the text and caret must stay.
- Text pasted from Notion or a web page: comes in as plain lines, no styles or scripts.
- Leaving for the next trade right after typing: nothing is lost.
- A picture added offline, or while the server is down: shows now, is sent later.
- A picture The Finder can't read, or a page that's too long: says so in plain words.
