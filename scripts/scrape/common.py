#!/usr/bin/env python3
"""
Common utilities for VTK Python test scraping and analysis.
"""
from __future__ import annotations
import ast
import re
import json
import hashlib
from pathlib import Path
from typing import Dict, List, Set, Any, Optional
import requests
# PIL not needed for current functionality
# import io


def extract_vtk_classes_from_code(code: str) -> List[str]:
    """Extract VTK class names from Python test code using AST and regex."""
    classes = set()
    
    try:
        # Parse with AST for accurate analysis
        tree = ast.parse(code)
        
        # Walk the AST to find VTK-related nodes
        for node in ast.walk(tree):
            # Import statements: import vtk, from vtkmodules.* import Class
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.startswith('vtk'):
                        # Don't add 'vtk' module itself, look for usage
                        continue
                        
            elif isinstance(node, ast.ImportFrom):
                if node.module and 'vtk' in node.module:
                    for alias in node.names:
                        if alias.name.startswith('vtk'):
                            classes.add(alias.name)
            
            # Function calls: vtk.vtkActor(), vtkActor()
            elif isinstance(node, ast.Call):
                if isinstance(node.func, ast.Attribute):
                    # vtk.vtkActor()
                    if isinstance(node.func.value, ast.Name) and node.func.value.id == 'vtk':
                        if node.func.attr.startswith('vtk'):
                            classes.add(node.func.attr)
                elif isinstance(node.func, ast.Name):
                    # vtkActor()
                    if node.func.id.startswith('vtk'):
                        classes.add(node.func.id)
                        
    except SyntaxError:
        # Fallback to regex if AST parsing fails
        pass
    
    # Regex fallback patterns
    patterns = [
        r'from\s+vtkmodules\.[^\s]+\s+import\s+([^#\n]+)',  # from vtkmodules.* import Class
        r'vtk\.([A-Z][a-zA-Z0-9]*)',  # vtk.VtkClass
        r'\b(vtk[A-Z][a-zA-Z0-9]*)\s*\(',  # vtkClass()
        r'(\bvtk[A-Z][a-zA-Z0-9]*)\s*=',  # vtkClass = 
    ]
    
    for pattern in patterns:
        matches = re.findall(pattern, code)
        for match in matches:
            if isinstance(match, tuple):
                for m in match:
                    if m and m.startswith('vtk'):
                        classes.add(m.strip())
            else:
                if match and match.startswith('vtk'):
                    classes.add(match.strip())
    
    # Filter out common rendering classes to focus on domain-specific ones
    common_classes = {
        'vtkRenderWindow', 'vtkRenderWindowInteractor', 'vtkRenderer',
        'vtkInteractorStyleTrackballCamera', 'vtkCamera'
    }
    
    filtered_classes = [cls for cls in classes if cls not in common_classes]
    return sorted(filtered_classes)


def extract_vtk_methods_from_code(code: str) -> List[str]:
    """Extract VTK method calls from Python test code."""
    methods = set()
    
    # Common VTK method patterns
    patterns = [
        r'\.([A-Z][a-zA-Z0-9]*)\s*\(',  # .MethodName(
        r'->([A-Z][a-zA-Z0-9]*)\s*\(',  # ->MethodName( (rare in Python)
    ]
    
    for pattern in patterns:
        matches = re.findall(pattern, code)
        for match in matches:
            if match and match[0].isupper():  # VTK methods start with uppercase
                methods.add(match)
    
    # Filter common methods to focus on meaningful ones
    common_methods = {
        'SetInput', 'GetOutput', 'Update', 'Modified', 'Delete',
        'SetInputConnection', 'GetOutputPort', 'SetInputData'
    }
    
    filtered_methods = [method for method in methods if method not in common_methods]
    return sorted(filtered_methods)


def extract_test_functions_from_code(code: str) -> List[str]:
    """Extract test function names from Python test code."""
    functions = []
    
    try:
        tree = ast.parse(code)
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                # Look for test functions or main functions
                if (node.name.startswith('test') or 
                    node.name.startswith('Test') or 
                    node.name == 'main'):
                    functions.append(node.name)
    except SyntaxError:
        # Fallback to regex
        pattern = r'def\s+(test\w*|Test\w*|main)\s*\('
        matches = re.findall(pattern, code)
        functions.extend(matches)
    
    return functions


def classify_test_type(code: str, has_baseline_image: bool = False) -> str:
    """Classify test type based on code analysis."""
    code_lower = code.lower()
    
    # Visual test indicators
    if (has_baseline_image or 
        'renderwindow' in code_lower or
        'render' in code_lower or
        'actor' in code_lower or
        'mapper' in code_lower):
        return 'visual'
    
    # Integration test indicators
    if ('pipeline' in code_lower or
        'reader' in code_lower or
        'writer' in code_lower or
        'filter' in code_lower):
        return 'integration'
    
    # Default to unit test
    return 'unit'


def determine_vtk_module_from_path(file_path: Path) -> str:
    """Determine VTK module from file path."""
    parts = file_path.parts
    
    # Look for module patterns in path
    for i, part in enumerate(parts):
        if part in ['Filters', 'IO', 'Rendering', 'Common', 'Imaging', 'Graphics']:
            if i + 1 < len(parts):
                return f"{part}/{parts[i + 1]}"
            return part
    
    # Fallback patterns
    if 'Testing' in parts:
        idx = parts.index('Testing')
        if idx > 0:
            return parts[idx - 1]
    
    return 'Unknown'


