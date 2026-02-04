"""
ACORD Data Organizer

Uses OpenAI GPT-4-turbo to organize extracted PDF form fields into a standardized schema.
Provides explicit field mappings to ensure accurate classification.
"""

import json
from pathlib import Path
from typing import Dict, Any, Optional

from app.services.ai.openai_service import get_openai_service


# Module-level cache for field mappings (loaded once)
_cached_mappings: Optional[Dict[str, Any]] = None
_cached_system_prompt: Optional[str] = None
_organizer_instance: Optional['AcordOrganizer'] = None


def _get_cached_mappings(mappings_path: Path) -> Dict[str, Any]:
    """Get cached field mappings, loading from disk only once"""
    global _cached_mappings
    if _cached_mappings is None:
        try:
            if mappings_path.exists():
                with open(mappings_path, 'r', encoding='utf-8') as f:
                    _cached_mappings = json.load(f)
            else:
                print(f"Warning: Mappings file not found at {mappings_path}")
                _cached_mappings = {}
        except Exception as e:
            print(f"Error loading mappings: {e}")
            _cached_mappings = {}
    return _cached_mappings


def get_acord_organizer() -> 'AcordOrganizer':
    """Get or create singleton AcordOrganizer instance"""
    global _organizer_instance
    if _organizer_instance is None:
        _organizer_instance = AcordOrganizer()
    return _organizer_instance


class AcordOrganizer:
    """Organizes extracted ACORD form data using GPT-4-turbo with explicit mappings"""
    
    def __init__(self, mappings_path: Optional[str] = None):
        """
        Initialize organizer with field mappings.
        
        Args:
            mappings_path: Path to acord_field_mappings.json
        """
        if mappings_path is None:
            # Default to constants folder
            mappings_path = Path(__file__).parent.parent.parent / "constants" / "acord_field_mappings.json"
        
        self.mappings_path = Path(mappings_path)
        # Use cached mappings instead of loading from disk each time
        self.mappings_data = _get_cached_mappings(self.mappings_path)
        self.openai_service = get_openai_service()
        # Cache the system prompt
        self._system_prompt = self._build_system_prompt()
    
    def _build_system_prompt(self) -> str:
        """
        Build the system prompt with static schema and rules (cached).
        
        Returns:
            System prompt string with schema and instructions
        """
        global _cached_system_prompt
        if _cached_system_prompt is not None:
            return _cached_system_prompt
        
        target_schema = self.mappings_data.get("targetSchema", {})
        instructions = self.mappings_data.get("promptInstructions", "")
        
        _cached_system_prompt = f"""You are an expert at organizing ACORD insurance form data. Return ONLY valid JSON with no additional text or explanation.

{instructions}

TARGET SCHEMA (output must match this structure exactly):
{json.dumps(target_schema, indent=2)}

INSTRUCTIONS:
1. Map the raw fields to the target schema using the provided mappings
2. For address fields, combine multiple address lines into a single complete address string
3. For checkbox fields, use "Yes" or "No"
4. For missing fields, use null
5. Return ONLY the JSON object matching the target schema structure
6. Do NOT include any explanation or text outside the JSON"""
        
        return _cached_system_prompt
    
    def organize(self, raw_fields: Dict[str, Any]) -> Dict[str, Any]:
        """
        Organize raw extracted fields into standardized schema using GPT-4-turbo.
        
        Args:
            raw_fields: Dictionary of raw PDF field names and values
            
        Returns:
            Organized data matching target schema
        """
        if not raw_fields:
            return {
                "success": False,
                "error": "No fields to organize",
                "organized_data": {}
            }
        
        # Build the user prompt with only relevant data and filtered mappings
        user_prompt = self._build_user_prompt(raw_fields)
        
        try:
            # Call OpenAI API with cached system prompt
            response = self.openai_service.chat_completion(
                messages=[
                    {
                        "role": "system",
                        "content": self._system_prompt
                    },
                    {
                        "role": "user",
                        "content": user_prompt
                    }
                ],
                temperature=0,
                response_format={"type": "json_object"}
            )
            
            if not response.get("success"):
                return {
                    "success": False,
                    "error": response.get("error", "API call failed"),
                    "organized_data": {}
                }
            
            # Parse the response - strict JSON mode guarantees valid JSON
            organized_data = json.loads(response.get("content", "{}"))
            
            return {
                "success": True,
                "organized_data": organized_data
            }
            
        except Exception as e:
            print(f"Error organizing data: {e}")
            return {
                "success": False,
                "error": str(e),
                "organized_data": {}
            }
    
    def _build_user_prompt(self, raw_fields: Dict[str, Any]) -> str:
        """
        Build the user prompt with only extracted data and relevant mappings.
        Schema and rules are in the system prompt.
        
        Args:
            raw_fields: Dictionary of raw PDF field names and values
            
        Returns:
            User prompt string with data and filtered mappings only
        """
        field_mappings = self.mappings_data.get("fieldMappings", {})
        
        # Filter mappings to only include fields that exist in raw_fields
        raw_field_names_lower = {k.lower(): k for k in raw_fields.keys()}
        relevant_mappings = []
        
        for pdf_field, schema_path in field_mappings.items():
            # Check if this mapping's PDF field exists in raw fields (case-insensitive partial match)
            pdf_field_lower = pdf_field.lower()
            for raw_lower, raw_original in raw_field_names_lower.items():
                if pdf_field_lower in raw_lower or raw_lower in pdf_field_lower:
                    relevant_mappings.append(f"  {pdf_field} → {schema_path}")
                    break
        
        mappings_text = "\n".join(relevant_mappings) if relevant_mappings else "  (Use field names to infer schema paths)"
        
        # Build raw data text (only non-null values)
        raw_data_items = []
        for key, value in raw_fields.items():
            if value is not None and str(value).strip():
                raw_data_items.append(f'  "{key}": "{value}"')
        raw_data_text = "{\n" + ",\n".join(raw_data_items) + "\n}"
        
        return f"""RELEVANT FIELD MAPPINGS (PDF field name → schema path):
{mappings_text}

RAW EXTRACTED DATA FROM PDF:
{raw_data_text}

Return the organized JSON now:"""
    
    def _parse_response(self, response: str) -> Dict[str, Any]:
        """
        Parse GPT-4-turbo response to extract JSON.
        With strict JSON mode, response is guaranteed valid JSON.
        
        Args:
            response: Raw response from GPT-4-turbo
            
        Returns:
            Parsed JSON dictionary
        """
        if not response:
            return {}
        return json.loads(response.strip())


def organize_acord_data(raw_fields: Dict[str, Any], mappings_path: Optional[str] = None) -> Dict[str, Any]:
    """
    Convenience function to organize ACORD data.
    
    Args:
        raw_fields: Dictionary of raw PDF field names and values
        mappings_path: Optional path to field mappings JSON
        
    Returns:
        Organization result with organized_data
    """
    organizer = AcordOrganizer(mappings_path)
    return organizer.organize(raw_fields)
