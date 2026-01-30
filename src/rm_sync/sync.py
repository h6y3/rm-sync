import json
import logging
import shutil
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, List, Optional

from .config import Settings
from .client import RmapiClient
from .converter import Converter
from .models import CloudFile, LocalFile, SyncReport, SyncStatus

logger = logging.getLogger(__name__)

class SyncManager:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.client = RmapiClient(settings)
        self.converter = Converter(settings.dependencies.inkscape_path)
        
        # Ensure root path exists
        self.root_path = settings.storage.root_path
        self.root_path.mkdir(parents=True, exist_ok=True)
        
        self.state_path = self.root_path / ".sync_state.json"
        self.local_state: Dict[str, LocalFile] = self._load_state()

    def _load_state(self) -> Dict[str, LocalFile]:
        if not self.state_path.exists():
            return {}
        try:
            with open(self.state_path, 'r') as f:
                data = json.load(f)
                return {
                    k: LocalFile(**v) for k, v in data.items()
                }
        except Exception as e:
            logger.warning(f"Failed to load state: {e}")
            return {}

    def _save_state(self):
        try:
            with open(self.state_path, 'w') as f:
                # Convert models to dict using pydantic's model_dump
                data = {k: v.model_dump(mode='json') for k, v in self.local_state.items()}
                json.dump(data, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save state: {e}")

    def sync(self) -> SyncReport:
        report = SyncReport()
        
        # 1. Fetch remote files
        logger.info("Fetching remote file list...")
        remote_files = self.client.list_files("/")
        
        # Map by ID for easy access
        remote_map = {f.id: f for f in remote_files}
        local_ids = set(self.local_state.keys())
        remote_ids = set(remote_map.keys())
        
        # 2. Handle Deletions (Local IDs not in Remote)
        to_delete = local_ids - remote_ids
        for file_id in to_delete:
            if not self.settings.storage.keep_deleted:
                self._delete_local(file_id)
            else:
                # Mark as ignored/deleted in state? Or just iterate?
                # Simple logic for now: remove from state so we don't track it
                pass
            
            if file_id in self.local_state:
                del self.local_state[file_id]

        # 3. Handle Updates/Downloads
        for file_id, cloud_file in remote_map.items():
            try:
                self._sync_file(cloud_file, report)
            except Exception as e:
                logger.error(f"Error syncing file {cloud_file.name}: {e}")
                report.files_failed += 1
                report.errors.append(f"{cloud_file.name}: {str(e)}")
        
        self._save_state()
        return report

    def _delete_local(self, file_id: str):
        if file_id not in self.local_state:
            return
            
        local_file = self.local_state[file_id]
        path = Path(local_file.path)
        if path.exists():
            logger.info(f"Deleting local file: {path}")
            path.unlink(missing_ok=True)
            
        # Also clean up parent dirs if empty? Optional.

    def _sync_file(self, cloud_file: CloudFile, report: SyncReport):
        if cloud_file.type != "Document":
            # We don't download folders explicitly, we create them as needed
            return

        # Determine target path
        # cloud_file.path is like "/Folder/Name"
        # We strip leading slash
        rel_path = cloud_file.path.lstrip("/")
        
        # Determine output format and path
        # If conversion enabled, path ends in .pdf
        base_name = Path(rel_path).name
        parent_dir = self.root_path / Path(rel_path).parent
        
        if self.settings.conversion.enabled:
            target_path = parent_dir / f"{base_name}.pdf"
        else:
            target_path = parent_dir / f"{base_name}.zip"

        # Check if update needed
        needs_update = True
        if cloud_file.id in self.local_state:
            local_entry = self.local_state[cloud_file.id]
            
            # Check if path changed (Move)
            if local_entry.path != str(target_path):
                # Move logic
                old_path = Path(local_entry.path)
                if old_path.exists():
                    logger.info(f"Moving {old_path} -> {target_path}")
                    parent_dir.mkdir(parents=True, exist_ok=True)
                    shutil.move(old_path, target_path)
                    # Update entry immediately
                    local_entry.path = str(target_path)
            
            # Check timestamp
            # We use a tolerance because conversion takes time? No, client mod time is source truth.
            # Local synced time tracks when we last saw this version.
            # Wait, best is to compare cloud_file.last_modified > local_entry.last_synced?
            # Or compare IDs?
            # Cloud has ModifiedClient. We store that in last_synced.
            if cloud_file.last_modified <= local_entry.last_synced and target_path.exists():
                needs_update = False

        if not needs_update:
            logger.debug(f"Skipping {cloud_file.name} (up to date)")
            return

        # Perform Download & Convert
        parent_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"Syncing {cloud_file.name}...")
        
        if self.settings.conversion.enabled:
            # Download to temp zip
            zip_path = self.client.download_zip(cloud_file.path, parent_dir)
            
            # Convert
            success = self.converter.convert_notebook(zip_path, target_path)
            
            # Clean up zip unless configured to keep
            if not self.settings.storage.backup_raw:
                zip_path.unlink()
            
            if success:
                report.files_converted += 1
            else:
                raise Exception("Conversion failed")
        else:
            # Raw download handled by client.download_zip directly to final location?
            # client.download_zip puts it in dir with default name.
            # We might want to rename it to target_path if different.
             zip_path = self.client.download_zip(cloud_file.path, parent_dir)
             report.files_downloaded += 1

        # Update state
        self.local_state[cloud_file.id] = LocalFile(
            id=cloud_file.id,
            path=str(target_path),
            last_synced=cloud_file.last_modified
        )
