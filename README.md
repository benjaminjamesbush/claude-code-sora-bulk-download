# 🎬 claude-code-sora-bulk-download

Bulk-download all your Sora (sora.chatgpt.com) drafts and posted videos before the platform shuts down, automated with [Claude Code](https://claude.ai/code) and the [Claude in Chrome](https://claude.ai/chrome) browser extension.

## 💡 What this does

Sora has no bulk export feature. Downloading videos manually (click thumbnail, click ..., click Download, repeat) takes forever. This workflow automates the entire process using Claude Code's browser automation via the Claude in Chrome MCP extension.

## ⚙️ How it works

Claude Code controls Chrome via the [Claude in Chrome](https://claude.ai/chrome) extension. It navigates to each draft/post page, extracts the signed video URL from the page's hydration data, fetches it as a blob, and saves it via an anchor download.

Every Sora draft/post page embeds the raw-quality signed `videos.openai.com/.../raw?...` URL directly in the HTML, even for Cameo drafts where the Download button is hidden. A simple regex extracts it, fetch + blob + anchor saves it.

## 📋 Requirements

- [Claude Code](https://claude.ai/code) (CLI, desktop app, or web)
- [Claude in Chrome](https://claude.ai/chrome) browser extension installed and connected
- Chrome browser
- Logged into sora.chatgpt.com
- Python 3.10+ (for the validation script)
- ffmpeg + ffprobe (for the validation script)

## 🚀 Quick start

1. 📥 Clone this repo and cd into it:

   **Mac/Linux:**
   ```bash
   git clone https://github.com/benjaminjamesbush/claude-code-sora-bulk-download.git
   cd claude-code-sora-bulk-download
   ```

   **Windows (PowerShell or Command Prompt):**
   ```
   git clone https://github.com/benjaminjamesbush/claude-code-sora-bulk-download.git
   cd claude-code-sora-bulk-download
   ```

   Or download the ZIP from GitHub and extract it.

2. 🔧 Install [Claude Code](https://claude.ai/code) and the [Claude in Chrome](https://claude.ai/chrome) extension

3. 🌐 Configure Chrome:
   - Set download location to the cloned repo directory at `chrome://settings/downloads`
   - Turn off "Ask where to save each file before downloading"
   - Turn off "Show downloads when they're done"
   - Allow automatic downloads: go to `chrome://settings/content/automaticDownloads` and add `https://sora.chatgpt.com` to the "Allowed" list

4. 🔑 Open Chrome and log into [sora.chatgpt.com](https://sora.chatgpt.com)
5. 📂 Navigate to your **Drafts** page (or **Profile** for posted videos)
6. 🤖 Launch Claude Code **from the cloned repo directory** and tell it:

   ```
   Sora is shutting down. I need to download all of my draft videos.
   I have the Claude in Chrome extension. My drafts page is open.
   ```

   Claude Code will read CLAUDE.md for the workflow and handle everything:
   - 📜 Scroll through your drafts to collect all draft IDs
   - 💾 Save the master list to `draft_ids.txt`
   - ⬇️ Navigate to each draft, extract the raw video URL from the page HTML, and download via fetch + blob
   - 🔄 Track progress and retry failures automatically

7. ✅ After downloading, Claude Code will run `check_videos.py` to validate all files (integrity, resolution, audio, duration).

## 📁 Files

| File | Description |
|------|-------------|
| `CLAUDE.md` | 🧠 Workflow instructions for Claude Code. Claude reads this automatically to know how to collect IDs, download videos, handle errors, and resume after context resets. |
| `check_videos.py` | 🔍 Validation script. Runs ffprobe + full ffmpeg decode on every mp4. Checks duration, resolution, bitrate, audio presence, file size. Outputs OK/WARN/FAIL per file + CSV. |

## 🔍 Validation

Claude Code runs `check_videos.py` automatically after downloading. You can also run it manually:

```bash
python check_videos.py
```

Checks per file:
- ✅ ffprobe parses successfully
- 🎥 Has video stream (h264/hevc/av1)
- 🔊 Has audio stream with duration > 0
- ⏱️ Duration >= 3.5s (Sora minimum is 4s)
- 📐 Short-side resolution >= 600px
- 📊 Video bitrate >= 800 kbps
- 💿 File size >= 3 MB
- 🧪 ffmpeg full decode exits clean (catches mid-file corruption)

Output: `OK` / `WARN` (real file, sub-threshold) / `FAIL` (actual problem), plus CSV with all metadata.

## 📄 License

Public domain
