"""easy-paper v6: Dual-Execution Shared JSON IR academic paper reading-guide system."""

__version__ = "6.0.0"

from easy_paper.compiler import DEFAULT_THEME, THEMES, resolve_theme
from easy_paper.ir_extract import IRExtractionError, extract_ir_json
from easy_paper.ir_schema import SCHEMA_VERSION, IRValidationError, validate_ir

__all__ = [
    "__version__",
    "SCHEMA_VERSION",
    "THEMES",
    "DEFAULT_THEME",
    "resolve_theme",
    "IRExtractionError",
    "IRValidationError",
    "extract_ir_json",
    "validate_ir",
]
