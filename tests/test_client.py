import pytest
from unittest.mock import MagicMock, call
from rm_sync.client import RmapiClient
from rm_sync.config import Settings
from rm_sync.models import FileType

@pytest.fixture
def mock_settings():
    s = Settings()
    s.dependencies.rmapi_path = "rmapi" # Mock binary name
    s.sync.workers = 1 # Serial execution for tests
    return s

@pytest.fixture
def mock_client(mock_settings, mocker):
    mocker.patch("os.path.exists", return_value=True) # Fake binary check
    client = RmapiClient(mock_settings)
    client.run = MagicMock()
    return client

def test_list_files_parsing(mock_client):
    # Mock find output
    mock_client.run.side_effect = [
        "[d] /Folder\n[f] /Folder/File 1\n[f] /RootFile", # find output
        '{"ID": "id1", "Type": "DocumentType", "Name": "File 1", "ModifiedClient": "2023-01-01T10:00:00Z"}', # stat 1
        '{"ID": "id2", "Type": "DocumentType", "Name": "RootFile", "ModifiedClient": "2023-01-01T11:00:00Z"}', # stat 2
    ]

    files = mock_client.list_files("/")
    
    # Check calls
    assert mock_client.run.call_count == 3
    assert mock_client.run.call_args_list[0] == call(["find", "/"])
    
    # Check parsing
    assert len(files) == 2
    assert files[0].path == "/Folder/File 1"
    assert files[0].id == "id1"
    assert files[1].path == "/RootFile"
    assert files[1].id == "id2"

def test_stat_parsing_error(mock_client):
    mock_client.run.return_value = "invalid json"
    
    result = mock_client.stat("/some/path")
    assert result is None
