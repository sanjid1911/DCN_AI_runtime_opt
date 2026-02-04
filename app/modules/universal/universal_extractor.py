"""
Universal PDF Extractor

Extracts data from any PDF using PyPDF with OCR fallback only when needed.
Uses GPT-4-turbo for intelligent data organization.
"""
import asyncio
import logging
from time import perf_counter
from pathlib import Path
from typing import Optional, Dict, Any, List
from concurrent.futures import ThreadPoolExecutor

# PDF processing
from pypdf import PdfReader

# Try to import OCR dependencies (optional)
try:
    from pdf2image import convert_from_path
    from PIL import Image
    PDF2IMAGE_AVAILABLE = True
except ImportError:
    PDF2IMAGE_AVAILABLE = False
    print("Warning: pdf2image not installed. OCR fallback disabled.")

try:
    import pytesseract
    PYTESSERACT_AVAILABLE = True
except ImportError:
    PYTESSERACT_AVAILABLE = False
    print("Warning: pytesseract not installed. OCR features disabled.")

from app.config.config import Config
from app.services.ai.openai_service import get_openai_service

# Suppress PyPDF warnings
logging.getLogger("pypdf").setLevel(logging.ERROR)
logger = logging.getLogger(__name__)


class UniversalPDFExtractor:
    """
    Universal PDF extractor with OCR fallback.
    
    Uses PyPDF for direct text extraction first, with OCR fallback only
    when PyPDF fails to extract sufficient text.
    """
    
    def __init__(self, config=None):
        """Initialize the PDF extractor"""
        self.config = config or Config
        self.openai_service = None  # Lazy initialization
    
    async def extract_pdf(
        self,
        pdf_path: str,
        dpi: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Extract data from any PDF file.
        PyPDF first, OCR only as fallback when needed.
        
        Args:
            pdf_path: Path to PDF file
            dpi: DPI for PDF rendering (OCR fallback)
        
        Returns:
            Dictionary with extracted data
        """
        dpi = dpi or self.config.PDF_DPI
        
        try:
            t_start = perf_counter()
            # Initialize OpenAI service on first use (singleton)
            if self.openai_service is None:
                self.openai_service = get_openai_service()
            
            # Validate file
            if not Path(pdf_path).exists():
                return {
                    "success": False,
                    "error": "PDF file not found"
                }
            
            # Create single PdfReader instance for reuse
            pdf_reader = PdfReader(pdf_path)
            page_count = len(pdf_reader.pages)
            reader_time = perf_counter()
            logger.debug("Universal PDF reader setup in %.3f seconds", reader_time - t_start)
            
            # Extract form fields directly (fast, synchronous)
            form_fields = self._extract_form_fields_from_reader(pdf_reader)
            fields_time = perf_counter()
            logger.debug("Universal form field extraction in %.3f seconds", fields_time - reader_time)
            
            # Step 1: Try PyPDF text extraction first
            direct_text = self._extract_text_from_reader(pdf_reader)
            logger.debug("PyPDF extraction yielded %d characters", len(direct_text))
            direct_time = perf_counter()
            logger.debug("Universal PyPDF text extraction in %.3f seconds", direct_time - fields_time)
            
            full_text = ""
            
            # Step 2: Use PyPDF if successful, otherwise fallback to OCR (sequentially, not parallel)
            if direct_text and len(direct_text.strip()) > 50:
                logger.debug("Using PyPDF text extraction")
                full_text = direct_text
                ocr_time = perf_counter()
            else:
                # PyPDF failed or insufficient, try OCR as fallback
                if PDF2IMAGE_AVAILABLE and PYTESSERACT_AVAILABLE:
                    logger.debug("PyPDF insufficient, falling back to OCR")
                    loop = asyncio.get_event_loop()
                    ocr_text = await loop.run_in_executor(
                        None, 
                        lambda: self._run_ocr(pdf_path, dpi)
                    )
                    if ocr_text:
                        logger.debug("OCR extraction yielded %d characters", len(ocr_text))
                        full_text = ocr_text
                    ocr_time = perf_counter()
                    logger.debug("Universal OCR fallback completed in %.3f seconds", ocr_time - direct_time)
                else:
                    logger.debug("OCR not available; using PyPDF result")
                    full_text = direct_text
                    ocr_time = perf_counter()
            
            logger.debug(
                "Total text length for AI is %d characters; form fields found: %d",
                len(full_text),
                len(form_fields.get('text_fields', {})) if form_fields else 0
            )
            
            text_ready_time = ocr_time

            if not full_text and not form_fields:
                return {
                    "success": False,
                    "error": "No text could be extracted. Document may be image-only without readable text."
                }
            
            # Build context for AI using list join for efficiency
            context_parts: List[str] = []
            
            if full_text and full_text.strip():
                context_parts.append("=== DOCUMENT TEXT ===\n")
                context_parts.append(full_text)
                context_parts.append("\n\n")
            
            # Add form fields if they exist
            if form_fields and form_fields.get('text_fields'):
                context_parts.append("=== FORM FIELD VALUES ===\n")
                for field_name, field_value in form_fields.get('text_fields', {}).items():
                    clean_name = field_name.replace('[', '').replace(']', '').replace('.', ' ')
                    context_parts.append(f"{clean_name}: {field_value}\n")
                context_parts.append("\n")
            
            if form_fields and form_fields.get('checkboxes'):
                context_parts.append("=== CHECKBOX VALUES ===\n")
                for cb_name, cb_value in form_fields.get('checkboxes', {}).items():
                    clean_name = cb_name.replace('[', '').replace(']', '').replace('.', ' ')
                    status = "CHECKED" if cb_value else "UNCHECKED"
                    context_parts.append(f"{clean_name}: {status}\n")
                context_parts.append("\n")

            ai_context = "".join(context_parts)
            context_build_time = perf_counter()
            logger.debug("Sending %d characters to GPT-4-turbo...", len(ai_context))
            logger.debug("Universal AI context built in %.3f seconds", context_build_time - text_ready_time)
            
            # Use OpenAI to extract and organize data
            ai_result = self.openai_service.extract_universal_data(ai_context)
            ai_time = perf_counter()
            logger.debug("Universal AI call completed in %.3f seconds", ai_time - context_build_time)
            
            if not ai_result.get("success"):
                # If AI fails, fall back to raw form fields
                if form_fields:
                    logger.debug("AI extraction failed; falling back to raw form fields")
                    return {
                        "success": True,
                        "formatted_data": form_fields,
                        "document_type": "Unknown",
                        "extraction_method": "form_fields_only"
                    }
                return ai_result
            
            # Get the AI-enhanced extracted data
            ai_data = ai_result.get("data", {})
            
            if isinstance(ai_data, dict):
                extracted_data = ai_data.get("sections", {})
                document_type = ai_data.get("document_type", "Document")
                
                if not extracted_data and ai_data:
                    extracted_data = {k: v for k, v in ai_data.items() 
                                    if k not in ["document_type", "success", "error"]}
            else:
                extracted_data = ai_data if ai_data else {}
                document_type = "Document"
            
            total_time = perf_counter()
            logger.debug("Universal pipeline total duration %.3f seconds", total_time - t_start)

            return {
                "success": True,
                "formatted_data": extracted_data,
                "document_type": document_type,
                "tokens_used": ai_result.get("usage", {}),
                "model": self.config.OPENAI_MODEL,
                "extraction_method": "universal_ai",
                "page_count": page_count
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": f"PDF extraction failed: {str(e)}"
            }
    
    def _extract_text_from_reader(self, pdf_reader: PdfReader) -> str:
        """Extract text directly from PdfReader instance"""
        try:
            all_text = []
            num_pages = min(len(pdf_reader.pages), self.config.MAX_PAGES)
            
            for i in range(num_pages):
                try:
                    page = pdf_reader.pages[i]
                    text = page.extract_text()
                    if text and text.strip():
                        all_text.append(f"--- PAGE {i + 1} ---\n{text}\n")
                except Exception as page_error:
                    print(f"Warning: Could not extract text from page {i + 1}: {str(page_error)}")
                    continue
            
            return "\n".join(all_text)
            
        except Exception as e:
            logger.debug("Direct text extraction failed: %s", str(e))
            return ""
    
    def _run_ocr(self, pdf_path: str, dpi: int) -> str:
        """Run OCR extraction (called only when PyPDF fails)"""
        images = self._convert_pdf_to_images(pdf_path, dpi)
        if not images:
            return ""
        return self._extract_text_from_images(images)
    
    def _extract_text_directly(self, pdf_path: str) -> str:
        """Extract text directly from PDF using PyPDF"""
        try:
            all_text = []
            with open(pdf_path, 'rb') as pdf_file:
                pdf_reader = PdfReader(pdf_file)
                num_pages = min(len(pdf_reader.pages), self.config.MAX_PAGES)
                
                for i in range(num_pages):
                    try:
                        page = pdf_reader.pages[i]
                        text = page.extract_text()
                        if text and text.strip():
                            all_text.append(f"--- PAGE {i + 1} ---\n{text}\n")
                    except Exception as page_error:
                        logger.debug("Could not extract text from page %d: %s", i + 1, str(page_error))
                        continue
            
            return "\n".join(all_text)
            
        except Exception as e:
            print(f"Error extracting text directly from PDF: {str(e)}")
            return ""
    
    def _convert_pdf_to_images(self, pdf_path: str, dpi: int) -> List:
        """Convert PDF pages to images for OCR"""
        if not PDF2IMAGE_AVAILABLE:
            return []
        
        try:
            max_pages = self.config.MAX_PAGES
            images = convert_from_path(
                pdf_path,
                dpi=dpi,
                first_page=1,
                last_page=max_pages
            )
            return images
        except Exception as e:
            logger.debug("Converting PDF to images failed: %s", str(e))
            return []
    
    def _extract_text_from_images(self, images: List) -> str:
        """Extract text from images using OCR"""
        if not PYTESSERACT_AVAILABLE:
            return ""
        
        try:
            all_text = []
            for i, image in enumerate(images, 1):
                try:
                    text = pytesseract.image_to_string(image)
                    if text.strip():
                        all_text.append(f"--- PAGE {i} ---\n{text}\n")
                except Exception as ocr_error:
                    logger.debug("OCR failed for page %d: %s", i, str(ocr_error))
                    continue
            
            return "\n".join(all_text)
            
        except Exception as e:
            logger.debug("Image OCR extraction failed: %s", str(e))
            return ""
    
    def _extract_form_fields_from_reader(self, pdf_reader: PdfReader) -> Dict[str, Any]:
        """Extract form fields from PdfReader instance"""
        try:
            fields = pdf_reader.get_fields()
            if not fields:
                return {}
            
            text_fields = {}
            checkboxes = {}
            radio_buttons = {}
            dropdowns = {}
            
            for field_name, field in fields.items():
                field_type = field.get("/FT")
                field_value = field.get("/V")
                
                if field_type == "/Tx":  # Text field
                    text_fields[field_name] = field_value or ""
                elif field_type == "/Ch":  # Choice (dropdown)
                    dropdowns[field_name] = field_value or ""
                elif field_type == "/Btn":  # Button (checkbox/radio)
                    flags = field.get("/Ff", 0)
                    if flags & 0x8000:  # Radio button
                        radio_buttons[field_name] = field_value or ""
                    else:  # Checkbox
                        checkboxes[field_name] = bool(field_value and field_value != "Off")
            
            return {
                "text_fields": text_fields,
                "checkboxes": checkboxes,
                "radio_buttons": radio_buttons,
                "dropdowns": dropdowns
            }
        
        except Exception as e:
            logger.debug("Form field extraction failed: %s", str(e))
            return {}
    
    def _extract_form_fields(self, pdf_path: str) -> Dict[str, Any]:
        """Extract form fields directly from PDF"""
        try:
            with open(pdf_path, 'rb') as pdf_file:
                pdf_reader = PdfReader(pdf_file)
                
                if not pdf_reader.get_fields():
                    return {}
                
                text_fields = {}
                checkboxes = {}
                radio_buttons = {}
                dropdowns = {}
                
                for field_name, field in pdf_reader.get_fields().items():
                    field_type = field.get("/FT")
                    field_value = field.get("/V")
                    
                    if field_type == "/Tx":  # Text field
                        text_fields[field_name] = field_value or ""
                    elif field_type == "/Ch":  # Choice (dropdown)
                        dropdowns[field_name] = field_value or ""
                    elif field_type == "/Btn":  # Button (checkbox/radio)
                        flags = field.get("/Ff", 0)
                        if flags & 0x8000:  # Radio button
                            radio_buttons[field_name] = field_value or ""
                        else:  # Checkbox
                            checkboxes[field_name] = bool(field_value and field_value != "Off")
                
                return {
                    "text_fields": text_fields,
                    "checkboxes": checkboxes,
                    "radio_buttons": radio_buttons,
                    "dropdowns": dropdowns
                }
        
        except Exception as e:
            print(f"Error extracting form fields: {str(e)}")
            return {}


# Singleton instance
_universal_extractor = None


def get_universal_extractor() -> UniversalPDFExtractor:
    """Get or create universal extractor singleton"""
    global _universal_extractor
    if _universal_extractor is None:
        _universal_extractor = UniversalPDFExtractor()
    return _universal_extractor
