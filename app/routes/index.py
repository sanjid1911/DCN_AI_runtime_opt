"""
Routes Index - Central route aggregation

All routes flow through this file.
Request path: app.py → index.py → [module].py → controller → service
"""
from fastapi import APIRouter

from app.routes.extraction import router as extraction_router

# Main router aggregates all sub-routers
main_router = APIRouter()
main_router.include_router(extraction_router)


# =============================================================================
# API ROUTES REGISTRY
# =============================================================================
# 
# EXTRACTION MODULE (/api)
# ├── POST /api/extract-acord
# │   └── routes/extraction.py → controller → service
# │
# └── POST /api/detect-acord
#     └── routes/extraction.py → controller → service
#
# ROOT ENDPOINTS (/)
# ├── GET /         → app.py
# └── GET /health   → app.py
# =============================================================================
