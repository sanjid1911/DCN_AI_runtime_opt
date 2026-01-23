"""
Extraction Controller - Request/Response handling

This controller handles HTTP request processing and delegates
business logic to the extraction service.

Flow: routes → controller → service
"""
from fastapi import UploadFile, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse

from app.modules.extraction.extraction_service import extraction_service


class ExtractionController:
    """Controller for handling extraction HTTP requests"""
    
    async def extract_acord(
        self,
        file: UploadFile,
        background_tasks: BackgroundTasks = None
    ) -> JSONResponse:
        """
        Handle POST /api/extract-acord request.
        
        Validates input, calls service, handles cleanup.
        """
        # Validate file type
        if not file.filename.lower().endswith('.pdf'):
            raise HTTPException(status_code=400, detail="Only PDF files are supported")
        
        # Call service
        success, response, pdf_path = await extraction_service.extract_acord(file)
        
        if not success:
            raise HTTPException(status_code=400, detail=response.get("error"))
        
        # Schedule cleanup
        if background_tasks:
            background_tasks.add_task(extraction_service.cleanup, pdf_path)
        else:
            extraction_service.cleanup(pdf_path)
        
        return JSONResponse(response)
    
    async def detect_acord(self, file: UploadFile) -> JSONResponse:
        """
        Handle POST /api/detect-acord request.
        
        Validates input, calls service, handles cleanup.
        """
        # Validate file type
        if not file.filename.lower().endswith('.pdf'):
            raise HTTPException(status_code=400, detail="Only PDF files are supported")
        
        # Call service
        success, result, pdf_path = await extraction_service.detect_acord(file)
        
        if not success:
            raise HTTPException(status_code=400, detail=result.get("error"))
        
        # Cleanup
        extraction_service.cleanup(pdf_path)
        
        return JSONResponse(result)


# Singleton instance
extraction_controller = ExtractionController()
