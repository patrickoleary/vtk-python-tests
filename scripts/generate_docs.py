#!/usr/bin/env python3
"""
Generate markdown documentation for VTK Python tests.

Creates comprehensive markdown files for each test including:
- Test overview and metadata
- Full Python code with syntax highlighting
- VTK classes and methods used
- Baseline images (for visual tests)
- Related tests and cross-references
"""
from __future__ import annotations
import json
import argparse
import re
import shutil
from pathlib import Path
from typing import Dict, List, Any, Optional, Set
from datetime import datetime


def sanitize_filename(filename: str) -> str:
    """Sanitize filename for markdown files."""
    # Remove file extension and invalid characters
    name = Path(filename).stem
    invalid_chars = '<>:"/\\|?*'
    for char in invalid_chars:
        name = name.replace(char, '_')
    return name.replace(' ', '_')


def extract_data_files_from_code(code: str) -> Set[str]:
    """Extract VTK data file paths from test code."""
    data_files = set()
    
    # Find VTK_DATA_ROOT + "/Data/..." patterns
    patterns = [
        r'VTK_DATA_ROOT\s*\+\s*["\']([^"\']+)["\']',
        r'vtkGetDataRoot\(\)\s*\+\s*["\']([^"\']+)["\']',
        r'["\'].*?/Data/([^"\']+)["\']'
    ]
    
    for pattern in patterns:
        matches = re.findall(pattern, code)
        for match in matches:
            if match.startswith('/Data/'):
                data_files.add(match[1:])  # Remove leading /
            elif 'Data/' in match:
                data_files.add(match)
    
    return data_files


def copy_data_files(data_files: Set[str], source_data_dir: Path, target_data_dir: Path) -> int:
    """Copy VTK data files to docs/tests/Data directory."""
    copied_count = 0
    target_data_dir.mkdir(parents=True, exist_ok=True)
    
    for data_file in data_files:
        # Look for the file/directory in VTK data directories
        source_file = source_data_dir / "Testing" / data_file
        if not source_file.exists():
            # Try other common locations
            for subdir in ["Testing/Data", "Data"]:
                alt_source = source_data_dir / subdir / data_file
                if alt_source.exists():
                    source_file = alt_source
                    break
        
        if source_file.exists():
            target_file = target_data_dir / data_file
            target_file.parent.mkdir(parents=True, exist_ok=True)
            try:
                if source_file.is_dir():
                    # Copy directory recursively
                    if target_file.exists():
                        shutil.rmtree(target_file)
                    shutil.copytree(source_file, target_file)
                    copied_count += len(list(source_file.rglob('*')))
                else:
                    # Copy single file
                    shutil.copy2(source_file, target_file)
                    copied_count += 1
            except Exception as e:
                print(f"⚠️  Failed to copy {data_file}: {e}")
    
    return copied_count


def generate_test_markdown(test_data: Dict[str, Any], output_dir: Path, 
                          vtk_classes_info: Optional[Dict[str, str]] = None,
                          vtk_data_dir: Optional[Path] = None) -> Path:
    """Generate markdown documentation for a single test."""
    
    # Determine output path based on module
    module = test_data.get('vtk_module', 'Unknown')
    module_parts = module.split('/')
    
    # Create nested directory structure
    doc_dir = output_dir
    for part in module_parts:
        doc_dir = doc_dir / sanitize_filename(part)
    doc_dir.mkdir(parents=True, exist_ok=True)
    
    # Generate markdown filename
    test_name = sanitize_filename(test_data.get('title', 'UnknownTest'))
    markdown_file = doc_dir / f"{test_name}.md"
    
    # Extract and copy data files if VTK data directory is provided
    if vtk_data_dir:
        code = test_data.get('code', '')
        data_files = extract_data_files_from_code(code)
        if data_files:
            docs_data_dir = output_dir.parent / 'Data'
            copy_data_files(data_files, vtk_data_dir, docs_data_dir)
    
    # Generate markdown content
    content = generate_markdown_content(test_data, vtk_classes_info)
    
    # Write markdown file
    with open(markdown_file, 'w', encoding='utf-8') as f:
        f.write(content)
    
    return markdown_file


