#!/usr/bin/env python3
"""
Clean script for VTK Python Tests
Removes generated files and optionally the virtual environment
"""

import argparse
import shutil
import glob
from pathlib import Path


def remove_path(path, description):
    """Remove a file or directory if it exists."""
    path = Path(path)
    if path.exists():
        print(f"{description}")
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()
        return True
    return False


def remove_python_cache():
    """Remove Python cache files and directories."""
    print("🐍 Removing Python cache...")
    
    # Remove __pycache__ directories
    for pycache_dir in glob.glob("**/__pycache__", recursive=True):
        shutil.rmtree(pycache_dir, ignore_errors=True)
    
    # Remove .pyc files
    for pyc_file in glob.glob("**/*.pyc", recursive=True):
        Path(pyc_file).unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description="Clean VTK Python Tests")
    parser.add_argument("--venv", action="store_true", help="Remove virtual environment")
    parser.add_argument("--data", action="store_true", help="Remove downloaded VTK data")
    parser.add_argument("--database", action="store_true", help="Remove test database")
    parser.add_argument("--all", action="store_true", help="Remove everything (data, docs, database, venv)")
    args = parser.parse_args()
    
    print("🧹 Cleaning VTK Python Tests...")
    
    # Clean generated documentation
    remove_path("docs/tests", "📝 Removing generated documentation...")
    
    # Clean baseline images summary
    remove_path("docs/tests/BASELINE_IMAGES.md", "📊 Removing baseline images summary...")
    
    # Always clean the test database (it's generated data)
    remove_path("data/processed/vtk_python_tests.jsonl", "📄 Removing test database...")
    
    # Clean baseline images
    remove_path("data/images/baselines", "🖼️  Removing baseline images...")
    
    # Always clean VTK source and data directories (they're downloaded/generated)
    remove_path("data/vtk_source", "🔧 Removing VTK source code...")
    remove_path("data/vtk_release_data", "📦 Removing VTK release data...")
    remove_path("data/downloads", "⬇️  Removing download cache...")
    
    # Clean virtual environment if requested
    if args.venv or args.all:
        remove_path(".venv", "🐍 Removing virtual environment...")
    
    # Clean all data directories if --all
    if args.all:
        remove_path("data", "🗄️  Removing all data...")
    
    # Clean Python cache
    remove_python_cache()
    
    print("")
    print("✅ Cleanup complete!")
    
    if args.all:
        print("🔄 To start fresh, run: python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt")
    elif args.venv:
        print("🔄 To recreate virtual environment, run: python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt")
    else:
        print("🔄 To rebuild, run: python build.py")


if __name__ == "__main__":
    main()
