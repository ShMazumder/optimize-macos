# 🤖 AGENTS.md — AI Agent Guidance for `mac-opt`

Welcome, AI Agent! This document provides context, architectural design principles, safety guidelines, and the future development roadmap for the `mac-opt` codebase. Read this file before proposing or executing modifications to this project.

---

## 1. Project Overview & Context

`mac-opt` is a modern Terminal User Interface (TUI) utility built with **Python 3**, **Textual**, and **Rich** specifically engineered for macOS users and software developers.

### The Problem It Solves
* macOS System Settings vaguely labels tens of gigabytes under **"System Data"** and **"Documents"** without detailing what is actually consuming space.
* Developer workflows silently accumulate enormous caches:
  * Xcode iOS Simulator disk images and mounted volumes (`/Library/Developer/CoreSimulator`) easily consume 20–30+ GB.
  * Google Chrome user profiles (`~/Library/Application Support/Google/Chrome`) grow to 5–15 GB across multiple profiles.
  * Package managers (`uv`, `pip`, `npm`, `Homebrew`, `Gradle`) leave gigabytes of orphaned wheels, archives, and build artifacts.
* Existing GUI tools are often proprietary, subscription-based, or opaque about what they delete.

`mac-opt` provides an open-source, developer-friendly, keyboard-driven TUI that scans these exact pain points, previews reclaimable space with 100% transparency, and cleans them safely.

---

## 2. Tech Stack & Execution Model

