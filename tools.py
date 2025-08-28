import os
import requests
import time
from typing import Dict, Any, List
from abc import ABC, abstractmethod
import hashlib

class ToolInterface(ABC):
    """Abstract base class for all tools"""
    
    @abstractmethod
    def execute(self, **kwargs) -> str:
        """Execute the tool with given parameters"""
        pass
    
    @abstractmethod
    def describe(self) -> Dict[str, Any]:
        """Return tool description and parameters"""
        pass
    
    def validate_input(self, **kwargs) -> bool:
        """Validate input parameters"""
        return True

class WebSearchTool(ToolInterface):
    def __init__(self, timeout: int = 10):
        self.timeout = timeout
        self.name = "web_search"
    
    def execute(self, query: str, num_results: int = 3) -> str:
        """Search the web using DuckDuckGo API"""
        try:
            if not self.validate_input(query=query, num_results=num_results):
                return "Error: Invalid input parameters"
                
            url = "https://api.duckduckgo.com/"
            params = {
                'q': query,
                'format': 'json',
                'no_html': '1',
                'skip_disambig': '1'
            }
            
            response = requests.get(url, params=params, timeout=self.timeout)
            response.raise_for_status()
            data = response.json()
            
            if data.get('AbstractText'):
                return f"Search Results for '{query}':\n\nSummary: {data['AbstractText']}"
            elif data.get('RelatedTopics'):
                results = []
                for topic in data['RelatedTopics'][:num_results]:
                    if 'Text' in topic:
                        results.append(f"• {topic['Text']}")
                return f"Search Results for '{query}':\n\n" + "\n".join(results)
            else:
                return f"No relevant results found for '{query}'"
                
        except requests.Timeout:
            return "Error: Search request timed out. Please try again."
        except requests.RequestException as e:
            return f"Error: Unable to perform web search. {str(e)}"
        except Exception as e:
            return f"Error: Unexpected error during web search. {str(e)}"
    
    def validate_input(self, query: str, num_results: int) -> bool:
        """Validate search parameters"""
        return (
            isinstance(query, str) and 
            len(query.strip()) > 0 and 
            len(query) <= 200 and
            isinstance(num_results, int) and
            1 <= num_results <= 10
        )
    
    def describe(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": "Search the web for current information",
            "parameters": {
                "query": {"type": "string", "description": "Search query", "required": True},
                "num_results": {"type": "integer", "description": "Number of results (1-10)", "default": 3}
            },
            "examples": [
                "Search for 'current Bitcoin price'",
                "Find information about 'machine learning trends 2025'"
            ]
        }

class FileReadTool(ToolInterface):
    def __init__(self, allowed_directory: str, max_file_size: int = 1024*1024):
        self.allowed_directory = os.path.abspath(allowed_directory)
        self.max_file_size = max_file_size
        self.allowed_extensions = ['.txt', '.md', '.csv', '.json']
        self.name = "file_read"
    
    def execute(self, file_path: str) -> str:
        """Read and return file contents"""
        try:
            if not self.validate_input(file_path=file_path):
                return "Error: Invalid file path or file type not allowed"
            
            # Security: Ensure file is in allowed directory
            abs_file_path = os.path.abspath(file_path)
            if not abs_file_path.startswith(self.allowed_directory):
                return "Error: File access denied - file must be in authorized directory"
            
            # Check if file exists
            if not os.path.exists(abs_file_path):
                return f"Error: File not found - '{file_path}'"
            
            # Check file size
            file_size = os.path.getsize(abs_file_path)
            if file_size > self.max_file_size:
                return f"Error: File too large ({file_size} bytes). Maximum size: {self.max_file_size} bytes"
            
            # Read file content
            with open(abs_file_path, 'r', encoding='utf-8', errors='replace') as file:
                content = file.read()
            
            # Basic content processing based on file type
            file_ext = os.path.splitext(file_path)[1].lower()
            if file_ext == '.csv':
                lines = content.split('\n')
                if len(lines) > 100:
                    content = '\n'.join(lines[:100]) + f"\n... (file has {len(lines)} total lines)"
            
            return f"File: {file_path}\nSize: {file_size} bytes\nContent:\n\n{content}"
            
        except UnicodeDecodeError:
            return "Error: Unable to read file - invalid text encoding"
        except PermissionError:
            return "Error: Permission denied - cannot read file"
        except Exception as e:
            return f"Error: Unable to read file - {str(e)}"
    
    def validate_input(self, file_path: str) -> bool:
        """Validate file path and extension"""
        if not isinstance(file_path, str) or not file_path.strip():
            return False
        
        file_ext = os.path.splitext(file_path)[1].lower()
        return file_ext in self.allowed_extensions
    
    def describe(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": "Read and analyze text files",
            "parameters": {
                "file_path": {"type": "string", "description": "Path to file to read", "required": True}
            },
            "supported_formats": self.allowed_extensions,
            "max_file_size": f"{self.max_file_size // (1024*1024)}MB",
            "examples": [
                "Read file 'data/report.txt'",
                "Analyze contents of 'documents/budget.csv'"
            ]
        }

