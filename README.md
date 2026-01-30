# rm-sync: reMarkable Sync & Convert

A robust CLI tool to backup your reMarkable tablets and automatically convert notebooks to PDF.

## Features
- **Incremental Sync**: Only downloads files that have changed.
- **Auto-Conversion**: Converts `.rm` notebooks to PDF using a bundled, patched converter.
- **Folder Mirroring**: Preserves your cloud folder structure locally.
- **Resilient**: Gracefully handles errors and resuming.

## Installation

1. Clone this repository.
2. Create a virtual environment:
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```
3. Install dependencies (including the patched content converter):
   ```bash
   pip install -e .
   ```
4. Install Inkscape (required for PDF conversion):
   ```bash
   brew install --cask inkscape
   ```
   *Note: If Inkscape is not in your PATH, you can configure its location in `config.yaml`.*

## Configuration
The tool looks for `~/.config/rm-sync/config.yaml`.
Default configuration:

```yaml
storage:
  root_path: "~/RemarkableBackup"
  backup_raw: true        # Keep original .zip/.rmdoc files
  keep_deleted: false     # Mirror deletions locally

conversion:
  enabled: true
  format: "pdf"
  template_opacity: 0.5

sync:
  workers: 4              # Parallel downloads
```

You can view current config with:
```bash
rm-sync config
```

## Usage

### 1. Authenticate
First, ensure you have authenticated with the reMarkable cloud using the bundled `rmapi` tool:
```bash
./rmapi version
# If not authenticated, it will prompt you.
```

### 2. List Files
View your cloud files:
```bash
rm-sync list
```

### 3. Sync
Backup and convert everything:
```bash
rm-sync sync
```

## Troubleshooting
- **KeyError: 9**: If you see this, ensure you installed the package via `pip install -e .` which pulls the patched `rmc` library.
- **Inkscape not found**: Ensure Inkscape is installed or set `inkscape_path` in config.
