#!/usr/bin/env python3
"""
VTK Test Database Setup Script
Downloads VTK data, maps baseline images to tests, and organizes everything properly.
"""

import os
import sys
import subprocess
import json
import shutil
import requests
import tarfile
from pathlib import Path
from typing import Dict, List, Optional, Set
import re
import hashlib

class VTKTestDatabaseSetup:
    """Complete VTK test database setup with proper image organization."""
    
    def __init__(self, base_dir: Path):
        self.base_dir = Path(base_dir)
        self.data_dir = self.base_dir / "data"
        self.vtk_data_dir = self.data_dir / "vtk_release_data"
        self.images_dir = self.base_dir / "data" / "images"
        self.baselines_dir = self.images_dir / "baselines"
        self.database_file = self.data_dir / "processed" / "vtk_python_tests.jsonl"
        
        # Create directories
        self.baselines_dir.mkdir(parents=True, exist_ok=True)
        
        # VTK data URL
        self.vtk_data_url = "https://vtk.org/files/release/9.5/VTKDataFiles-9.5.0.tar.gz"
        self.vtk_data_archive = self.data_dir / "downloads" / "VTKDataFiles-9.5.0.tar.gz"
        
        # Results tracking
        self.results = {
            'download_success': False,
            'extraction_success': False,
            'tests_processed': 0,
            'images_mapped': 0,
            'images_copied': 0,
            'database_updated': False,
            'errors': []
        }
    
    def download_vtk_data(self) -> bool:
        """Download VTK data files if not already present."""
        if self.vtk_data_archive.exists():
            print(f"✅ VTK data archive already exists: {self.vtk_data_archive}")
            self.results['download_success'] = True
            return True
        
        print("📥 Downloading VTK 9.5.0 data files...")
        self.vtk_data_archive.parent.mkdir(parents=True, exist_ok=True)
        
        try:
            response = requests.get(self.vtk_data_url, stream=True)
            response.raise_for_status()
            
            total_size = int(response.headers.get('content-length', 0))
            downloaded = 0
            
            with open(self.vtk_data_archive, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
                        downloaded += len(chunk)
                        if total_size > 0:
                            progress = (downloaded / total_size) * 100
                            print(f"\r📊 Progress: {progress:.1f}%", end='')
            
            print(f"\n✅ Downloaded: {self.vtk_data_archive}")
            self.results['download_success'] = True
            return True
            
        except Exception as e:
            self.results['errors'].append(f"Download failed: {e}")
            print(f"❌ Download failed: {e}")
            return False
    
    def extract_vtk_data(self) -> bool:
        """Extract VTK data files."""
        if self.vtk_data_dir.exists():
            print(f"✅ VTK data already extracted: {self.vtk_data_dir}")
            self.results['extraction_success'] = True
            return True
        
        if not self.vtk_data_archive.exists():
            self.results['errors'].append("VTK data archive not found")
            return False
        
        print("📦 Extracting VTK data files...")
        
        try:
            with tarfile.open(self.vtk_data_archive, 'r:gz') as tar:
                tar.extractall(path=self.data_dir)
            
            # Find extracted directory and rename to standard name
            for item in self.data_dir.iterdir():
                if item.is_dir() and 'VTK' in item.name and item != self.vtk_data_dir:
                    item.rename(self.vtk_data_dir)
                    break
            
            if self.vtk_data_dir.exists():
                print(f"✅ Extracted to: {self.vtk_data_dir}")
                self.results['extraction_success'] = True
                return True
            else:
                self.results['errors'].append("Extraction failed - directory not found")
                return False
                
        except Exception as e:
            self.results['errors'].append(f"Extraction failed: {e}")
            print(f"❌ Extraction failed: {e}")
            return False
    
    def load_test_database(self) -> List[Dict]:
        """Load existing test database."""
        if not self.database_file.exists():
            self.results['errors'].append("Test database not found")
            return []
        
        tests = []
        try:
            with open(self.database_file, 'r') as f:
                for line in f:
                    if line.strip():
                        tests.append(json.loads(line))
            print(f"📚 Loaded {len(tests)} tests from database")
            return tests
        except Exception as e:
            self.results['errors'].append(f"Failed to load database: {e}")
            return []
    
    def find_baseline_images(self) -> Dict[str, str]:
        """Find all baseline images and create test name mapping."""
        baseline_map = {}
        
        if not self.vtk_data_dir.exists():
            return baseline_map
        
        print("🔍 Mapping baseline images to test names...")
        
        # Find all PNG files in Baseline directories
        for baseline_dir in self.vtk_data_dir.rglob("Baseline"):
            if baseline_dir.is_dir():
                for png_file in baseline_dir.glob("*.png"):
                    # Extract test name from filename
                    test_name = png_file.stem
                    
                    # Handle variations like TestName_1.png, TestName_2.png
                    base_test_name = re.sub(r'_\d+$', '', test_name)
                    
                    # Store both the exact name and base name
                    baseline_map[test_name] = str(png_file)
                    if base_test_name != test_name:
                        baseline_map[base_test_name] = str(png_file)
        
        print(f"📊 Found {len(baseline_map)} baseline image mappings")
        return baseline_map
    
    def map_tests_to_images(self, tests: List[Dict], baseline_map: Dict[str, str]) -> List[Dict]:
        """Map tests to their baseline images and copy images to proper locations."""
        updated_tests = []
        
        print("🔗 Mapping tests to baseline images...")
        
        for test in tests:
            test_name = test.get('title', '')  # Use 'title' instead of 'test_name'
            updated_test = test.copy()
            
            # Look for baseline image
            baseline_image = None
            baseline_source = None
            
            # Try exact match first
            if test_name in baseline_map:
                baseline_source = baseline_map[test_name]
                baseline_image = self._copy_baseline_image(test_name, baseline_source, updated_test.get('vtk_module'))
            else:
                # Try variations
                variations = [
                    test_name,
                    test_name.replace('Test', ''),
                    f"Test{test_name}",
                    test_name + '_1',
                    test_name + '_2'
                ]
                
                for variation in variations:
                    if variation in baseline_map:
                        baseline_source = baseline_map[variation]
                        baseline_image = self._copy_baseline_image(test_name, baseline_source, updated_test.get('vtk_module'))
                        break
            
            # Update test record
            if baseline_image:
                updated_test['baseline_image'] = str(baseline_image.relative_to(self.base_dir))
                updated_test['baseline_source'] = baseline_source
                updated_test['has_baseline'] = True
                self.results['images_mapped'] += 1
            else:
                updated_test['has_baseline'] = False
            
            updated_tests.append(updated_test)
            self.results['tests_processed'] += 1
        
        return updated_tests
    
    def _copy_baseline_image(self, test_name: str, source_path: str, vtk_module: str = None) -> Optional[Path]:
        """Copy baseline image to proper location organized by module."""
        try:
            source = Path(source_path)
            if not source.exists():
                return None
            
            # Create module-based directory structure in docs/tests/
            if vtk_module and vtk_module != 'Unknown':
                module_parts = vtk_module.split('/')
                docs_dir = self.base_dir / 'docs' / 'tests'
                for part in module_parts:
                    docs_dir = docs_dir / part
                docs_dir.mkdir(parents=True, exist_ok=True)
                dest = docs_dir / f"{test_name}.png"
            else:
                # Fallback to centralized location
                dest = self.baselines_dir / f"{test_name}.png"
            
            # Copy image
            shutil.copy2(source, dest)
            self.results['images_copied'] += 1
            
            return dest
            
        except Exception as e:
            self.results['errors'].append(f"Failed to copy {test_name}: {e}")
            return None
    
    def update_database(self, updated_tests: List[Dict]) -> bool:
        """Update the test database with baseline image information."""
        try:
            # Write updated database
            with open(self.database_file, 'w') as f:
                for test in updated_tests:
                    f.write(json.dumps(test) + '\n')
            
            print(f"✅ Updated database: {self.database_file}")
            self.results['database_updated'] = True
            return True
            
        except Exception as e:
            self.results['errors'].append(f"Failed to update database: {e}")
            return False
    
    def create_documentation(self, updated_tests: List[Dict]) -> None:
        """Create markdown documentation for baseline images."""
        docs_dir = Path("docs/tests")
        docs_dir.mkdir(parents=True, exist_ok=True)
        doc_file = docs_dir / "BASELINE_IMAGES.md"
        
        # Count statistics
        tests_with_images = [t for t in updated_tests if t.get('has_baseline')]
        tests_by_module = {}
        
        for test in tests_with_images:
            module = test.get('module', 'Unknown')
            if module not in tests_by_module:
                tests_by_module[module] = []
            tests_by_module[module].append(test)
        
        # Generate documentation
        doc_content = f"""# VTK Python Test Baseline Images

## Overview
This directory contains baseline images for VTK Python tests, organized by test name.

- **Total Tests**: {len(updated_tests):,}
- **Tests with Baseline Images**: {len(tests_with_images):,}
- **Coverage**: {len(tests_with_images)/len(updated_tests)*100:.1f}%
- **Source**: VTK 9.5.0 Official Release Data

## Directory Structure
```
data/images/baselines/
├── TestBarGraph.png
├── TestLinePlot.png
├── TestScatterPlot.png
└── [other test baseline images]
```

## Tests by Module

"""
        
        for module, tests in sorted(tests_by_module.items()):
            doc_content += f"### {module}\n"
            doc_content += f"**{len(tests)} tests with baseline images**\n\n"
            
            for test in sorted(tests, key=lambda x: x.get('title', '')):
                test_name = test.get('title', '')
                baseline_path = test.get('baseline_image', '')
                doc_content += f"- **{test_name}** - `{baseline_path}`\n"
            
            doc_content += "\n"
        
        doc_content += f"""
## Usage

### In MCP Responses
```python
# Example: Show baseline image for a test
baseline_path = "data/images/baselines/TestBarGraph.png"
```

### In Documentation
```markdown
![TestBarGraph Baseline](../images/baselines/TestBarGraph.png)
```

### For Test Validation
```python
import vtk
from pathlib import Path

def compare_with_baseline(test_name, generated_image):
    baseline_path = Path("data/images/baselines") / f"{test_name}.png"
    if baseline_path.exists():
        # Perform image comparison
        return compare_images(generated_image, baseline_path)
    return False
```

## Maintenance

This documentation is automatically generated by `setup_vtk_test_database.py`.
To update:

```bash
python scripts/setup_vtk_test_database.py
```
"""
        
        with open(doc_file, 'w') as f:
            f.write(doc_content)
        
        print(f"📄 Created documentation: {doc_file}")
    
    def cleanup_old_scripts(self) -> None:
        """Remove obsolete image generation scripts."""
        obsolete_scripts = [
            "generate_baseline_images_v2.py",
            "generate_simple_visuals.py", 
            "generate_chart_images.py",
            "extract_real_vtk_tests.py",
            "extract_working_tests.py",
            "copy_baseline_images.py"
        ]
        
        scripts_dir = self.base_dir / "scripts"
        removed = []
        
        for script_name in obsolete_scripts:
            script_path = scripts_dir / script_name
            if script_path.exists():
                script_path.unlink()
                removed.append(script_name)
        
        if removed:
            print(f"🗑️  Removed obsolete scripts: {', '.join(removed)}")
    
    def run_complete_setup(self) -> Dict:
        """Run the complete VTK test database setup process."""
        print("🚀 Starting VTK Test Database Setup...")
        
        # Step 1: Download VTK data
        if not self.download_vtk_data():
            return self.results
        
        # Step 2: Extract VTK data
        if not self.extract_vtk_data():
            return self.results
        
        # Step 3: Load test database
        tests = self.load_test_database()
        if not tests:
            return self.results
        
        # Step 4: Find baseline images
        baseline_map = self.find_baseline_images()
        
        # Step 5: Map tests to images
        updated_tests = self.map_tests_to_images(tests, baseline_map)
        
        # Step 6: Update database
        if not self.update_database(updated_tests):
            return self.results
        
        # Step 7: Create documentation
        self.create_documentation(updated_tests)
        
        # Step 8: Cleanup old scripts
        self.cleanup_old_scripts()
        
        # Final summary
        print(f"\n🎉 VTK Test Database Setup Complete!")
        print(f"📊 Tests processed: {self.results['tests_processed']}")
        print(f"🖼️  Images mapped: {self.results['images_mapped']}")
        print(f"📁 Images copied: {self.results['images_copied']}")
        print(f"📚 Database updated: {self.results['database_updated']}")
        
        if self.results['errors']:
            print(f"⚠️  Errors encountered: {len(self.results['errors'])}")
        
        return self.results


def main():
    """Main function."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Setup VTK test database with baseline images")
    parser.add_argument('--output', type=str, help='Output JSON file for results')
    
    args = parser.parse_args()
    
    base_dir = Path(__file__).parent.parent
    setup = VTKTestDatabaseSetup(base_dir)
    
    results = setup.run_complete_setup()
    
    if args.output:
        with open(args.output, 'w') as f:
            json.dump(results, f, indent=2, default=str)
        print(f"💾 Results saved to: {args.output}")
    
    return results


if __name__ == "__main__":
    main()
