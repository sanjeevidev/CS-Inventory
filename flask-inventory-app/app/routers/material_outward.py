from fastapi import APIRouter, Depends, Request, Form, status, HTTPException, UploadFile, File
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from sqlalchemy.orm import Session, joinedload
from datetime import datetime, date
from typing import List, Optional
import os
import uuid

from app.database import get_db
from app import models
from app.shared import templates

router = APIRouter()

# List all material outward entries
@router.get("", response_class=HTMLResponse)
async def list_material_outward(request: Request, db: Session = Depends(get_db)):
    outward_entries = db.query(models.MaterialOutward).options(
        joinedload(models.MaterialOutward.material),
        joinedload(models.MaterialOutward.product),
        joinedload(models.MaterialOutward.pending_outward_materials).joinedload(models.PendingOutwardMaterial.material)
    ).order_by(models.MaterialOutward.date.desc(), models.MaterialOutward.id.desc()).all()
    
    return templates.TemplateResponse("material_outward.html", {
        "request": request,
        "outward_entries": outward_entries,
        "active_page": "material_outward",
        "page_title": "Material Outward",
        "page_subtitle": "Manage outward materials"
    })

# Add material outward form
@router.get("/add", response_class=HTMLResponse)
async def add_material_outward_form(request: Request, db: Session = Depends(get_db)):
    # Get all materials from storage
    materials = db.query(models.Storage).all()
    
    # Get all products with their materials
    products = db.query(models.Product).options(
        joinedload(models.Product.product_materials).joinedload(models.ProductMaterial.storage)
    ).all()
    
    # Define common sections
    sections = ["Fabrication", "Machinery", "Cutting", "Polish","Utensils", "Last Room"]
    
    return templates.TemplateResponse("add_material_outward_enhanced.html", {
        "request": request,
        "materials": materials,
        "products": products,
        "sections": sections,
        "current_date": date.today()
    })

# API endpoint to get product materials
@router.get("/api/product/{product_id}")
async def get_product_materials(product_id: int, db: Session = Depends(get_db)):
    try:
        product = db.query(models.Product).options(
            joinedload(models.Product.product_materials).joinedload(models.ProductMaterial.storage)
        ).filter(models.Product.id == product_id).first()
        
        if not product:
            raise HTTPException(status_code=404, detail="Product not found")
        
        materials = []
        for pm in product.product_materials:
            material_info = {
                "material_id": pm.storage_id,
                "material_name": pm.storage.base_name,
                "specification": pm.storage.defined_name_with_spec,
                "quantity_needed": pm.quantity_needed,
                "current_stock": pm.storage.current_stock,
                "unit": pm.storage.units
            }
            materials.append(material_info)
        
        return JSONResponse({
            "product_id": product.id,
            "product_name": product.product_name,
            "product_description": product.product_description,
            "materials": materials
        })
    except Exception as e:
        print(f"Error getting product materials: {e}")
        return JSONResponse({"error": str(e)}, status_code=500)

# API endpoint to search materials
@router.get("/api/search_materials")
async def search_materials(request: Request, q: str = "", db: Session = Depends(get_db)):
    try:
        if not q:
            return JSONResponse({"materials": []})
        
        # Search for materials by base_name or defined_name_with_spec
        materials = db.query(models.Storage).filter(
            models.Storage.base_name.ilike(f'%{q}%') |
            models.Storage.defined_name_with_spec.ilike(f'%{q}%')
        ).limit(20).all()
        
        # Format the results
        result = []
        for material in materials:
            result.append({
                "id": material.id,
                "base_name": material.base_name or "",
                "defined_name_with_spec": material.defined_name_with_spec or "",
                "current_stock": material.current_stock or 0,
                "units": material.units or ""
            })
        
        return JSONResponse({"materials": result})
    except Exception as e:
        print(f"Error searching materials: {e}")
        return JSONResponse({"materials": []})

# Add material outward
@router.post("/add")
async def add_material_outward(
    request: Request,
    db: Session = Depends(get_db)
):
    form_data = await request.form()
    try:
        outward_type = form_data.get("outward_type")
        
        if outward_type == "material":
            return await add_material_outward_material(form_data, db)
        elif outward_type == "product":
            return await add_material_outward_product(form_data, db)
        else:
            raise HTTPException(status_code=400, detail="Invalid outward type")
            
    except Exception as e:
        print(f"Error adding material outward: {e}")
        return await render_error_form(request, db, f"Error adding material outward: {str(e)}")

