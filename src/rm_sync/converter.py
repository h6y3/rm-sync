import shutil
import tempfile
import zipfile
import json
import logging
import subprocess
from pathlib import Path
from typing import List, Optional

# Third-party imports
try:
    from pypdf import PdfWriter
except ImportError:
    PdfWriter = None

logger = logging.getLogger(__name__)

class Converter:
    def __init__(self, inkscape_path: str = "auto"):
        self.inkscape_binary = self._find_inkscape(inkscape_path)
    
    def _find_inkscape(self, configured_path: str) -> str:
        if configured_path != "auto":
            return configured_path
        
        path = shutil.which("inkscape")
        if path:
            return path
            
        # Common macOS path fallback if not in PATH
        macos_path = Path("/Applications/Inkscape.app/Contents/MacOS/inkscape")
        if macos_path.exists():
            return str(macos_path)
            
        return "inkscape"  # Hope for the best

    def convert_notebook(self, zip_path: Path, output_pdf: Path) -> bool:
        """Convert a .zip/.rmdoc notebook to a single PDF."""
        logger.info(f"Converting {zip_path.name} to PDF...")
        
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            
            # Extract
            extract_dir = temp_path / "extracted"
            extract_dir.mkdir()
            
            try:
                with zipfile.ZipFile(zip_path, 'r') as zf:
                    zf.extractall(extract_dir)
            except zipfile.BadZipFile:
                logger.error(f"Invalid zip file: {zip_path}")
                return False
                
            # Find and sort pages
            rm_files = self._get_sorted_rm_files(extract_dir)
            if not rm_files:
                logger.warning(f"No pages found in {zip_path.name}")
                return False
                
            # Convert pages
            pdf_pages = []
            for i, rm_file in enumerate(rm_files, 1):
                svg_file = temp_path / f"page_{i:03d}.svg"
                pdf_file = temp_path / f"page_{i:03d}.pdf"
                
                if self._convert_rm_to_svg(rm_file, svg_file):
                    if self._convert_svg_to_pdf(svg_file, pdf_file):
                        pdf_pages.append(pdf_file)
                    else:
                        logger.error(f"Failed to convert page {i} to PDF")
                else:
                    logger.error(f"Failed to convert page {i} to SVG")
            
            if not pdf_pages:
                return False
                
            # Merge
            return self._merge_pdfs(pdf_pages, output_pdf)

    def _get_sorted_rm_files(self, extract_dir: Path) -> List[Path]:
        """Find .rm files and sort them by page order."""
        rm_files = list(extract_dir.rglob("*.rm"))
        
        content_files = list(extract_dir.glob("*.content"))
        page_order = []
        
        if content_files:
            try:
                with open(content_files[0], 'r') as f:
                    content = json.load(f)
                    # Handle different content formats
                    if 'cPages' in content and 'pages' in content['cPages']:
                        page_order = [p.get('id', p) if isinstance(p, dict) else p 
                                      for p in content['cPages']['pages']]
                    elif 'pages' in content:
                        page_order = content['pages']
            except (json.JSONDecodeError, KeyError, IndexError):
                logger.warning("Failed to parse .content file for page order")
        
        if page_order:
            def get_order(rm_file):
                stem = rm_file.stem
                try:
                    return page_order.index(stem)
                except ValueError:
                    return 999
            return sorted(rm_files, key=get_order)
            
        return sorted(rm_files, key=lambda f: f.name)

    def _convert_rm_to_svg(self, rm_file: Path, output_svg: Path) -> bool:
        """Convert .rm to SVG using rmc."""
        # We invoke rmc as a library or subprocess?
        # Library is better if we want to catch exceptions, but CLI isolates crashes.
        # Given the "patched fork" situation, CLI via 'rmc' command seems safest if installed in env.
        # But we are potentially running inside the env where we installed it.
        # Let's try library call first, fallback to subprocess? 
        # Actually subprocess is safer for memory leaks and segfaults.
        
        cmd = ["rmc", "-t", "svg", "-o", str(output_svg), str(rm_file)]
        try:
            subprocess.run(cmd, check=True, capture_output=True)
            return output_svg.exists()
        except subprocess.CalledProcessError as e:
            logger.error(f"rmc failed: {e}")
            return False
        except FileNotFoundError:
            logger.error("rmc command not found")
            return False

    def _convert_svg_to_pdf(self, svg_file: Path, output_pdf: Path) -> bool:
        """Convert SVG to PDF using Inkscape."""
        cmd = [
            self.inkscape_binary,
            "--export-type=pdf",
            f"--export-filename={output_pdf}",
            str(svg_file)
        ]
        try:
            subprocess.run(cmd, check=True, capture_output=True)
            return output_pdf.exists()
        except subprocess.CalledProcessError as e:
            logger.error(f"inkscape failed: {e}")
            return False

    def _merge_pdfs(self, pdf_files: List[Path], output_pdf: Path) -> bool:
        """Merge PDFs using pypdf."""
        if PdfWriter is None:
            logger.error("pypdf not installed")
            return False
            
        try:
            merger = PdfWriter()
            for pdf in pdf_files:
                merger.append(str(pdf))
            merger.write(str(output_pdf))
            merger.close()
            return True
        except Exception as e:
            logger.error(f"Failed to merge PDFs: {e}")
            return False
