"""easy-paper v6: Dual-Execution Shared JSON IR academic paper reading-guide system."""

__version__ = "6.0.0"

from easy_paper.ir_extract import IRExtractionError, extract_ir_json
from easy_paper.ir_schema import IRValidationError, SCHEMA_VERSION, validate_ir

__all__ = [
    "__version__",
    "SCHEMA_VERSION",
    "IRExtractionError",
    "IRValidationError",
    "extract_ir_json",
    "validate_ir",
]
