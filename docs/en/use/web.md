# Web pages on the tablet

![Web tile with bookmarks, sent pages and history (examples)](../../bilder/en/tablet-web.png)

The start page shows bookmarks, pages sent from the PC and the history. A tap on ☆ turns an entry into a bookmark,
**Clear all** empties the history after holding for 1 second. You can enter an address at the top.

## Sending web pages to the tablet

- Tray icon → "Send URL from clipboard to tablet"
- Command line: `python -m bridge.send https://…`
- Browser extension (Chrome, Edge, Firefox): right-click → "Send page/link/image to tablet" or the icon in the toolbar.
  Set up:
  1. Chrome/Edge: `chrome://extensions` or `edge://extensions` → developer mode on → "Load unpacked" → folder
     `extension`. Firefox: `about:debugging` → "Load Temporary Add-on" → `extension\manifest.json` (only stays until
     Firefox is restarted).
  2. Tray icon → "Copy key for browser extension", paste it into the extension's options. The key (`send.key`) only
     allows sending web pages, no keys or mouse.

The tablet then switches to the "Web" tile. You can also type an address there directly.
