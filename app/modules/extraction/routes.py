"""
Extraction Module Routes - API endpoint definitions

This file contains ONLY route definitions for the extraction module.
All logic is delegated to the extraction controller.

Flow: app.py → routes/index.py → modules/extraction/routes.py → extraction_controller → extraction_service

Endpoints:
- POST /api/extract - Smart extraction (auto-detects ACORD vs Universal)
- POST /api/extract-acord - Force ACORD pipeline
- POST /api/detect-acord - Detect if PDF is ACORD form
"""
from fastapi import APIRouter, File, UploadFile, BackgroundTasks
from fastapi.responses import JSONResponse

from app.modules.extraction.extraction_controller import extraction_controller
from app.utils.response_utils import validation_error

router = APIRouter(prefix="/api", tags=["extraction"])


@router.post("/extract")
async def smart_extract_endpoint(
    file: UploadFile = File(None),
    file_capitalized: UploadFile = File(None, alias="File"),
    background_tasks: BackgroundTasks = None
):
    """
    Smart extraction endpoint - auto-detects document type.
    
    - If ACORD form detected → uses ACORD-specific pipeline
    - Otherwise → uses Universal extraction pipeline
    
    Parameters:
    - file: PDF file to extract from (supports 'File' or 'file' key)
    """
    # Resolve file from either key
    upload_file = file_capitalized or file
    
    if not upload_file:
        return validation_error("Field 'File' or 'file' is required")
    
    return await extraction_controller.smart_extract(upload_file, background_tasks)


@router.post("/extract-acord")
async def extract_acord_endpoint(
    file: UploadFile = File(None),
    file_capitalized: UploadFile = File(None, alias="File"),
    background_tasks: BackgroundTasks = None
):
    """
    Force ACORD extraction pipeline (for fillable ACORD forms).
    
    -> Controller: extraction_controller.extract_acord()
    -> Service: extraction_service.extract_acord()
    """
    upload_file = file_capitalized or file
    if not upload_file:
        return validation_error("Field 'File' or 'file' is required")
        
    return await extraction_controller.extract_acord(upload_file, background_tasks)


@router.post("/detect-acord")
async def detect_acord_endpoint(
    file: UploadFile = File(None),
    file_capitalized: UploadFile = File(None, alias="File")
):
    """
    Detect if PDF is a fillable ACORD form.
    
    -> Controller: extraction_controller.detect_acord()
    -> Service: extraction_service.detect_acord()
    """
    upload_file = file_capitalized or file
    if not upload_file:
        return validation_error("Field 'File' or 'file' is required")

    return await extraction_controller.detect_acord(upload_file)