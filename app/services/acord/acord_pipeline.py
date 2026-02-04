"""
ACORD Extraction Pipeline

Unified service that combines detection, extraction, and organization
for ACORD form processing.
"""

import logging
from pathlib import Path
from time import perf_counter
from typing import Dict, Any, Optional
from pypdf import PdfReader

from app.services.acord.acord_detector import detect_acord_form
from app.services.pypdf_extractor import extract_form_fields, extract_for_llama, get_pdf_reader
from app.services.acord.acord_organizer import get_acord_organizer
from app.services.acord.acord_formatter import AcordFormatter


logger = logging.getLogger(__name__)


# Module-level singleton for formatter (stateless)
_formatter_instance = None


def _get_formatter():
    """Get or create singleton formatter"""
    global _formatter_instance
    if _formatter_instance is None:
        _formatter_instance = AcordFormatter()
    return _formatter_instance


class AcordExtractionPipeline:
    """
    ACORD extraction pipeline:
    1. Detect if PDF is fillable ACORD form
    2. Extract form fields using PyPDF (100% accuracy)
    3. Organize data using GPT-4-turbo
    4. Format for output
    """
    
    def __init__(self):
        """Initialize pipeline components using singletons"""
        self.organizer = get_acord_organizer()
        self.formatter = _get_formatter()
    
    def process(
        self, 
        pdf_path: str | Path, 
        detection: Optional[Dict[str, Any]] = None,
        reader: Optional[PdfReader] = None
    ) -> Dict[str, Any]:
        """
        Process a PDF through the ACORD extraction pipeline.
        
        Args:
            pdf_path: Path to the PDF file
            detection: Optional pre-computed detection result to avoid duplicate work
            reader: Optional pre-created PdfReader instance for reuse
            
        Returns:
            Complete processing result with:
            - detection: ACORD form detection results
            - extraction: Raw extracted fields
            - organization: Organized schema data
            - formatted_data: Formatted output
        """
        pdf_path = Path(pdf_path)
        
        result = {
            "success": False,
            "pdf_file": pdf_path.name,
            "detection": {},
            "extraction": {},
            "organization": {},
            "error": None
        }
        
        # Create single PdfReader instance if not provided
        if reader is None:
            reader = get_pdf_reader(pdf_path)
            if reader is None:
                result["error"] = f"PDF file not found: {pdf_path}"
                return result
        
        t_start = perf_counter()

        # Step 1: Use provided detection or detect if ACORD form (reuse reader)
        if detection is None:
            detection = detect_acord_form(pdf_path, reader)
        result["detection"] = detection
        detect_time = perf_counter()
        logger.debug("ACORD detection completed in %.3f seconds", detect_time - t_start)
        
        if not detection.get("is_fillable"):
            result["error"] = "PDF is not a fillable form. Use OCR/AI extraction instead."
            return result
        
        if not detection.get("is_acord"):
            result["error"] = f"PDF does not appear to be an ACORD form. Confidence: {detection.get('confidence', 'none')}"
            # Continue anyway but with warning
        
        # Step 2: Extract form fields using PyPDF (reuse cached fields from detection)
        cached_fields = detection.get("fields") if detection else None
        extraction = extract_form_fields(pdf_path, reader, cached_fields)
        result["extraction"] = {
            "field_count": extraction.get("field_count", 0),
            "success": extraction.get("success", False)
        }
        
        if not extraction.get("success"):
            result["error"] = extraction.get("error", "Extraction failed")
            return result
        
        extraction_time = perf_counter()
        logger.debug(
            "ACORD form field extraction completed in %.3f seconds", extraction_time - detect_time
        )

        # Prepare data for GPT-4-turbo (reuse extraction result)
        llama_data = extract_for_llama(pdf_path, reader, extraction)
        
        if not llama_data.get("success"):
            result["error"] = llama_data.get("error", "Failed to prepare data for organization")
            return result
        
        llama_time = perf_counter()
        logger.debug("ACORD llama prep completed in %.3f seconds", llama_time - extraction_time)

        # Step 3: Organize data using GPT-4-turbo
        organization = self.organizer.organize(llama_data.get("data", {}))
        result["organization"] = organization
        
        if not organization.get("success"):
            result["error"] = organization.get("error", "Organization failed")
            return result
        
        organized_data = organization.get("organized_data", {})
        organize_time = perf_counter()
        logger.debug("ACORD organization completed in %.3f seconds", organize_time - llama_time)
        
        # Step 4: Format data for output
        formatted_data = self.formatter.format(organized_data)
        format_time = perf_counter()
        logger.debug("ACORD formatting completed in %.3f seconds", format_time - organize_time)
        logger.debug("ACORD pipeline total duration %.3f seconds", format_time - t_start)
        
        # Set overall success
        result["success"] = True
        result["formatted_data"] = formatted_data
        
        return result
    
    def extract_only(self, pdf_path: str | Path, reader: Optional[PdfReader] = None) -> Dict[str, Any]:
        """
        Extract and organize data (same as process for this simplified version).
        
        Args:
            pdf_path: Path to PDF file
            reader: Optional pre-created PdfReader instance
            
        Returns:
            Extraction and organization results
        """
        return self.process(pdf_path, reader=reader)


def process_acord_pdf(pdf_path: str | Path) -> Dict[str, Any]:
    """
    Convenience function to process an ACORD PDF through the pipeline.
    
    Args:
        pdf_path: Path to PDF file
        
    Returns:
        Complete processing result
    """
    pipeline = AcordExtractionPipeline()
    return pipeline.process(pdf_path)
