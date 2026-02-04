"""
Extraction Service - Business logic for PDF extraction

This service contains the core business logic for:
- PDF file processing
- ACORD form detection
- Data extraction pipeline
"""
from pathlib import Path
from typing import Tuple, Dict, Any

from app.utils.utils import (
    save_upload_file,
    cleanup_file,
    save_json_output,
    get_file_info,
)
from app.services.acord.acord_pipeline import AcordExtractionPipeline
from app.services.acord.acord_detector import detect_acord_form
from app.services.pypdf_extractor import get_pdf_reader
from app.modules.universal.universal_extractor import get_universal_extractor


class ExtractionService:
    """Service for handling PDF extraction operations"""
    
    def __init__(self):
        self.pipeline = AcordExtractionPipeline()
    
    async def smart_extract(self, file) -> Tuple[bool, Dict[str, Any], str]:
        """
        Smart extraction - auto-detects document type and uses appropriate pipeline.
        
        Args:
            file: UploadFile object from FastAPI
            
        Returns:
            Tuple of (success, response_data, pdf_path)
        """
        # Save uploaded file
        success, pdf_path = await save_upload_file(file)
        if not success:
            return False, {"error": pdf_path}, None
        
        try:
            # Get file info
            file_info = get_file_info(pdf_path)
            
            # Create single PdfReader instance for reuse
            reader = get_pdf_reader(pdf_path)
            
            # Detect if this is an ACORD form (using shared reader)
            detection = detect_acord_form(pdf_path, reader)
            is_acord = detection.get("is_acord", False) and detection.get("is_fillable", False)
            
            print(f"ACORD Detection: is_acord={is_acord}, confidence={detection.get('confidence')}")
            
            if is_acord:
                # Use ACORD pipeline - pass detection result and reader to avoid duplicate work
                print("Using ACORD extraction pipeline")
                result = self.pipeline.process(pdf_path, detection=detection, reader=reader)
                
                response = {
                    "success": result.get("success", False),
                    "formatted_data": result.get("formatted_data", {}),
                    "document_type": "ACORD Form",
                    "extraction_method": "acord_pipeline",
                    "file_info": file_info,
                    "error": result.get("error")
                }
            else:
                # Use Universal pipeline
                print("Using Universal extraction pipeline")
                extractor = get_universal_extractor()
                result = await extractor.extract_pdf(pdf_path)
                
                response = {
                    "success": result.get("success", False),
                    "formatted_data": result.get("formatted_data", {}),
                    "document_type": result.get("document_type", "Unknown"),
                    "extraction_method": result.get("extraction_method", "universal_ai"),
                    "tokens_used": result.get("tokens_used", {}),
                    "model": result.get("model"),
                    "file_info": file_info,
                    "error": result.get("error")
                }
            
            # Save result to JSON file
            json_success, json_path = save_json_output(response)
            if json_success:
                response["json_file"] = Path(json_path).name
            
            return True, response, pdf_path
            
        except Exception as e:
            return False, {"success": False, "error": str(e)}, pdf_path
    
    async def extract_acord(self, file) -> Tuple[bool, Dict[str, Any], str]:
        """
        Extract data from ACORD PDF.
        
        Args:
            file: UploadFile object from FastAPI
            
        Returns:
            Tuple of (success, response_data, pdf_path)
        """
        # Save uploaded file
        success, pdf_path = await save_upload_file(file)
        if not success:
            return False, {"error": pdf_path}, None
        
        # Get file info
        file_info = get_file_info(pdf_path)
        
        # Create single PdfReader instance for reuse
        reader = get_pdf_reader(pdf_path)
        
        # Process through ACORD pipeline with shared reader
        result = self.pipeline.process(pdf_path, reader=reader)
        
        # Build response
        response = {
            "success": result.get("success", False),
            "formatted_data": result.get("formatted_data", {}),
            "file_info": file_info,
            "error": result.get("error")
        }
        
        # Save result to JSON file
        json_success, json_path = save_json_output(response)
        if json_success:
            response["json_file"] = Path(json_path).name
        
        return True, response, pdf_path
    
    async def detect_acord(self, file) -> Tuple[bool, Dict[str, Any], str]:
        """
        Detect if PDF is a fillable ACORD form.
        
        Args:
            file: UploadFile object from FastAPI
            
        Returns:
            Tuple of (success, result_data, pdf_path)
        """
        # Save uploaded file
        success, pdf_path = await save_upload_file(file)
        if not success:
            return False, {"error": pdf_path}, None
        
        # Detect ACORD form
        result = detect_acord_form(pdf_path)
        result["filename"] = file.filename
        # Remove internal fields from response
        result.pop("fields", None)
        
        return True, result, pdf_path
    
    def cleanup(self, pdf_path: str):
        """Clean up temporary files"""
        if pdf_path:
            cleanup_file(pdf_path)


# Singleton instance
extraction_service = ExtractionService()