async def add_material_outward_material(form_data, db: Session):
    """Handle material-type outward"""
    # Get material details
    material_id = int(form_data.get("material_id"))
    material = db.query(models.Storage).filter(models.Storage.id == material_id).first()
    
    if not material:
        raise HTTPException(status_code=404, detail="Material not found")
    
    # Check stock
    quantity = int(form_data.get("quantity", 0))
    if material.current_stock < quantity:
        raise HTTPException(status_code=400, detail=f"Insufficient stock. Only {material.current_stock} {material.units} available.")
    
    # Create outward entry
    outward = models.MaterialOutward(
        outward_type="material",
        material_id=material_id,
        material_name=material.base_name,
        specification=material.defined_name_with_spec,
        receiver_section=form_data.get("receiver_section"),
        quantity=quantity,
        date=datetime.strptime(form_data.get("date"), "%Y-%m-%d").date() if form_data.get("date") else date.today(),
        reason=form_data.get("reason"),
        issued_by=form_data.get("issued_by"),
        received_by=form_data.get("received_by"),
        status="issued"
    )
    
    db.add(outward)
    
    # Update stock
    material.current_stock = float(material.current_stock) - float(quantity)
    
    db.commit()
    return RedirectResponse(url="/material_outward", status_code=status.HTTP_303_SEE_OTHER)

async def add_material_outward_product(form_data, db: Session):
    """Handle product-type outward"""
    product_id = int(form_data.get("product_id"))
    product_quantity = int(form_data.get("product_quantity", 1))
    
    # Get product with materials
    product = db.query(models.Product).options(
        joinedload(models.Product.product_materials).joinedload(models.ProductMaterial.storage)
    ).filter(models.Product.id == product_id).first()
    
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    
    # Create outward entry
    outward = models.MaterialOutward(
        outward_type="product",
        product_id=product_id,
        material_name=product.product_name,
        specification=product.product_description,
        receiver_section=form_data.get("receiver_section"),
        quantity=0,  # Will be calculated from materials
        product_quantity=product_quantity,
        date=datetime.strptime(form_data.get("date"), "%Y-%m-%d").date() if form_data.get("date") else date.today(),
        reason=form_data.get("reason"),
        issued_by=form_data.get("issued_by"),
        received_by=form_data.get("received_by"),
        status="issued"
    )
    
    db.add(outward)
    db.flush()  # Get the ID
    
    # Process each material required for the product
    all_materials_available = True
    
    for pm in product.product_materials:
        material = pm.storage
        required_quantity = pm.quantity_needed * product_quantity
        available_quantity = material.current_stock
        issued_quantity = min(required_quantity, available_quantity)
        pending_quantity = max(0, required_quantity - available_quantity)
        
        # Create pending outward material if there's insufficient stock
        if pending_quantity > 0:
            all_materials_available = False
            pending_material = models.PendingOutwardMaterial(
                material_outward_id=outward.id,
                material_id=material.id,
                material_name=material.base_name,
                required_quantity=required_quantity,
                available_quantity=available_quantity,
                issued_quantity=issued_quantity,
                pending_quantity=pending_quantity,
                status="pending" if issued_quantity == 0 else "partial"
            )
            db.add(pending_material)
        
        # Update stock for issued quantity
        if issued_quantity > 0:
            material.current_stock = float(material.current_stock) - float(issued_quantity)
            outward.quantity += issued_quantity  # Sum up total quantity issued
    
    # Update outward status
    if not all_materials_available:
        outward.status = "partial"
    
    db.commit()

    from app.routers.section_inventory import update_section_inventory_from_outward 
    await update_section_inventory_from_outward(outward.id, db)
    return RedirectResponse(url="/material_outward", status_code=status.HTTP_303_SEE_OTHER)

async def render_error_form(request: Request, db: Session, error_message: str):
    """Re-render the form with error message"""
    materials = db.query(models.Storage).all()
    products = db.query(models.Product).options(
        joinedload(models.Product.product_materials).joinedload(models.ProductMaterial.storage)
    ).all()
    sections = ["Fabrication", "Machinery", "Cutting", "Polish","Utensils", "Last Room"]
    
    return templates.TemplateResponse("add_material_outward_enhanced.html", {
        "request": request,
        "materials": materials,
        "products": products,
        "sections": sections,
        "current_date": date.today(),
        "error": error_message
    })

