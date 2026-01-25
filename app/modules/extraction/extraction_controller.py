"""
Extraction Controller - Request/Response handling

This controller handles HTTP request processing and delegates
business logic to the extraction service.

Flow: routes → controller → service
"""
from fastapi import UploadFile, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse

from app.modules.extraction.extraction_service import extraction_service
from app.utils.response_utils import APIResponse, validation_error, server_error


class ExtractionController:
    """Controller for handling extraction HTTP requests"""
    
    async def smart_extract(
        self,
        file: UploadFile,
        background_tasks: BackgroundTasks = None
    ) -> JSONResponse:
        """
        Handle POST /api/extract request.
        
        Auto-detects document type and uses appropriate extraction pipeline.
        """
        try:
            # Validate file type
            if not file.filename.lower().endswith('.pdf'):
                return validation_error("Only PDF files are supported")
            
            # Call service
            success, response_data, pdf_path = await extraction_service.smart_extract(file)
            
            if not success:
                return server_error(response_data.get("error", "Extraction failed"))
            
            # Schedule cleanup
            if background_tasks:
                background_tasks.add_task(extraction_service.cleanup, pdf_path)
            else:
                extraction_service.cleanup(pdf_path)
            
            # Return standardized extraction success response
            return APIResponse.extraction_success(
                formatted_data=response_data.get("formatted_data", {}),
                document_type=response_data.get("document_type", "Unknown"),
                extraction_method=response_data.get("extraction_method", "unknown"),
                file_info=response_data.get("file_info", {}),
                tokens_used=response_data.get("tokens_used"),
                model=response_data.get("model"),
                json_file=response_data.get("json_file")
            )
            
        except Exception as e:
            return server_error(f"Unexpected error: {str(e)}")
    
    async def extract_acord(
        self,
        file: UploadFile,
        background_tasks: BackgroundTasks = None
    ) -> JSONResponse:
        """
        Handle POST /api/extract-acord request.
        
        Validates input, calls service, handles cleanup.
        """
        try:
            # Validate file type
            if not file.filename.lower().endswith('.pdf'):
                return validation_error("Only PDF files are supported")
            
            # Call service
            success, response_data, pdf_path = await extraction_service.extract_acord(file)
            
            if not success:
                return server_error(response_data.get("error", "ACORD extraction failed"))
            
            # Schedule cleanup
            if background_tasks:
                background_tasks.add_task(extraction_service.cleanup, pdf_path)
            else:
                extraction_service.cleanup(pdf_path)
            
            # Return standardized extraction success response
            return APIResponse.extraction_success(
                formatted_data=response_data.get("formatted_data", {}),
                document_type="ACORD Form",
                extraction_method="acord_pipeline",
                file_info=response_data.get("file_info", {}),
                json_file=response_data.get("json_file")
            )
            
        except Exception as e:
            return server_error(f"Unexpected error: {str(e)}")
    
    async def detect_acord(self, file: UploadFile) -> JSONResponse:
        """
        Handle POST /api/detect-acord request.
        
        Validates input, calls service, handles cleanup.
        """
        try:
            # Validate file type
            if not file.filename.lower().endswith('.pdf'):
                return validation_error("Only PDF files are supported")
            
            # Call service
            success, result_data, pdf_path = await extraction_service.detect_acord(file)
            
            if not success:
                return server_error(result_data.get("error", "ACORD detection failed"))
            
            # Cleanup
            extraction_service.cleanup(pdf_path)
            
            # Return standardized detection success response
            return APIResponse.detection_success(
                is_acord=result_data.get("is_acord", False),
                is_fillable=result_data.get("is_fillable", False),
                confidence=result_data.get("confidence", 0.0),
                filename=result_data.get("filename", file.filename),
                form_type=result_data.get("form_type")
            )
            
        except Exception as e:
            return server_error(f"Unexpected error: {str(e)}")


# Singleton instance
extraction_controller = ExtractionController()