class PythonCalculatorTool(ToolInterface):
    def __init__(self):
        self.name = "python_calc"
        self.allowed_chars = set('0123456789+-*/.() \n\t')
        self.allowed_names = {'abs', 'round', 'min', 'max', 'sum'}  # Safe built-in functions
    
    def execute(self, expression: str) -> str:
        """Execute safe mathematical calculations"""
        try:
            if not self.validate_input(expression=expression):
                return "Error: Invalid expression. Only basic mathematical operations are allowed."
            
            # Clean the expression
            cleaned_expr = expression.strip()
            
            # Additional security checks
            if any(word in cleaned_expr.lower() for word in ['import', 'exec', 'eval', '__']):
                return "Error: Security violation - forbidden keywords detected"
            
            # Create safe environment for evaluation
            safe_dict = {
                "__builtins__": {},
                "abs": abs,
                "round": round,
                "min": min, 
                "max": max,
                "sum": sum
            }
            
            # Evaluate the expression
            result = eval(cleaned_expr, safe_dict, {})
            
            return f"Calculation: {expression}\nResult: {result}"
            
        except ZeroDivisionError:
            return "Error: Division by zero"
        except SyntaxError:
            return "Error: Invalid mathematical expression syntax"
        except NameError as e:
            return f"Error: Unknown function or variable - {str(e)}"
        except Exception as e:
            return f"Error: Unable to calculate - {str(e)}"
    
    def validate_input(self, expression: str) -> bool:
        """Validate mathematical expression"""
        if not isinstance(expression, str) or not expression.strip():
            return False
        
        if len(expression) > 200:  # Prevent overly complex expressions
            return False
        
        # Check if all characters are allowed
        return all(c in self.allowed_chars for c in expression)
    
    def describe(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": "Perform safe mathematical calculations",
            "parameters": {
                "expression": {"type": "string", "description": "Mathematical expression to calculate", "required": True}
            },
            "allowed_operations": ["+", "-", "*", "/", "()", "abs", "round", "min", "max", "sum"],
            "examples": [
                "Calculate (15 * 23) + 45",
                "Find the result of 150 / 3 - 12.5",
                "Compute round(15.7 * 2.3, 2)"
            ]
        }

class ToolRegistry:
    """Registry for managing available tools"""
    
    def __init__(self, allowed_directory: str = "data/files"):
        self.tools: Dict[str, ToolInterface] = {}
        self.allowed_directory = allowed_directory
        self._register_default_tools()
    
    def _register_default_tools(self):
        """Register default tools"""
        # Ensure allowed directory exists
        os.makedirs(self.allowed_directory, exist_ok=True)
        
        self.tools["web_search"] = WebSearchTool()
        self.tools["file_read"] = FileReadTool(self.allowed_directory)
        self.tools["python_calc"] = PythonCalculatorTool()
    
    def get_tool(self, tool_name: str) -> ToolInterface:
        """Get tool by name"""
        if tool_name not in self.tools:
            raise ValueError(f"Tool '{tool_name}' not found")
        return self.tools[tool_name]
    
    def list_tools(self) -> List[Dict[str, Any]]:
        """List all available tools with descriptions"""
        return [tool.describe() for tool in self.tools.values()]
    
    def execute_tool(self, tool_name: str, **kwargs) -> str:
        """Execute a specific tool"""
        try:
            tool = self.get_tool(tool_name)
            return tool.execute(**kwargs)
        except ValueError as e:
            return f"Error: {str(e)}"
        except Exception as e:
            return f"Error executing {tool_name}: {str(e)}"