* **Language:** Python `>= 3.10` (compatible through Python 3.14).
* **Package / Environment Manager:** [`uv`](https://github.com/astral-sh/uv) (recommended) or standard `pip`/`venv`.
* **UI Framework:** [Textual](https://textual.textualize.io/) (`textual>=0.80.0`) for reactive layouts, async event loops, keyboard shortcuts, and mouse support.
* **Terminal Formatting:** [Rich](https://rich.readthedocs.io/) (`rich>=13.0.0`) for gauges, tables, and markup.
* **System Metrics:** Native macOS CLI wrappers (`diskutil`, `xcrun simctl`, `docker`) and POSIX `st_blocks` allocated-size calculation.
* **PEP 723 Script:** The `./mac-opt` file has inline script metadata so it can run via `uv run mac-opt` or directly `./mac-opt` without manual virtualenv activation.

---

## 3. Codebase Architecture

```
optimize-macos/
├── .github/workflows/ci.yml  # GitHub Actions (Python unittest + SwiftUI tests)
├── Formula/mac-opt.rb        # Homebrew formula targeting v0.2.0 tarball
├── macos/MacOpt/             # Native SwiftUI macOS app (SwiftPM, macOS 14+)
│   ├── Package.swift         # SwiftPM manifest (MacOpt + MacOptTests)
│   ├── Resources/AppIcon.icns# Generated macOS app icon
│   ├── Scripts/              # build_icon, package_app, make_dmg, sign-and-notarize
│   ├── Sources/MacOpt/       # SwiftUI views, AppStore, BackendService, Models
│   └── Tests/MacOptTests/    # XCTest suite for SwiftUI store and decoding
├── mac-opt                   # Standalone executable entrypoint (PEP 723)
├── pyproject.toml            # hatchling build metadata, dependencies, scripts
├── CHANGELOG.md              # Release version history
├── README.md                 # User-facing documentation
├── AGENTS.md                 # Instructions & context for AI agents (this file)
├── GEMINI.md                 # Symlink -> AGENTS.md
├── tests/                    # Zero-dependency unittest suite (45 tests)
└── mac_opt/
    ├── __init__.py           # Defines __version__ = "0.2.0"
    ├── __main__.py           # CLI invocation forwarding to app.py:main
    ├── app.py                # Textual App, background workers, tab views, CLI modes
    ├── cli.py                # Pure-stdlib JSON CLI bridge for MacOpt.app (Python 3.9+)
    ├── config.py             # Custom exclusion rules (~/.config/mac-opt/ignore.json)
    ├── models.py             # CleanableItem, DiskStats, RiskLevel, CleanableCategory
    ├── report.py             # Markdown & JSON audit report exporters
    ├── utils.py              # APFS allocated-block directory & file size computation
    ├── cleaner.py            # Deletion, dry-run, gzip compression & custom handlers
    ├── styles.tcss           # Dark-mode terminal CSS stylesheet
    ├── scanners/             # Modular scanning plugins
    │   ├── system.py         # APFS container & volume usage via diskutil info /
    │   ├── caches.py         # User caches, Logs, Trash age split (>30d / <=30d)
    │   ├── developer.py      # Xcode simctl runtimes, simulator devices, DerivedData, Gradle
    │   ├── docker.py         # Docker.raw info guard & docker system df scanner
    │   ├── node_modules.py   # Orphaned node_modules (>60 days inactive) scanner
    │   ├── chrome.py         # Chrome Local State profile names, emails, and sizes
    │   ├── ai_ide.py         # Antigravity recordings, scratch code, Claude, VS Code caches
    │   └── large_files.py    # User files >100MB in Downloads, Documents, Desktop
    └── widgets/
        ├── disk_gauge.py     # APFS visual capacity gauge widget with health status
        └── confirm_modal.py  # Scrollable confirmation, dry-run, gzip & result modals
```

---

## 4. 🚨 Safety Principles (CRITICAL FOR AGENTS)

When modifying or expanding cleaners, agents MUST adhere to these non-negotiable rules:

1. **Non-Destructive Defaults:**
   * Only items with `RiskLevel.SAFE` AND `size_bytes > 0` may be pre-selected by default.
   * Items with `RiskLevel.REVIEW` or `RiskLevel.CAUTION` must **NEVER** be selected by default.
2. **Never Touch User Project Code or Databases:**
   * Avoid blanket deletions in `/Applications/XAMPP` (user websites in `htdocs` and MySQL databases in `var/mysql` must be protected).
   * Do not delete git repositories, working directories, or document files without explicit individual confirmation.
3. **Respect Browser Profiles vs. Browser Caches:**
   * `~/Library/Caches/Google` contains pure temporary web cache. Safe to delete.
   * `~/Library/Application Support/Google/Chrome/<Profile>` contains sessions, cookies, logins, and extensions. Deleting these logs users out. Categorize strictly as `RiskLevel.REVIEW`.
4. **Always Implement Dry-Run Parity:**
   * Every cleaning action in `cleaner.py` MUST support `dry_run=True` to calculate and log the exact byte count before any real filesystem deletion occurs.

---

## 5. Development & Testing Protocols

### Running the App Locally
```bash
# Via uv (recommended)
uv run mac-opt

# Or directly through the executable script
./mac-opt
```

### Checking Program Version, Help & CLI Modes
```bash
./mac-opt --version
./mac-opt --help
./mac-opt --clean-safe --dry-run
./mac-opt --clean-safe -y
./mac-opt --audit --json --output ~/Desktop/mac-opt-audit.json
```

### Automated Unit Tests & Packaging Build
```bash
uv run python -W error::ResourceWarning -m unittest discover -s tests -v
uv build
cd macos/MacOpt && swift test && ./Scripts/package_app.sh release && ./Scripts/make_dmg.sh
```

---

## 6. Future Developments & Roadmap

When working on upcoming phases of `mac-opt`, prioritize the following enhancements:

### High Priority
* [x] **Headless CLI Command:** Add `--clean-safe` flag (e.g., `mac-opt --clean-safe --dry-run` or `mac-opt --clean-safe -y`) so users can automate routine cache cleanups via cron or shell scripts without opening the TUI.
* [x] **Docker Engine Scanner:** Scan Docker desktop VM disk image (`~/Library/Containers/com.docker.docker`), dangling images, stopped containers, and build cache (`docker system df`).
* [x] **Homebrew Packaging:** Create a formula (`Formula/mac-opt.rb`) for Homebrew tap distribution.

### Medium Priority
* [x] **Orphaned `node_modules` Scanner:** Traversal engine to find abandoned `node_modules` folders in inactive coding projects older than 60 days.
* [x] **1-Click Gzip Compressor:** In the Large Files tab, allow pressing `Z` to compress selected files (e.g. `.sql`, `.log`, `.csv`) with `gzip` directly from the TUI.
* [x] **Automated Trash Schedule:** Show how old items in `~/.Trash` are, with separate purging for items older than 30 days.

### Low Priority / Nice-to-Have
* [x] **Export Audit Report:** Export markdown / JSON audit reports (`mac-opt --audit --json --output <path>`).
* [x] **Custom Exclusion Rules:** Allow configuring a `~/.config/mac-opt/ignore.json` for paths to never scan or touch.

---

## 7. How to Add a New Scanner Plugin

1. Create a function in `mac_opt/scanners/<your_scanner>.py` that returns a `List[CleanableItem]` (always close `os.scandir()` iterators with `with`).
2. Assign each item a clear `CleanableCategory`, `RiskLevel`, deterministic ID, and path (use `empty_contents=True` when preserving a root directory).
3. If the item requires a specific CLI command rather than `shutil.rmtree` (e.g. `docker builder prune`), specify `custom_action="your_action"` and add the handler to `clean_items()` in `mac_opt/cleaner.py` with `dry_run=True` parity and return-code checks.
4. Import and register the scanner in `mac_opt/app.py` under `_scan_worker()`, `run_clean_safe_cli()`, and `run_audit_cli()`, wrapping results in `filter_ignored_items()`.
5. Add unit tests under `tests/` and update `CHANGELOG.md` and `README.md`.
