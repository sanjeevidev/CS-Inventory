from fastapi import APIRouter, Depends, Request, Form, status, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from sqlalchemy.orm import Session
from datetime import datetime
from typing import List

from app.database import get_db
from app import models
from app.shared import templates

router = APIRouter()

# List all sections
@router.get("", response_class=HTMLResponse)
async def list_sections(request: Request, db: Session = Depends(get_db)):
    sections = db.query(models.Section).order_by(models.Section.section_name.asc()).all()
    
    return templates.TemplateResponse("sections.html", {
        "request": request,
        "sections": sections,
        "active_page": "sections",
        "page_title": "Sections",
        "page_subtitle": "Manage sections"
    })

# Add section form
@router.get("/add", response_class=HTMLResponse)
async def add_section_form(request: Request):
    return templates.TemplateResponse("add_section.html", {
        "request": request
    })

# Add section
@router.post("/add")
async def add_section(
    request: Request,
    db: Session = Depends(get_db)
):
    form_data = await request.form()
    try:
        # Check if section already exists
        existing_section = db.query(models.Section).filter(
            models.Section.section_name == form_data.get("section_name")
        ).first()
        
        if existing_section:
            return templates.TemplateResponse("add_section.html", {
                "request": request,
                "error": "Section with this name already exists.",
                "form_data": dict(form_data)
            })
        
        # Create new section
        section = models.Section(
            section_name=form_data.get("section_name"),
            products_they_create=form_data.get("products_they_create"),
            inventory_details=form_data.get("inventory_details"),
            product_development_status=form_data.get("product_development_status")
        )
        
        db.add(section)
        db.commit()
        
        return RedirectResponse(url="/sections", status_code=status.HTTP_303_SEE_OTHER)
    except Exception as e:
        db.rollback()
        print(f"Error adding section: {e}")
        
        return templates.TemplateResponse("add_section.html", {
            "request": request,
            "error": f"Error adding section: {str(e)}",
            "form_data": dict(form_data)
        })

# Edit section form
@router.get("/edit/{section_id}", response_class=HTMLResponse)
async def edit_section_form(request: Request, section_id: int, db: Session = Depends(get_db)):
    section = db.query(models.Section).filter(models.Section.id == section_id).first()
    
    if not section:
        return templates.TemplateResponse("error.html", {
            "request": request, "status_code": 404, "detail": "Section not found"
        })
    
    return templates.TemplateResponse("edit_section.html", {
        "request": request,
        "section": section
    })

# Edit section
@router.post("/edit/{section_id}")
async def update_section(
    request: Request,
    section_id: int,
    db: Session = Depends(get_db)
):
    form_data = await request.form()
    section = db.query(models.Section).filter(models.Section.id == section_id).first()
    
    if not section:
        return RedirectResponse(url="/sections", status_code=status.HTTP_303_SEE_OTHER)
    
    try:
        # Check if section name already exists (excluding current section)
        existing_section = db.query(models.Section).filter(
            models.Section.section_name == form_data.get("section_name"),
            models.Section.id != section_id
        ).first()
        
        if existing_section:
            return templates.TemplateResponse("edit_section.html", {
                "request": request,
                "section": section,
                "error": "Section with this name already exists."
            })
        
        # Update section
        section.section_name = form_data.get("section_name")
        section.products_they_create = form_data.get("products_they_create")
        section.inventory_details = form_data.get("inventory_details")
        section.product_development_status = form_data.get("product_development_status")
        
        db.commit()
        
        return RedirectResponse(url="/sections", status_code=status.HTTP_303_SEE_OTHER)
    except Exception as e:
        db.rollback()
        print(f"Error updating section: {e}")
        
        return templates.TemplateResponse("edit_section.html", {
            "request": request,
            "section": section,
            "error": f"Error updating section: {str(e)}"
        })

# Delete section
@router.post("/delete/{section_id}")
async def delete_section(section_id: int, db: Session = Depends(get_db)):
    section = db.query(models.Section).filter(models.Section.id == section_id).first()
    
    if section:
        # Check if section has associated products
        product_count = db.query(models.Product).filter(
            models.Product.section_id == section_id  # Use section_id instead of section_name
        ).count()
        
        if product_count > 0:
            # Don't delete sections with associated products
            return RedirectResponse(url="/sections", status_code=status.HTTP_303_SEE_OTHER)
        
        db.delete(section)
        db.commit()
    
    return RedirectResponse(url="/sections", status_code=status.HTTP_303_SEE_OTHER)

# Section details (HTML)
@router.get("/{section_id}", response_class=HTMLResponse)
async def section_details(request: Request, section_id: int, db: Session = Depends(get_db)):
    section = db.query(models.Section).filter(models.Section.id == section_id).first()
    
    if not section:
        return templates.TemplateResponse("error.html", {
            "request": request, "status_code": 404, "detail": "Section not found"
        })
    
    # Get associated products
    products = db.query(models.Product).filter(
        models.Product.section_id == section_id
    ).all()
    
    return templates.TemplateResponse("section_details.html", {
        "request": request,
        "section": section,
        "products": products
    })


# In the get_section_details function, update the product query:
@router.get("/api/{section_id}")
async def get_section_details(section_id: int, db: Session = Depends(get_db)):
    section = db.query(models.Section).filter(models.Section.id == section_id).first()
    
    if not section:
        raise HTTPException(status_code=404, detail="Section not found")
    
    # Get products associated with this section
    products = db.query(models.Product).filter(
        models.Product.section_id == section_id  # Use section_id instead of section_name
    ).all()
    
    return JSONResponse({
        "id": section.id,
        "section_name": section.section_name,
        "products_they_create": section.products_they_create,
        "inventory_details": section.inventory_details,
        "product_development_status": section.product_development_status,
        "product_count": len(products),
        "products": [{"id": p.id, "product_name": p.product_name} for p in products]
    })