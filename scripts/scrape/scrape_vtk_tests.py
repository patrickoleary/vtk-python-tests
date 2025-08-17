#!/usr/bin/env python3
"""
Scrape/collect Python test files from VTK source code repository.
Downloads VTK source code and extracts Python test files locally.
"""
from pathlib import Path
import sys
import os
import subprocess
import shutil
from typing import List, Dict, Any

# Add the project root to the path so we can import modules
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from scripts.scrape.common import (
    JSONLWriter, 
    extract_vtk_classes_from_code,
    extract_test_functions_from_code,
    classify_test_type,
    determine_vtk_module_from_path,
    compute_file_hash,
    extract_data_files_from_code
)

OUT = Path("data/processed/vtk_python_tests.jsonl")
VTK_SOURCE_DIR = Path("data/vtk_source")
VTK_REPO_URL = "https://github.com/Kitware/VTK.git"


def download_vtk_source():
    """Download VTK source code repository."""
    if VTK_SOURCE_DIR.exists():
        print(f"✅ VTK source already exists: {VTK_SOURCE_DIR}")
        return True
    
    print(f"📥 Downloading VTK source code...")
    try:
        # Clone the repository
        result = subprocess.run([
            "git", "clone", "--depth", "1", VTK_REPO_URL, str(VTK_SOURCE_DIR)
        ], check=True, capture_output=True, text=True)
        
        print(f"✅ VTK source downloaded to: {VTK_SOURCE_DIR}")
        return True
        
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to download VTK source: {e}")
        print(f"   stdout: {e.stdout}")
        print(f"   stderr: {e.stderr}")
        return False


def find_python_test_files() -> List[Path]:
    """Find all Python test files in the VTK source directory."""
    test_files = []
    
    # Common VTK test directory patterns
    test_patterns = [
        "**/Testing/Python/*.py",
        "**/Examples/Python/*.py",
        "**/Wrapping/Python/Testing/*.py"
    ]
    
    for pattern in test_patterns:
        found_files = list(VTK_SOURCE_DIR.glob(pattern))
        test_files.extend(found_files)
        print(f"🔍 Found {len(found_files)} files matching {pattern}")
    
    # Remove duplicates and sort
    test_files = sorted(set(test_files))
    print(f"📊 Total unique Python test files: {len(test_files)}")
    
    return test_files


def process_test_file(file_path: Path) -> Dict[str, Any]:
    """Process a single test file and extract metadata."""
    try:
        # Read file content
        content = file_path.read_text(encoding='utf-8')
    except Exception as e:
        print(f"❌ Failed to read {file_path}: {e}")
        return None
    
    # Get relative path from VTK source root
    try:
        relative_path = file_path.relative_to(VTK_SOURCE_DIR)
    except ValueError:
        relative_path = file_path
    
    # Extract metadata
    vtk_classes = extract_vtk_classes_from_code(content)
    test_functions = extract_test_functions_from_code(content)
    vtk_module = determine_vtk_module_from_path(relative_path)
    test_type = classify_test_type(content)
    file_hash = compute_file_hash(content)
    data_files = extract_data_files_from_code(content)
    
    # Create GitHub URL for the file
    github_url = f"https://github.com/Kitware/VTK/blob/master/{relative_path}"
    
    # Create test record
    test_record = {
        "id": f"vtk:{file_path.stem}",
        "url": github_url,
        "source_type": "vtk_repository",
        "language": "python",
        "title": file_path.stem,
        "description": f"VTK Python test from {vtk_module}",
        "code": content,
        "uses_symbols": vtk_classes,
        "test_functions": test_functions,
        "vtk_module": vtk_module,
        "test_type": test_type,
        "file_path": str(relative_path),
        "file_hash": file_hash,
        "file_size": len(content.encode('utf-8')),
        "data_files": list(data_files),
        "has_baseline": False  # Will be updated in setup phase
    }
    
    return test_record



def main():
    print("🕷️  Starting VTK Python test scraping...")
    
    # Download VTK source code
    if not download_vtk_source():
        print("❌ Failed to download VTK source code")
        return
    
    # Find all Python test files
    test_files = find_python_test_files()
    
    if not test_files:
        print("⚠️  No test files found, creating placeholder...")
        with JSONLWriter(OUT) as writer:
            writer.write({
                "id": "testing:placeholder",
                "url": "https://github.com/Kitware/VTK/tree/master/Testing",
                "source_type": "testing",
                "language": "python",
                "title": "VTK Testing (placeholder)",
                "description": "No test files found during scraping",
                "code": None,
                "uses_symbols": [],
                "has_baseline": False
            })
        print(f"Wrote placeholder -> {OUT}")
        return
    
    # Process test files and write to JSONL
    processed_count = 0
    with JSONLWriter(OUT) as writer:
        for file_path in test_files:
            print(f"📝 Processing: {file_path.name}")
            
            test_record = process_test_file(file_path)
            if test_record:
                writer.write(test_record)
                processed_count += 1
            
            # Process all files (removed testing limit)
    
    print(f"✅ Processed {processed_count} test files -> {OUT}")


if __name__ == "__main__":
    main()
