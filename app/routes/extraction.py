"""
Extraction Routes - API endpoint definitions

This file contains ONLY route definitions (thin layer).
All logic is delegated to the controller.

Flow: app.py → routes/index.py → routes/extraction.py → controller → service

Endpoints:
- POST /api/extract - Smart extraction (auto-detects ACORD vs Universal)
- POST /api/extract-acord - Force ACORD pipeline
- POST /api/detect-acord - Detect if PDF is ACORD form
"""
from fastapi import APIRouter, File, UploadFile, BackgroundTasks
from fastapi.responses import JSONResponse

from app.modules.extraction.extraction_controller import extraction_controller
from app.services.acord.acord_detector import detect_acord_form
from app.modules.universal.universal_extractor import get_universal_extractor
from app.utils.utils import save_upload_file, cleanup_file, get_file_info, save_json_output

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
        return JSONResponse(
            status_code=422,
            content={"detail": [{"msg": "Field 'File' or 'file' is required"}]}
        )

    pdf_path = None
    
    try:
        # Validate file type
        if not upload_file.filename.lower().endswith('.pdf'):
            return JSONResponse(
                status_code=400,
                content={"success": False, "error": "Only PDF files are supported"}
            )
        
        # Save uploaded file
        success, pdf_path = await save_upload_file(upload_file)
        if not success:
            return JSONResponse(
                status_code=400,
                content={"success": False, "error": pdf_path}
            )
        
        # Get file info
        file_info = get_file_info(pdf_path)
        
        # Detect if this is an ACORD form
        detection = detect_acord_form(pdf_path)
        is_acord = detection.get("is_acord", False) and detection.get("is_fillable", False)
        
        print(f"ACORD Detection: is_acord={is_acord}, confidence={detection.get('confidence')}")
        
        if is_acord:
            # Use ACORD pipeline
            print("Using ACORD extraction pipeline")
            from app.services.acord.acord_pipeline import AcordExtractionPipeline
            
            pipeline = AcordExtractionPipeline()
            result = pipeline.process(pdf_path)
            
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
        
        # Schedule cleanup
        if background_tasks:
            background_tasks.add_task(cleanup_file, pdf_path)
        else:
            cleanup_file(pdf_path)
        
        # Save result
        json_success, json_path = save_json_output(response)
        if json_success:
            from pathlib import Path
            response["json_file"] = Path(json_path).name
        
        return JSONResponse(response)
        
    except Exception as e:
        if pdf_path:
            cleanup_file(pdf_path)
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": str(e)}
        )


@router.post("/extract-acord")
async def extract_acord_endpoint(
    file: UploadFile = File(None),
    file_capitalized: UploadFile = File(None, alias="File"),
    background_tasks: BackgroundTasks = None
):
    """
    Force ACORD extraction pipeline (for fillable ACORD forms).
    
    -> Controller: extraction.controller.extract_acord()
    -> Service: extraction.service.extract_acord()
    """
    upload_file = file_capitalized or file
    if not upload_file:
        return JSONResponse(status_code=422, content={"detail": [{"msg": "Field 'File' or 'file' is required"}]})
        
    return await extraction_controller.extract_acord(upload_file, background_tasks)


@router.post("/detect-acord")
async def detect_acord_endpoint(
    file: UploadFile = File(None),
    file_capitalized: UploadFile = File(None, alias="File")
):
    """
    Detect if PDF is a fillable ACORD form.
    
    -> Controller: extraction.controller.detect_acord()
    -> Service: extraction.service.detect_acord()
    """
    upload_file = file_capitalized or file
    if not upload_file:
        return JSONResponse(status_code=422, content={"detail": [{"msg": "Field 'File' or 'file' is required"}]})

    return await extraction_controller.detect_acord(upload_file)