def sanitize_filename(filename: str) -> str:
    """Sanitize filename for use in file system."""
    # Remove or replace invalid characters
    invalid_chars = '<>:"/\\|?*'
    for char in invalid_chars:
        filename = filename.replace(char, '_')
    
    # Remove extra whitespace and dots
    filename = re.sub(r'\s+', '_', filename.strip())
    filename = re.sub(r'\.+', '.', filename)
    
    # Limit length
    if len(filename) > 200:
        name, ext = filename.rsplit('.', 1) if '.' in filename else (filename, '')
        filename = name[:190] + ('.' + ext if ext else '')
    
    return filename


def compute_file_hash(content: str) -> str:
    """Compute SHA256 hash of file content."""
    return hashlib.sha256(content.encode('utf-8')).hexdigest()


def download_image(url: str, output_path: Path) -> bool:
    """Download image from URL and save to path."""
    try:
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        
        # Verify it's an image
        img = Image.open(io.BytesIO(response.content))
        img.verify()
        
        # Save the image
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, 'wb') as f:
            f.write(response.content)
        
        return True
        
    except Exception as e:
        print(f"Failed to download image {url}: {e}")
        return False


def parse_cmake_test_configuration(cmake_file: Path) -> Dict[str, Dict[str, Any]]:
    """Parse CMakeLists.txt file to extract test configurations."""
    if not cmake_file.exists():
        return {}
    
    try:
        content = cmake_file.read_text(encoding='utf-8')
    except Exception:
        return {}
    
    test_configs = {}
    
    # Find vtk_add_test_python calls
    # Pattern matches: vtk_add_test_python(test1.py test2.py,NO_VALID test3.py --arg value)
    pattern = r'vtk_add_test_python\s*\(([^)]+)\)'
    matches = re.findall(pattern, content, re.MULTILINE | re.DOTALL)
    
    for match in matches:
        # Clean up the match - remove comments and normalize whitespace
        lines = match.split('\n')
        cleaned_lines = []
        for line in lines:
            # Remove comments
            if '#' in line:
                line = line[:line.index('#')]
            cleaned_lines.append(line.strip())
        
        test_content = ' '.join(cleaned_lines).strip()
        
        # Split by whitespace and parse test entries
        parts = test_content.split()
        
        for part in parts:
            if not part or part.startswith('#'):
                continue
                
            # Parse test entry: test.py,NO_VALID,NO_RT or test.py --args
            test_parts = part.split(',')
            test_name = test_parts[0].strip()
            
            if test_name.endswith('.py'):
                test_configs[test_name] = {
                    'has_baseline': 'NO_VALID' not in test_parts,
                    'has_regression': 'NO_RT' not in test_parts,
                    'needs_data': 'NO_DATA' not in test_parts,
                    'flags': [flag.strip() for flag in test_parts[1:] if flag.strip()]
                }
    
    return test_configs


def generate_baseline_image_urls(test_file_path: Path, test_config: Dict[str, Any]) -> List[str]:
    """Generate baseline image URLs for VTK external data repositories."""
    if not test_config.get('has_baseline', False):
        return []
    
    test_stem = test_file_path.stem  # Without .py extension
    module_parts = test_file_path.parts
    
    # Determine module path for baseline location
    module_path = ""
    for i, part in enumerate(module_parts):
        if part == 'Testing' and i > 0:
            module_path = "/".join(module_parts[1:i])  # Skip 'vtk_repo' part
            break
    
    baseline_urls = []
    
    # VTK external data baseline URL patterns
    base_urls = [
        f"https://www.vtk.org/files/ExternalData/Testing/Data/Baseline/{module_path}",
        f"https://gitlab.kitware.com/vtk/vtk-test-data/-/raw/master/Data/Baseline/{module_path}",
    ]
    
    # Common baseline image naming patterns
    image_patterns = [
        f"{test_stem}.png",
        f"{test_stem}-image.png",
        f"{test_stem}_baseline.png",
    ]
    
    for base_url in base_urls:
        for pattern in image_patterns:
            baseline_urls.append(f"{base_url}/{pattern}")
    
    return baseline_urls


def find_baseline_images_from_cmake(test_file_path: Path, vtk_repo_path: Path) -> List[str]:
    """Find baseline images using CMake test configuration and external data URLs."""
    test_name = test_file_path.name  # Include .py extension
    
    # Find the CMakeLists.txt file for this test
    test_dir = test_file_path.parent
    cmake_file = test_dir / "CMakeLists.txt"
    
    # Parse CMake configuration
    test_configs = parse_cmake_test_configuration(cmake_file)
    test_config = test_configs.get(test_name, {})
    
    # Generate baseline image URLs for external VTK data
    baseline_urls = generate_baseline_image_urls(test_file_path, test_config)
    
    return baseline_urls


def find_baseline_images(test_file_path: Path, vtk_repo_path: Path) -> List[str]:
    """Find baseline images associated with a test file using CMake configuration."""
    return find_baseline_images_from_cmake(test_file_path, vtk_repo_path)


class JSONLWriter:
    """Context manager for writing JSONL files."""
    
    def __init__(self, file_path: Path):
        self.file_path = file_path
        self.file = None
    
    def __enter__(self):
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        self.file = open(self.file_path, 'w', encoding='utf-8')
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.file:
            self.file.close()
    
    def write(self, data: Dict[str, Any]):
        """Write a record to the JSONL file."""
        json_line = json.dumps(data, ensure_ascii=False)
        self.file.write(json_line + '\n')
        self.file.flush()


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