def generate_markdown_content(test_data: Dict[str, Any], 
                            vtk_classes_info: Optional[Dict[str, str]] = None) -> str:
    """Generate the markdown content for a test."""
    
    title = test_data.get('title', 'Unknown Test')
    module = test_data.get('module', 'Unknown')
    test_type = test_data.get('test_type', 'unknown')
    description = test_data.get('description', 'VTK Python test')
    code = test_data.get('code', '')
    vtk_classes = test_data.get('vtk_classes', [])
    vtk_methods = test_data.get('vtk_methods', [])
    baseline_images = test_data.get('baseline_images', [])
    test_functions = test_data.get('test_functions', [])
    url = test_data.get('url', '')
    
    # Start building markdown content
    lines = []
    
    # Title and metadata
    lines.append(f"# {title}")
    lines.append("")
    lines.append(f"**Module**: {module}  ")
    lines.append(f"**Test Type**: {test_type.title()}  ")
    if url:
        lines.append(f"**Source**: [{title}]({url})  ")
    lines.append(f"**Generated**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("")
    
    # Description
    if description and description != 'VTK Python test':
        lines.append("## Description")
        lines.append("")
        lines.append(description)
        lines.append("")
    
    # Test overview
    lines.append("## Test Overview")
    lines.append("")
    if test_functions:
        lines.append("**Test Functions:**")
        for func in test_functions:
            lines.append(f"- `{func}()`")
        lines.append("")
    
    # VTK Classes section
    if vtk_classes:
        lines.append("## VTK Classes Used")
        lines.append("")
        lines.append("| Class | Description |")
        lines.append("|-------|-------------|")
        
        for cls in sorted(vtk_classes):
            description = vtk_classes_info.get(cls, "VTK class") if vtk_classes_info else "VTK class"
            lines.append(f"| `{cls}` | {description} |")
        lines.append("")
        
        # VTK Methods if available
        if vtk_methods:
            lines.append("### Key VTK Methods")
            lines.append("")
            for method in sorted(vtk_methods):
                lines.append(f"- `{method}()`")
            lines.append("")
    
    # Baseline Images section - check for both old and new baseline formats
    baseline_image_path = test_data.get('baseline_image')
    has_baseline = test_data.get('has_baseline', False)
    
    if has_baseline and baseline_image_path:
        lines.append("## Baseline Image")
        lines.append("")
        
        # Use simple relative path - image is in same directory as markdown file
        baseline_path = Path(baseline_image_path)
        img_name = baseline_path.name
        
        lines.append(f"![Baseline Image]({img_name})")
        lines.append("")
        lines.append("**Expected Output**: This image shows the expected visual output when the test is run successfully.")
        lines.append("")
    elif baseline_images:
        # Legacy support for old baseline_images format
        lines.append("## Visual Results")
        lines.append("")
        lines.append("This test generates visual output with the following baseline images:")
        lines.append("")
        
        for img_path in baseline_images:
            img_name = Path(img_path).name
            lines.append(f"### {img_name}")
            lines.append("")
            # Use relative path to images directory
            relative_img_path = f"../../../data/images/baselines/{img_name}"
            lines.append(f"![{img_name}]({relative_img_path})")
            lines.append("")
            lines.append(f"**Baseline**: `{img_path}`")
            lines.append("")
    
    # Python Code section
    lines.append("## Python Code")
    lines.append("")
    lines.append("```python")
    lines.append(code)
    lines.append("```")
    lines.append("")
    
    # Code Analysis section
    lines.append("## Code Analysis")
    lines.append("")
    
    # Import analysis
    import_lines = [line.strip() for line in code.split('\n') 
                   if line.strip().startswith(('import ', 'from '))]
    if import_lines:
        lines.append("### Imports")
        lines.append("```python")
        for imp in import_lines:
            lines.append(imp)
        lines.append("```")
        lines.append("")
    
    # VTK Pipeline analysis
    if any(keyword in code.lower() for keyword in ['reader', 'filter', 'mapper', 'actor']):
        lines.append("### VTK Pipeline")
        lines.append("")
        lines.append("This test demonstrates a VTK pipeline with the following components:")
        lines.append("")
        
        pipeline_components = []
        if 'reader' in code.lower():
            pipeline_components.append("📖 **Data Reader** - Loads input data")
        if 'filter' in code.lower():
            pipeline_components.append("⚙️ **Data Filter** - Processes/transforms data")
        if 'mapper' in code.lower():
            pipeline_components.append("🗺️ **Data Mapper** - Maps data to graphics primitives")
        if 'actor' in code.lower():
            pipeline_components.append("🎭 **Actor** - Represents rendered object")
        if 'renderer' in code.lower():
            pipeline_components.append("🎨 **Renderer** - Renders the scene")
        
        for component in pipeline_components:
            lines.append(f"- {component}")
        lines.append("")
    
    # Related Information
    lines.append("## Related Information")
    lines.append("")
    lines.append("### Module Documentation")
    lines.append(f"- [VTK {module} Module Documentation](https://vtk.org/doc/nightly/html/)")
    lines.append("")
    
    if vtk_classes:
        lines.append("### Class Documentation")
        for cls in sorted(vtk_classes[:5]):  # Limit to first 5 classes
            lines.append(f"- [{cls}](https://vtk.org/doc/nightly/html/class{cls}.html)")
        lines.append("")
    
    # Footer
    lines.append("---")
    lines.append("")
    lines.append("*Generated from VTK Python test analysis*")
    
    return '\n'.join(lines)


def load_test_data(jsonl_file: Path) -> List[Dict[str, Any]]:
    """Load test data from JSONL file."""
    tests = []
    
    if not jsonl_file.exists():
        print(f"Warning: Test data file not found: {jsonl_file}")
        return tests
    
    with open(jsonl_file, 'r', encoding='utf-8') as f:
        for line_num, line in enumerate(f, 1):
            try:
                test_data = json.loads(line.strip())
                tests.append(test_data)
            except json.JSONDecodeError as e:
                print(f"Warning: Invalid JSON on line {line_num}: {e}")
    
    return tests


def load_vtk_classes_info(info_file: Path) -> Dict[str, str]:
    """Load VTK class descriptions if available."""
    if not info_file.exists():
        return {}
    
    try:
        with open(info_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        print(f"Warning: Could not load VTK class info: {e}")
        return {}


def generate_index_page(tests: List[Dict[str, Any]], output_dir: Path):
    """Generate an index page for all tests."""
    
    # Group tests by module
    modules = {}
    for test in tests:
        module = test.get('module', 'Unknown')
        if module not in modules:
            modules[module] = []
        modules[module].append(test)
    
    # Generate index content
    lines = []
    lines.append("# VTK Python Tests Documentation")
    lines.append("")
    lines.append(f"Generated documentation for {len(tests)} VTK Python tests.")
    lines.append("")
    lines.append(f"**Last Updated**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("")
    
    # Statistics
    test_types = {}
    total_classes = set()
    
    for test in tests:
        test_type = test.get('test_type', 'unknown')
        test_types[test_type] = test_types.get(test_type, 0) + 1
        total_classes.update(test.get('vtk_classes', []))
    
    lines.append("## Statistics")
    lines.append("")
    lines.append(f"- **Total Tests**: {len(tests)}")
    lines.append(f"- **Modules**: {len(modules)}")
    lines.append(f"- **Unique VTK Classes**: {len(total_classes)}")
    lines.append("")
    
    lines.append("### Test Types")
    for test_type, count in sorted(test_types.items()):
        lines.append(f"- **{test_type.title()}**: {count}")
    lines.append("")
    
    # Module index
    lines.append("## Tests by Module")
    lines.append("")
    
    for module in sorted(modules.keys()):
        module_tests = modules[module]
        lines.append(f"### {module} ({len(module_tests)} tests)")
        lines.append("")
        
        for test in sorted(module_tests, key=lambda x: x.get('title', '')):
            title = test.get('title', 'Unknown Test')
            test_type = test.get('test_type', 'unknown')
            
            # Generate relative path to test markdown
            module_parts = module.split('/')
            path_parts = [sanitize_filename(part) for part in module_parts]
            test_file = sanitize_filename(title) + '.md'
            relative_path = '/'.join(path_parts + [test_file])
            
            lines.append(f"- [{title}]({relative_path}) *({test_type})*")
        
        lines.append("")
    
    # Write index file
    index_file = output_dir / "index.md"
    with open(index_file, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
    
    print(f"Generated index page: {index_file}")


def main():
    parser = argparse.ArgumentParser(description="Generate markdown documentation for VTK Python tests")
    parser.add_argument("--input", type=Path, 
                       default=Path("data/processed/vtk_python_tests.jsonl"),
                       help="Input JSONL file with test data")
    parser.add_argument("--output", type=Path,
                       default=Path("docs/tests"),
                       help="Output directory for markdown files")
    parser.add_argument("--vtk-classes-info", type=Path,
                       help="Optional JSON file with VTK class descriptions")
    parser.add_argument("--vtk-data-dir", type=Path,
                       default=Path("data/vtk_release_data"),
                       help="VTK data directory for copying test data files")
    parser.add_argument("--module", type=str,
                       help="Generate docs for specific module only")
    parser.add_argument("--clean", action="store_true",
                       help="Clean output directory before generating")
    
    args = parser.parse_args()
    
    # Clean output directory if requested
    if args.clean and args.output.exists():
        import shutil
        shutil.rmtree(args.output)
    
    # Create output directory
    args.output.mkdir(parents=True, exist_ok=True)
    
    # Load test data
    print(f"Loading test data from {args.input}")
    tests = load_test_data(args.input)
    
    if not tests:
        print("No test data found!")
        return 1
    
    # Filter by module if specified
    if args.module:
        tests = [test for test in tests if test.get('module', '').startswith(args.module)]
        print(f"Filtered to {len(tests)} tests for module: {args.module}")
    
    # Load VTK class information if available
    vtk_classes_info = {}
    if args.vtk_classes_info:
        vtk_classes_info = load_vtk_classes_info(args.vtk_classes_info)
        print(f"Loaded descriptions for {len(vtk_classes_info)} VTK classes")
    
    # Generate markdown files
    print(f"Generating markdown documentation for {len(tests)} tests...")
    
    generated_files = []
    data_files_copied = 0
    
    for i, test in enumerate(tests, 1):
        try:
            markdown_file = generate_test_markdown(test, args.output, vtk_classes_info, args.vtk_data_dir)
            generated_files.append(markdown_file)
            
            if i % 50 == 0:
                print(f"Generated {i}/{len(tests)} files...")
                
        except Exception as e:
            test_title = test.get('title', 'Unknown')
            print(f"Error generating docs for {test_title}: {e}")
    
    # Generate index page
    generate_index_page(tests, args.output)
    
    # Count data files in docs/tests/Data
    docs_data_dir = args.output.parent / 'Data'
    if docs_data_dir.exists():
        data_files_count = len(list(docs_data_dir.rglob('*')))
        print(f"📁 Copied {data_files_count} data files to {docs_data_dir}")
    
    print(f"\nDocumentation generation complete!")
    print(f"Generated {len(generated_files)} markdown files in {args.output}")
    print(f"Index page: {args.output}/index.md")
    
    return 0


if __name__ == "__main__":
    exit(main())
