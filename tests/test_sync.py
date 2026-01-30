import pytest
from unittest.mock import MagicMock
from datetime import datetime, timezone
from pathlib import Path

from rm_sync.sync import SyncManager
from rm_sync.config import Settings
from rm_sync.models import CloudFile, LocalFile, FileType

@pytest.fixture
def settings(tmp_path):
    s = Settings()
    s.storage.root_path = tmp_path / "backup"
    s.conversion.enabled = True
    return s

@pytest.fixture
def manager(settings, mocker):
    # Mock Client
    mocker.patch("rm_sync.sync.RmapiClient")
    # Mock Converter
    mocker.patch("rm_sync.sync.Converter")
    
    mgr = SyncManager(settings)
    
    # Setup mocks
    mgr.client.download_zip.return_value = Path("dummy.zip")
    mgr.converter.convert_notebook.return_value = True
    
    return mgr

def test_sync_fresh_download(manager, settings):
    # Setup: 1 remote file, 0 local
    cloud_file = CloudFile(
        id="123", 
        name="Note", 
        type=FileType.DOCUMENT, 
        last_modified=datetime(2023, 1, 1, tzinfo=timezone.utc),
        path="/Note"
    )
    manager.client.list_files.return_value = [cloud_file]
    
    # Run
    report = manager.sync()
    
    # Verify report
    assert report.files_downloaded == 0 # using conversion path
    assert report.files_converted == 1
    assert report.files_failed == 0
    
    # Verify calls
    manager.client.download_zip.assert_called_once()
    manager.converter.convert_notebook.assert_called_once()
    
    # Verify State
    assert "123" in manager.local_state
    assert manager.local_state["123"].path.endswith("Note.pdf")

def test_sync_up_to_date(manager):
    # Setup: 1 remote file, 1 local file (synced)
    ts = datetime(2023, 1, 1, tzinfo=timezone.utc)
    cloud_file = CloudFile(
        id="123", name="Note", type=FileType.DOCUMENT, last_modified=ts, path="/Note"
    )
    manager.client.list_files.return_value = [cloud_file]
    
    # Pre-populate state
    target_path = manager.root_path / "Note.pdf"
    # Create dummy file to simulate existence
    manager.root_path.mkdir(parents=True, exist_ok=True)
    target_path.touch()
    
    manager.local_state["123"] = LocalFile(
        id="123", path=str(target_path), last_synced=ts
    )
    
    # Run
    report = manager.sync()
    
    # Verify NO action
    assert report.files_converted == 0
    manager.client.download_zip.assert_not_called()

def test_sync_update_needed(manager):
    # Setup: Remote is newer
    ts_old = datetime(2023, 1, 1, tzinfo=timezone.utc)
    ts_new = datetime(2023, 1, 2, tzinfo=timezone.utc) # Newer!
    
    cloud_file = CloudFile(
        id="123", name="Note", type=FileType.DOCUMENT, last_modified=ts_new, path="/Note"
    )
    manager.client.list_files.return_value = [cloud_file]
    
    # Local state has old version
    target_path = manager.root_path / "Note.pdf"
    manager.root_path.mkdir(parents=True, exist_ok=True)
    target_path.touch()
    
    manager.local_state["123"] = LocalFile(
        id="123", path=str(target_path), last_synced=ts_old
    )
    
    # Run
    report = manager.sync()
    
    # Verify action taken
    assert report.files_converted == 1
    manager.client.download_zip.assert_called()
    
    # Verify state updated
    assert manager.local_state["123"].last_synced == ts_new

def test_sync_move_file(manager):
    # Setup: File moved from /Note -> /Archive/Note
    ts = datetime(2023, 1, 1, tzinfo=timezone.utc)
    cloud_file = CloudFile(
        id="123", name="Note", type=FileType.DOCUMENT, last_modified=ts, path="/Archive/Note"
    )
    manager.client.list_files.return_value = [cloud_file]
    
    # Local has old path
    old_path = manager.root_path / "Note.pdf"
    manager.root_path.mkdir(parents=True, exist_ok=True)
    old_path.touch()
    
    manager.local_state["123"] = LocalFile(
        id="123", path=str(old_path), last_synced=ts
    )
    
    # Run
    report = manager.sync()
    
    # Verify move happened
    new_path = manager.root_path / "Archive" / "Note.pdf"
    assert new_path.exists()
    assert not old_path.exists()
    
    # No re-download needed since TS matched
    manager.client.download_zip.assert_not_called()
    
    # State updated
    assert manager.local_state["123"].path == str(new_path)