# View material outward
@router.get("/{outward_id}", response_class=HTMLResponse)
async def view_material_outward(request: Request, outward_id: int, db: Session = Depends(get_db)):
    outward = db.query(models.MaterialOutward).options(
        joinedload(models.MaterialOutward.material),
        joinedload(models.MaterialOutward.product),
        joinedload(models.MaterialOutward.pending_outward_materials).joinedload(models.PendingOutwardMaterial.material)
    ).filter(models.MaterialOutward.id == outward_id).first()
    
    if not outward:
        return templates.TemplateResponse("error.html", {
            "request": request, "status_code": 404, "detail": "Material outward entry not found"
        })
    
    # Get product materials if it's a product outward
    product_materials = []
    if outward.outward_type == "product" and outward.product:
        product_materials = outward.product.product_materials
    
    return templates.TemplateResponse("view_material_outward_enhanced.html", {
        "request": request,
        "outward": outward,
        "product_materials": product_materials
    })

# Edit material outward form
@router.get("/edit/{outward_id}", response_class=HTMLResponse)
async def edit_material_outward_form(request: Request, outward_id: int, db: Session = Depends(get_db)):
    outward = db.query(models.MaterialOutward).options(
        joinedload(models.MaterialOutward.material),
        joinedload(models.MaterialOutward.product),
        joinedload(models.MaterialOutward.pending_outward_materials).joinedload(models.PendingOutwardMaterial.material)
    ).filter(models.MaterialOutward.id == outward_id).first()
    
    if not outward:
        return templates.TemplateResponse("error.html", {
            "request": request, "status_code": 404, "detail": "Material outward entry not found"
        })
    
    sections = ["Fabrication", "Machinery", "Cutting", "Polish","Utensils", "Last Room"]
    
    return templates.TemplateResponse("edit_material_outward_enhanced.html", {
        "request": request,
        "outward": outward,
        "sections": sections
    })

# Edit material outward
@router.post("/edit/{outward_id}")
async def update_material_outward(
    request: Request,
    outward_id: int,
    db: Session = Depends(get_db)
):
    form_data = await request.form()
    outward = db.query(models.MaterialOutward).options(
        joinedload(models.MaterialOutward.material),
        joinedload(models.MaterialOutward.pending_outward_materials)
    ).filter(models.MaterialOutward.id == outward_id).first()
    
    if not outward:
        return RedirectResponse(url="/material_outward", status_code=status.HTTP_303_SEE_OTHER)
    
    try:
        # Update common fields
        outward.receiver_section = form_data.get("receiver_section")
        outward.reason = form_data.get("reason")
        outward.date = datetime.strptime(form_data.get("date"), "%Y-%m-%d").date() if form_data.get("date") else outward.date
        outward.issued_by = form_data.get("issued_by")
        outward.received_by = form_data.get("received_by")
        outward.status = form_data.get("status", "issued")
        
        # Handle material-type outward quantity update
        if outward.outward_type == "material":
            new_quantity = int(form_data.get("quantity", 0))
            if new_quantity != outward.quantity:
                # Calculate difference
                quantity_diff = new_quantity - outward.quantity
                
                # Check if enough stock is available (considering we're restoring the old quantity)
                if outward.material.current_stock + outward.quantity < new_quantity:
                    sections = ["Fabrication", "Machinery", "Cutting", "Polish","Utensils", "Last Room"]
                    return templates.TemplateResponse("edit_material_outward_enhanced.html", {
                        "request": request,
                        "outward": outward,
                        "sections": sections,
                        "error": f"Insufficient stock. Only {outward.material.current_stock + outward.quantity} {outward.material.units} available."
                    })
                
                # Update stock
                outward.material.current_stock = float(outward.material.current_stock) - float(quantity_diff)
                outward.quantity = new_quantity
        
        # Handle product-type outward - resolve pending materials
        elif outward.outward_type == "product":
            # Process pending material resolutions
            resolve_pending = form_data.getlist("resolve_pending[]")
            for pending_id in resolve_pending:
                pending_material = next((p for p in outward.pending_outward_materials if p.id == int(pending_id)), None)
                if pending_material:
                    resolve_quantity = int(form_data.get(f"resolve_quantity[{pending_id}]", 0))
                    
                    if resolve_quantity > 0 and resolve_quantity <= pending_material.pending_quantity:
                        # Update pending material
                        pending_material.issued_quantity += resolve_quantity
                        pending_material.pending_quantity -= resolve_quantity
                        pending_material.available_quantity = pending_material.material.current_stock
                        
                        if pending_material.pending_quantity == 0:
                            pending_material.status = "resolved"
                        else:
                            pending_material.status = "partial"
                        
                        # Update material stock
                        pending_material.material.current_stock = float(pending_material.material.current_stock) - float(resolve_quantity)
                        
                        # Update outward total quantity
                        outward.quantity += resolve_quantity
            
            # Check if all pending materials are resolved
            all_resolved = all(pm.pending_quantity == 0 for pm in outward.pending_outward_materials)
            if all_resolved:
                outward.status = "completed"
        
        db.commit()
        return RedirectResponse(url="/material_outward", status_code=status.HTTP_303_SEE_OTHER)
    
    except Exception as e:
        db.rollback()
        print(f"Error updating material outward: {e}")
        
        sections = ["Fabrication", "Machinery", "Cutting", "Polish","Utensils", "Last Room"]
        return templates.TemplateResponse("edit_material_outward_enhanced.html", {
            "request": request,
            "outward": outward,
            "sections": sections,
            "error": f"Error updating material outward: {str(e)}"
        })

