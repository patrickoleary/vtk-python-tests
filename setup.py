#!/usr/bin/env python3
"""Setup script for VTK Python Tests project."""

import subprocess
import sys
import base64
from pathlib import Path


def run_command(cmd, description):
    """Run a command and handle errors."""
    print(f"🔧 {description}...")
    try:
        result = subprocess.run(cmd, shell=True, check=True, capture_output=True, text=True)
        print(f"✅ {description} completed")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ {description} failed:")
        print(f"   Command: {cmd}")
        print(f"   Error: {e.stderr}")
        return False


def setup_project():
    """Set up the project environment."""
    
    print("🚀 Setting up VTK Python Tests Project")
    print("=" * 45)
    
    # Check if we're in a virtual environment
    in_venv = hasattr(sys, 'real_prefix') or (hasattr(sys, 'base_prefix') and sys.base_prefix != sys.prefix)
    
    if not in_venv:
        print("⚠️  Warning: Not in a virtual environment!")
        print("   Consider creating one with: python -m venv .venv && source .venv/bin/activate")
        print()
    
    # Install requirements
    if not run_command("pip install -r requirements.txt", "Installing requirements"):
        return False
    
    # Create necessary directories
    dirs_to_create = [
        "data",
        "data/processed",
        "data/images/baselines", 
        "data/images/placeholders",
        "data/downloads",
        "docs",
        "docs/tests"
    ]
    
    for dir_path in dirs_to_create:
        Path(dir_path).mkdir(parents=True, exist_ok=True)
        print(f"📁 Created directory: {dir_path}/")
    
    # Create placeholder image if it doesn't exist
    placeholder_path = Path("data/images/placeholders/no_baseline.png")
    if not placeholder_path.exists():
        print("🖼️  Creating placeholder image...")
        # 1x1 transparent PNG in base64
        png_data = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==')
        placeholder_path.write_bytes(png_data)
        print("✅ Placeholder image created")
    
    print()
    print("✅ Setup completed successfully!")
    print()
    print("🎯 Next steps:")
    print("   1. Run: python build.py --scrape-only    # Create initial database")
    print("   2. Run: python build.py --setup-only     # Add baseline images")
    print("   3. Run: python build.py --docs-only      # Generate documentation")
    print("   4. Or: python build.py                   # Run complete workflow")
    print("   5. Clean: python clean.py --all          # Remove everything")
    
    return True


if __name__ == "__main__":
    success = setup_project()
    sys.exit(0 if success else 1)
