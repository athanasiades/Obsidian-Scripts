# INFRAMARK – New Project Setup

One QuickAdd command that sets up a project in Obsidian, OneDrive, Outlook, Wrike, NetSuite/SharePoint and Edge.

## One-time setup

1. **Node.js** must be installed (`node --version` works in a terminal).
2. In this folder, open a terminal and run `npm install` (installs `playwright-core`; it uses your installed Edge, no browser download).
3. Sign in once for the automation browser: `node browser_setup.js --login`. Edge opens on NetSuite and SharePoint. Sign in to both, then close the window. The session is kept in a separate profile (`%LOCALAPPDATA%\InframarkNewProjectEdge`).
4. In Obsidian: **QuickAdd → Manage Macros → add macro "New Project Setup" → add a *User Script* step** pointing to
   `Athanasiades/3.1 Supporting/Scripts/INFRAMARK_New_Project_Setup/new_project.js`.
   Then **Add Choice → Macro** (same name), pick that macro, and optionally bind a hotkey.
5. Classic Outlook (not "new Outlook") must be installed. Outlook may show a one-time security prompt.

## What it asks

Project name (`P1234567 - Description`), 2-letter state code, city.

## What it does

| Step | Result |
|---|---|
| Obsidian | `3 - WORKSPACE/Tasks/<name>/` with `Completed`, `Meetings`, `Reference`; Status note and Activity Log from `INFRAMARK - Status Template` / `INFRAMARK - Activity Log` (Templater); `PLATFORM_MAP` entry added to `processTasks.js` (backup in `backups/`) |
| OneDrive | `Documents\Projects\<name>` |
| Outlook | Inbox sub-folder, category with random non-grey colour, rules `<ID> - from me` and `<ID> - from others` |
| Wrike | Project `<name>` launched from `[BLP] Project - I&C 2026 Q1` in the folder from `Wrike Resource Hours` (token read from that note) |
| NetSuite | `cl:<ID>` searched, project record URL captured |
| SharePoint | `2 - Folder Template` copied to `Projects/<state>/<city>/<name>` |
| Edge | Bookmarks `<City>/<ID>/` with the NetSuite and SharePoint links |

Each step runs independently. A summary dialog lists what worked; a log is saved in `logs/`.

## Behaviours worth knowing

- **Re-running is safe.** Existing folders, notes, categories, rules, bookmarks and map entries are left alone.
- **Templater prompt:** the Status template asks for a project id. The script answers it for you, so you are not prompted again.
- **SharePoint** is done through SharePoint's REST API from the signed-in browser, not by clicking "Copy to". If a state or city folder is not found, that step stops and nothing is created.
- **Edge bookmarks** are edited in the profile's `Bookmarks` file, so Edge has to be closed. The script asks first, closes it, edits (with a timestamped backup next to the file), and reopens Edge.
- **Outlook rule 1** is a "when a message arrives, from me" rule, as specified. Set `outlook.alsoCreateSendRule` to `true` in `config.json` to also categorize mail you send.
- **Rule order:** rules are added at the end of your rule list. An earlier rule with "stop processing" would prevent them from running.
- `config.json` holds every path, URL and name used.