# Delete material outward
@router.post("/delete/{outward_id}")
async def delete_material_outward(outward_id: int, db: Session = Depends(get_db)):
    outward = db.query(models.MaterialOutward).options(
        joinedload(models.MaterialOutward.material),
        joinedload(models.MaterialOutward.pending_outward_materials).joinedload(models.PendingOutwardMaterial.material)
    ).filter(models.MaterialOutward.id == outward_id).first()
    
    if outward:
        try:
            # Restore stock based on outward type
            if outward.outward_type == "material":
                # Restore material stock
                if outward.material:
                    outward.material.current_stock = float(outward.material.current_stock) + float(outward.quantity)
            
            elif outward.outward_type == "product":
                # Restore stock for all issued materials
                for pending_material in outward.pending_outward_materials:
                    if pending_material.material and pending_material.issued_quantity > 0:
                        pending_material.material.current_stock = float(pending_material.material.current_stock) + float(pending_material.issued_quantity)
            
            # Delete the outward entry (cascade will handle pending_outward_materials)
            db.delete(outward)
            db.commit()
            
        except Exception as e:
            db.rollback()
            print(f"Error deleting material outward: {e}")
    
    return RedirectResponse(url="/material_outward", status_code=status.HTTP_303_SEE_OTHER)

# Resolve pending outward material
@router.post("/pending/resolve/{pending_id}")
async def resolve_pending_outward_material(
    request: Request,
    pending_id: int,
    db: Session = Depends(get_db)
):
    form_data = await request.form()
    pending_material = db.query(models.PendingOutwardMaterial).options(
        joinedload(models.PendingOutwardMaterial.material_outward),
        joinedload(models.PendingOutwardMaterial.material)
    ).filter(models.PendingOutwardMaterial.id == pending_id).first()
    
    if pending_material:
        try:
            resolve_quantity = int(form_data.get("resolve_quantity", 0))
            
            if resolve_quantity > 0 and resolve_quantity <= pending_material.pending_quantity:
                # Update pending material
                pending_material.issued_quantity += resolve_quantity
                pending_material.pending_quantity -= resolve_quantity
                pending_material.available_quantity = pending_material.material.current_stock
                
                if pending_material.pending_quantity == 0:
                    pending_material.status = "resolved"
                else:
                    pending_material.status = "partial"
                
                # Update material stock
                pending_material.material.current_stock = float(pending_material.material.current_stock) - float(resolve_quantity)
                
                # Update outward total quantity
                pending_material.material_outward.quantity += resolve_quantity
                
                # Check if all pending materials are resolved
                outward = pending_material.material_outward
                all_resolved = all(pm.pending_quantity == 0 for pm in outward.pending_outward_materials)
                if all_resolved:
                    outward.status = "completed"
                
                db.commit()
        
        except Exception as e:
            db.rollback()
            print(f"Error resolving pending outward material: {e}")
    
    return RedirectResponse(url="/material_outward", status_code=status.HTTP_303_SEE_OTHER)