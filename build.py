#!/usr/bin/env python3
"""
Build script for VTK Python Tests
Runs the complete workflow: scrape -> setup -> generate docs
"""

import sys
import subprocess
import argparse
from pathlib import Path


def run_python_module(module, args=None, use_venv=True):
    """Run a Python module with optional virtual environment."""
    if use_venv:
        if Path(".venv/bin/python").exists():  # Unix/macOS
            python_cmd = ".venv/bin/python"
        elif Path(".venv/Scripts/python.exe").exists():  # Windows
            python_cmd = ".venv/Scripts/python.exe"
        else:
            print("❌ Virtual environment not found. Run 'python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt' first.")
            sys.exit(1)
    else:
        python_cmd = sys.executable
    
    cmd = [python_cmd, "-m", module]
    if args:
        cmd.extend(args)
    
    try:
        result = subprocess.run(cmd, check=True)
        return result.returncode == 0
    except subprocess.CalledProcessError as e:
        print(f"❌ Command failed: {' '.join(cmd)}")
        return False


def run_script(script_path, args=None, use_venv=True):
    """Run a Python script with optional virtual environment."""
    if use_venv:
        if Path(".venv/bin/python").exists():  # Unix/macOS
            python_cmd = ".venv/bin/python"
        elif Path(".venv/Scripts/python.exe").exists():  # Windows
            python_cmd = ".venv/Scripts/python.exe"
        else:
            print("❌ Virtual environment not found. Run 'python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt' first.")
            sys.exit(1)
    else:
        python_cmd = sys.executable
    
    cmd = [python_cmd, script_path]
    if args:
        cmd.extend(args)
    
    try:
        result = subprocess.run(cmd, check=True)
        return result.returncode == 0
    except subprocess.CalledProcessError as e:
        print(f"❌ Command failed: {' '.join(cmd)}")
        return False


def main():
    parser = argparse.ArgumentParser(description="Build VTK Python Tests Documentation")
    parser.add_argument("--scrape-only", action="store_true", help="Only run scraping step")
    parser.add_argument("--setup-only", action="store_true", help="Only run setup step (requires existing database)")
    parser.add_argument("--docs-only", action="store_true", help="Only generate documentation (requires setup)")
    parser.add_argument("--clean", action="store_true", help="Clean existing docs before generating")
    args = parser.parse_args()
    
    print("🚀 Building VTK Python Tests Documentation...")
    
    # Check if virtual environment exists
    if not (Path(".venv/bin").exists() or Path(".venv/Scripts").exists()):
        print("❌ Virtual environment not found. Run 'python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt' first.")
        sys.exit(1)
    
    # Step 1: Scrape VTK tests (creates initial database)
    if not args.setup_only and not args.docs_only:
        print("🕷️  Step 1: Scraping VTK Python tests...")
        if not run_script("scripts/scrape/scrape_vtk_tests.py"):
            print("❌ Scraping failed")
            sys.exit(1)
        
        if args.scrape_only:
            print("✅ Scraping complete!")
            print("📄 Database: data/processed/vtk_python_tests.jsonl")
            return
    
    # Step 2: Setup baseline images
    if not args.scrape_only and not args.docs_only:
        print("📦 Step 2: Setting up baseline images...")
        if not run_script("scripts/setup_vtk_test_database.py"):
            print("❌ Setup failed")
            sys.exit(1)
        
        if args.setup_only:
            print("✅ Setup complete!")
            print("📄 Database: data/processed/vtk_python_tests.jsonl (with baseline metadata)")
            print("🖼️  Images: data/images/baselines/")
            return
    
    # Step 3: Generate documentation
    if not args.scrape_only and not args.setup_only:
        print("📝 Step 3: Generating documentation...")
        doc_args = ["--clean"] if args.clean else []
        if not run_script("scripts/generate_docs.py", doc_args):
            print("❌ Documentation generation failed")
            sys.exit(1)
    
    print("")
    print("✅ Build complete!")
    print("📄 Database: data/processed/vtk_python_tests.jsonl")
    print("🖼️  Baseline Images: data/images/baselines/ (672 images)")
    print("📝 Documentation: docs/tests/ (909 test files + index)")
    print("📊 Summary: docs/tests/BASELINE_IMAGES.md")


if __name__ == "__main__":
    main()
