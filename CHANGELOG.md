# Changelog

All notable changes to `mac-opt` will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [0.2.0] - 2026-12-20

### Added
* **Headless CLI Cleanup:** `--clean-safe` mode with `--dry-run`, `-y`/`--yes`, non-interactive safety guard, and non-zero exit codes on errors.
* **Audit Report Export:** `--audit` (Markdown), `--audit --json`, and `--output <path>` for non-destructive storage snapshots.
* **Docker Engine Scanner:** Detects `Docker.raw` (informational `REVIEW` guard) and parses `docker system df` for dangling images, stopped containers, and build cache with safe prune handlers.
* **Orphaned `node_modules` Scanner:** Finds `node_modules` folders in projects inactive for >60 days (`REVIEW`, never auto-selected).
* **1-Click Gzip Compressor:** Press `Z` in the Large Files tab to atomically gzip-compress `.sql`, `.log`, `.txt`, `.csv`, `.json`, and `.tar` files.
* **macOS Trash Age Breakdown:** Splits Trash into disjoint `>30 days` and `<=30 days` cleanable items when old entries exist.
* **Custom Exclusion Rules:** Supports `~/.config/mac-opt/ignore.json` to protect paths across scanning, cleaning, compression, and CLI modes.
* **Scrollable Modals & Result Logs:** Shows all selected targets and per-item dry-run/cleanup logs with error highlighting.
* **Packaging, Tests & CI:** Added `hatchling` `[build-system]`, `Formula/mac-opt.rb`, 42-test `unittest` suite (`tests/`), and GitHub Actions CI workflow.

### Fixed
* `Select Safe` (`A`) now selects only `RiskLevel.SAFE` items with `size_bytes > 0` instead of every item across all tabs.
* Cleaner checks CLI exit codes, catches missing binaries/timeouts, uses `onexc` (Python 3.12+), and reports accurate `before - after` freed bytes.
* Removed shared `/Library/Developer/CoreSimulator` fallback that double-counted iOS simulator runtime sizes.
* Moved scanning, cleaning, and compression off Textual's main UI thread into `@work(thread=True)` workers.
* Switched `SelectionList` handling to public `.options` API and made large-file IDs deterministic via `blake2b` while skipping symlinks.
* Replaced fragile basename matching with explicit `CleanableItem.empty_contents` flag and symlink skipping.
* Used APFS allocated blocks (`st_blocks * 512`) in `get_path_size()` for accurate sparse-file sizes.
* Closed all `os.scandir()` iterators with `with` blocks to eliminate `ResourceWarning`s.
* Rendered disk gauge health status text, removed unused imports and `psutil` dependency, and fixed `README.md` keybinding documentation.

---

## [0.1.0] - 2026-10-03

### Added
* **Real-time APFS Storage Gauge:** Live container total, used, free, and color-coded utilization gauge widget.
* **Quick Clean Module:** Safe-to-clean temporary caches (Chrome web cache, Python UV/pip, Node NPM, Homebrew bottles, Dart language analyzer, and macOS Trash).
* **Developer Tools Module:** Xcode iOS Simulator runtime detection & deletion (20–30 GB reclaimable), simulator device containers cleanup (`simctl erase all`), Xcode DerivedData, and Android Gradle caches.
* **Chrome Profile Explorer:** Automated parser for Chrome's `Local State` listing all profiles with human-readable account names, user emails, and exact disk usage.
* **AI & IDE History Cleaner:** Purging Antigravity browser automation WebP recordings (`browser_recordings`), scratch code, and Claude / VS Code desktop caches.
* **Large Files Scanner:** Scans user folders (`~/Downloads`, `~/Documents`, `~/Desktop`) for files > 100 MB with compressibility detection.
* **Safety Architecture:** Explicit risk badges (🟢 SAFE, 🟡 REVIEW, 🔴 CAUTION), dry-run preview mode (`D`), and confirmation dialogs before deletion.
* **Interactive TUI:** Built with Textual and Rich, featuring full keyboard and mouse support, tabbed navigation, and modern dark mode styling.
