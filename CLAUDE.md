# Sora Bulk Download — Workflow for Claude Code

> **TOP PRIORITY: KEEP THIS FILE CURRENT.** Every time the workflow changes, a problem is hit, or a new approach is discovered, **update this file immediately** — before continuing the work. Do not wait to be reminded. This file is the only recovery artifact if context is lost; a stale file means repeating failed approaches.

## Meta instructions (MUST FOLLOW)
- **ALWAYS keep this CLAUDE.md updated the moment the workflow changes or a new problem is found.**
- **Keep the user updated frequently with progress reports during the batch.**
- **Don't abandon tasks midway.** If a side task stalls, either push through it, fail it explicitly and pivot, or return to the main task. Never fall silent.
- **If the browser extension disconnects**, call `tabs_context_mcp` with `createIfEmpty: true` to reconnect automatically.
- **If downloads stop landing**, sleep ~15s and retry, then refresh the page, then reconnect the browser. Only ask the user after multiple cycles fail.
- **Be proactive about debugging.** Add logging (console, network requests, screenshots) before falling back to user intervention. Fix root causes, don't retry blindly.

## Task
Sora (sora.chatgpt.com) is shutting down. At the user's direction, download all their draft and/or posted videos in raw quality.

## Setup
- Browser controlled via `mcp__claude-in-chrome__*` tools. Load them via `ToolSearch` with `select:mcp__claude-in-chrome__<name>` before calling.
- Before starting, **ask the user** to confirm their Chrome download settings:
  1. Set download location to this project's directory (the cloned repo)
  2. Turn off "Ask where to save each file before downloading"
  3. Turn off "Show downloads when they're done"
- Downloads land in the project directory. Use `drafts/` and `posts/` subdirectories to organize after downloading.
- `chrome://settings/content/automaticDownloads` — `https://sora.chatgpt.com` must be on the Allow list.
- User should be logged into sora.chatgpt.com in Chrome with the drafts or profile page open. If they haven't done this yet, ask them to log in and navigate to the appropriate page before proceeding.

## Collect draft IDs
Confirm the user is on `https://sora.chatgpt.com/drafts`. If not, ask them to navigate there (or navigate via the browser tools). Then run in `javascript_tool`. The grid is virtualized — must scroll to collect all IDs:
```js
(async () => {
  window.scrollTo(0,0); await new Promise(r=>setTimeout(r,600));
  const ids = new Set(); let stable=0, lastH=0;
  for(let i=0;i<300;i++){
    document.querySelectorAll('a[href^="/d/gen_"]').forEach(a=> ids.add(a.pathname));
    window.scrollBy(0, 500); await new Promise(r=>setTimeout(r,350));
    const h=document.documentElement.scrollHeight;
    const atBottom = (window.scrollY + window.innerHeight) >= h - 5;
    if(atBottom && h===lastH){ stable++; if(stable>4) break; } else stable=0;
    lastH=h;
  }
  localStorage.setItem('__draftIds', JSON.stringify(Array.from(ids)));
  return 'saved ' + ids.size;
})()
```
Save the list to `draft_ids.txt` on disk as well.

## Collect post IDs
If the user wants posted videos downloaded as well, confirm they are on `https://sora.chatgpt.com/profile` (or navigate there). Collect links matching `a[href^="/p/"]` using the same scroll technique.

## Download flow — extract raw URL from page HTML
Every Sora draft/post page embeds the raw-quality signed `videos.openai.com/.../raw?...` URL directly in the HTML (hydration data), even for Cameo drafts where the Download button is hidden.

Per draft/post — **2 tool calls**:
1. `navigate` to `https://sora.chatgpt.com/d/<gen_id>` (or `/p/<post_id>`)
2. `javascript_tool`:

```js
(async () => {
  const html = document.documentElement.outerHTML;
  const matches = html.match(/https?:\/\/videos\.openai\.com\/az\/files\/[0-9a-f-]+%2Fraw\?[^"'\s\\<>]+/g);
  if(!matches?.length) return 'no raw url';
  let url = matches[0].replace(/\\u0026/g,'&').replace(/&amp;/g,'&');
  const r = await fetch(url);
  if(!r.ok) return 'fetch fail '+r.status;
  const blob = await r.blob();
  const objUrl = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = objUrl;
  a.download = location.pathname.split('/').pop() + '.mp4';
  document.body.appendChild(a);
  a.click(); a.remove();
  setTimeout(()=>URL.revokeObjectURL(objUrl), 5000);
  return 'ok ' + blob.size;
})()
```

For posts, the `<video>` element's `src` also points directly to raw quality:
```js
(async () => {
  const v = document.querySelector('video');
  if (!v?.src) return 'no video';
  const r = await fetch(v.src);
  const blob = await r.blob();
  const objUrl = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = objUrl;
  a.download = 'post_' + location.pathname.split('/').pop() + '.mp4';
  document.body.appendChild(a);
  a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(objUrl), 5000);
  return 'ok ' + blob.size;
})()
```

## Why blob download
- Chrome silently blocks rapid downloads even with `automaticDownloads` allowed. Blob downloads (same-origin anchor) bypass this entirely.
- Chrome blocks downloads triggered from non-trusted JS events. Blob downloads sidestep this.
- Works for Cameo drafts where the Download menu is hidden.

## Resume logic
1. List mp4 files on disk, extract IDs from filenames.
2. Diff against `draft_ids.txt` to find remaining.
3. Iterate remaining.

## Validation
After all downloads complete, run `check_videos.py` to validate every file. Report the results to the user.

## Notes
- Draft URL pattern: `/d/gen_01k...`
- Post URL pattern: `/p/s_<hex>`
- Files save as `gen_01k....mp4` or `post_s_....mp4`
- The raw video URL uses `%2Fraw` (URL-encoded), not literal `/raw` — regex must account for this.
- Confirm first download landed before batching.

---

> **REMINDER: KEEP THIS FILE CURRENT.** After completing any section of work, check whether anything above needs updating before moving on.

