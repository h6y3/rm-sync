import subprocess
import json
import logging
import os
from typing import List, Optional
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .models import CloudFile, FileType
from .config import Settings

logger = logging.getLogger(__name__)

class RmapiClient:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.binary = self._find_binary(settings.dependencies.rmapi_path)
    
    def _find_binary(self, configured_path: str) -> str:
        if configured_path != "auto":
            return configured_path
        
        # Check current directory
        if os.path.exists("./rmapi"):
            return str(Path("./rmapi").absolute())
        
        # Check system path
        import shutil
        path = shutil.which("rmapi")
        if path: 
            return path
            
        raise FileNotFoundError("rmapi binary not found. Please install it or configure rmapi_path.")

    def run(self, args: List[str], cwd: Optional[Path] = None) -> str:
        cmd = [self.binary] + args
        try:
            result = subprocess.run(
                cmd, 
                capture_output=True, 
                text=True, 
                check=True,
                cwd=cwd
            )
            return result.stdout.strip()
        except subprocess.CalledProcessError as e:
            # logger.error(f"rmapi command failed: {' '.join(cmd)}")
            # logger.debug(f"stderr: {e.stderr}")
            raise Exception(f"rmapi failed: {e.stderr}") from e

    def list_files(self, path: str = "/") -> List[CloudFile]:
        """Deep list all files starting from path."""
        logger.info(f"Listing files from {path}...")
        try:
            output = self.run(["find", path])
        except Exception as e:
            logger.error(f"Failed to list files: {e}")
            return []

        paths = []
        for line in output.split("\n"):
            line = line.strip()
            if not line: continue
            
            # Format: [d] /Path  or [f] /Path
            if line.startswith("[f]"):
                # Extract path. Note: path might contain spaces.
                # line is "[f] /Foo/Bar/Baz"
                # Remove prefix "[f] " which is 4 chars
                file_path = line[4:].strip()
                paths.append(file_path)
        
        logger.info(f"Found {len(paths)} files. Fetching metadata...")
        
        results = []
        with ThreadPoolExecutor(max_workers=self.settings.sync.workers) as executor:
            # Submit all stat tasks
            futures = {executor.submit(self.stat, p): p for p in paths}
            
            count = 0
            for future in futures:
                path = futures[future]
                try:
                    res = future.result()
                    if res:
                        results.append(res)
                except Exception as e:
                    logger.warning(f"Failed to stat file '{path}': {e}")
                
                count += 1
                if count % 10 == 0:
                     logger.debug(f"Progress: {count}/{len(paths)}")
        
        return results

    def stat(self, path: str) -> Optional[CloudFile]:
        try:
            output = self.run(["stat", path])
        except Exception:
            return None
            
        if not output: return None
        try:
            data = json.loads(output)
        except json.JSONDecodeError:
            logger.warning(f"Failed to parse JSON for {path}")
            return None
        
        # Parse timestamp: "2026-01-29T21:52:58Z" (ISO8601)
        mod_time_str = data.get("ModifiedClient", "")
        if mod_time_str.endswith("Z"):
            mod_time_str = mod_time_str[:-1] + "+00:00"
        
        try:
            # Python 3.7+ supports fromisoformat
            last_modified = datetime.fromisoformat(mod_time_str)
        except ValueError:
             # Fallback to current time if parsing fails
             last_modified = datetime.now(timezone.utc)

        return CloudFile(
            id=data["ID"],
            parent_id=data.get("Parent") if data.get("Parent") != "" else None,
            name=data["Name"],
            # Type is "DocumentType" or "CollectionType" usually
            type=FileType.DOCUMENT if data["Type"] == "DocumentType" else FileType.COLLECTION,
            last_modified=last_modified,
            path=path,
            raw_data=data
        )

    def download_zip(self, remote_path: str, output_dir: Path) -> Path:
        """Download file as zip to output_dir. Returns path to downloaded file."""
        # rmapi 'get' downloads to current directory
        # We run it with cwd=output_dir
        
        # rmapi usually downloads as "Name.zip"
        # We need to know the name. 
        # For simplicity, we assume rmapi downloads "Name.zip" or "Name.rmdoc"
        
        # Check files before download to identify new file
        existing_files = set(output_dir.glob("*"))
        
        self.run(["get", remote_path], cwd=output_dir)
        
        # Find the new file
        new_files = set(output_dir.glob("*")) - existing_files
        
        # Filter mostly for .zip or .rmdoc
        candidates = [f for f in new_files if f.suffix in (".zip", ".rmdoc")]
        
        if not candidates:
            # Maybe it overwrote an existing file? 
            # Or rmapi behavior changed?
            # Or download failed silently?
            raise Exception(f"Download completed but no new file found for {remote_path}")
            
        return candidates[0]
