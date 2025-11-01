from fastapi import APIRouter, Depends, Request, Form, status, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from sqlalchemy.orm import Session, joinedload
from datetime import datetime, date
from typing import List, Optional

from app.database import get_db
from app import models
from app.shared import templates

router = APIRouter()

# List all sections inventory overview
@router.get("", response_class=HTMLResponse)
async def list_sections_inventory(request: Request, db: Session = Depends(get_db)):
    # Get all sections from material outward records
    sections = db.query(models.MaterialOutward.receiver_section).distinct().all()
    sections = [section[0] for section in sections if section[0]]
    
    # Get inventory summary for each section
    section_inventories = []
    for section in sections:
        inventory_items = db.query(models.SectionInventory).filter(
            models.SectionInventory.section_name == section
        ).all()
        
        total_items = len(inventory_items)
        low_stock_items = len([item for item in inventory_items if item.current_stock <= item.minimum_stock])
        
        section_inventories.append({
            'name': section,
            'total_items': total_items,
            'low_stock_items': low_stock_items,
            'total_value': sum(item.current_stock * (item.material.price if item.material else 0) for item in inventory_items)
        })
    
    return templates.TemplateResponse("section_inventory_list.html", {
        "request": request,
        "section_inventories": section_inventories,
        "sections": sections,
        "active_page": "sections",  # Same as sections since it's related
        "page_title": "Section Inventory",
        "page_subtitle": "Manage section inventory"
    })

# View specific section inventory
@router.get("/{section_name}", response_class=HTMLResponse)
async def view_section_inventory(request: Request, section_name: str, db: Session = Depends(get_db)):
    inventory_items = db.query(models.SectionInventory).options(
        joinedload(models.SectionInventory.material)
    ).filter(
        models.SectionInventory.section_name == section_name
    ).order_by(models.SectionInventory.material_name.asc()).all()
    
    # Get recent transactions for this section
    recent_transactions = db.query(models.SectionInventoryTransaction).options(
        joinedload(models.SectionInventoryTransaction.section_inventory),
        joinedload(models.SectionInventoryTransaction.material_outward)
    ).join(models.SectionInventory).filter(
        models.SectionInventory.section_name == section_name
    ).order_by(models.SectionInventoryTransaction.transaction_date.desc()).limit(50).all()
    
    return templates.TemplateResponse("section_inventory_detail.html", {
        "request": request,
        "section_name": section_name,
        "inventory_items": inventory_items,
        "recent_transactions": recent_transactions
    })

# Add material to section inventory (manual entry)
@router.get("/{section_name}/add", response_class=HTMLResponse)
async def add_to_section_inventory_form(request: Request, section_name: str, db: Session = Depends(get_db)):
    materials = db.query(models.Storage).all()
    
    return templates.TemplateResponse("add_to_section_inventory.html", {
        "request": request,
        "section_name": section_name,
        "materials": materials,
        "current_date": datetime.now()
    })

@router.post("/{section_name}/add")
async def add_to_section_inventory(
    request: Request,
    section_name: str,
    db: Session = Depends(get_db)
):
    form_data = await request.form()
    try:
        material_id = int(form_data.get("material_id"))
        quantity = float(form_data.get("quantity", 0))
        notes = form_data.get("notes", "")
        
        material = db.query(models.Storage).filter(models.Storage.id == material_id).first()
        if not material:
            raise HTTPException(status_code=404, detail="Material not found")
        
        # Check if section inventory item already exists
        section_inventory = db.query(models.SectionInventory).filter(
            models.SectionInventory.section_name == section_name,
            models.SectionInventory.material_id == material_id
        ).first()
        
        if section_inventory:
            # Update existing inventory
            previous_stock = section_inventory.current_stock
            section_inventory.current_stock += quantity
            section_inventory.last_updated = datetime.now()
        else:
            # Create new section inventory item
            section_inventory = models.SectionInventory(
                section_name=section_name,
                material_id=material_id,
                material_name=material.base_name,
                specification=material.defined_name_with_spec,
                current_stock=quantity,
                unit=material.units,
                minimum_stock=0,
                maximum_stock=0
            )
            db.add(section_inventory)
            previous_stock = 0
        
        # Create transaction record
        transaction = models.SectionInventoryTransaction(
            section_inventory=section_inventory,
            transaction_type="inward",
            quantity=quantity,
            previous_stock=previous_stock,
            new_stock=section_inventory.current_stock,
            reference="Manual Entry",
            notes=notes,
            performed_by=form_data.get("performed_by", "System")
        )
        db.add(transaction)
        
        db.commit()
        
        return RedirectResponse(url=f"/section_inventory/{section_name}", status_code=status.HTTP_303_SEE_OTHER)
    
    except Exception as e:
        db.rollback()
        print(f"Error adding to section inventory: {e}")
        
        materials = db.query(models.Storage).all()
        
        return templates.TemplateResponse("add_to_section_inventory.html", {
            "request": request,
            "section_name": section_name,
            "materials": materials,
            "current_date": datetime.now(),
            "error": f"Error adding to section inventory: {str(e)}"
        })

# Update material outward to automatically update section inventory
@router.post("/update_from_outward/{outward_id}")
async def update_section_inventory_from_outward(outward_id: int, db: Session = Depends(get_db)):
    outward = db.query(models.MaterialOutward).options(
        joinedload(models.MaterialOutward.material),
        joinedload(models.MaterialOutward.product)
    ).filter(models.MaterialOutward.id == outward_id).first()
    
    if not outward or outward.status != 'issued':
        return JSONResponse({"status": "error", "message": "Invalid outward entry"})
    
    try:
        if outward.outward_type == 'material':
            # Handle material outward
            await update_section_inventory_for_material(outward, db)
        elif outward.outward_type == 'product':
            # Handle product outward
            await update_section_inventory_for_product(outward, db)
        
        db.commit()
        return JSONResponse({"status": "success", "message": "Section inventory updated successfully"})
    
    except Exception as e:
        db.rollback()
        print(f"Error updating section inventory from outward: {e}")
        return JSONResponse({"status": "error", "message": str(e)})

async def update_section_inventory_for_material(outward, db: Session):
    """Update section inventory for material outward"""
    section_inventory = db.query(models.SectionInventory).filter(
        models.SectionInventory.section_name == outward.receiver_section,
        models.SectionInventory.material_id == outward.material_id
    ).first()
    
    if section_inventory:
        # Update existing inventory
        previous_stock = section_inventory.current_stock
        section_inventory.current_stock += outward.quantity
        section_inventory.last_updated = datetime.now()
    else:
        # Create new section inventory item
        section_inventory = models.SectionInventory(
            section_name=outward.receiver_section,
            material_id=outward.material_id,
            material_name=outward.material_name,
            specification=outward.specification,
            current_stock=outward.quantity,
            unit=outward.material.units if outward.material else 'units',
            minimum_stock=0,
            maximum_stock=0
        )
        db.add(section_inventory)
        previous_stock = 0
    
    # Create transaction record
    transaction = models.SectionInventoryTransaction(
        section_inventory=section_inventory,
        material_outward_id=outward.id,
        transaction_type="inward",
        quantity=outward.quantity,
        previous_stock=previous_stock,
        new_stock=section_inventory.current_stock,
        reference=f"Outward #{outward.id}",
        notes=f"Material outward from main inventory",
        performed_by=outward.issued_by
    )
    db.add(transaction)

async def update_section_inventory_for_product(outward, db: Session):
    """Update section inventory for product outward"""
    if not outward.product:
        return
    
    # Process each material in the product
    for pm in outward.product.product_materials:
        section_inventory = db.query(models.SectionInventory).filter(
            models.SectionInventory.section_name == outward.receiver_section,
            models.SectionInventory.material_id == pm.storage_id
        ).first()
        
        # Calculate quantity (consider pending materials)
        pending_material = db.query(models.PendingOutwardMaterial).filter(
            models.PendingOutwardMaterial.material_outward_id == outward.id,
            models.PendingOutwardMaterial.material_id == pm.storage_id
        ).first()
        
        if pending_material:
            quantity = pending_material.issued_quantity
        else:
            quantity = pm.quantity_needed * outward.product_quantity
        
        if section_inventory:
            # Update existing inventory
            previous_stock = section_inventory.current_stock
            section_inventory.current_stock += quantity
            section_inventory.last_updated = datetime.now()
        else:
            # Create new section inventory item
            section_inventory = models.SectionInventory(
                section_name=outward.receiver_section,
                material_id=pm.storage_id,
                material_name=pm.storage.base_name,
                specification=pm.storage.defined_name_with_spec,
                current_stock=quantity,
                unit=pm.storage.units,
                minimum_stock=0,
                maximum_stock=0
            )
            db.add(section_inventory)
            previous_stock = 0
        
        # Create transaction record
        transaction = models.SectionInventoryTransaction(
            section_inventory=section_inventory,
            material_outward_id=outward.id,
            transaction_type="inward",
            quantity=quantity,
            previous_stock=previous_stock,
            new_stock=section_inventory.current_stock,
            reference=f"Outward #{outward.id}",
            notes=f"Product outward: {outward.product.product_name} (Qty: {outward.product_quantity})",
            performed_by=outward.issued_by
        )
        db.add(transaction)

# Adjust section inventory stock
@router.get("/{section_name}/adjust/{inventory_id}", response_class=HTMLResponse)
async def adjust_section_inventory_form(request: Request, section_name: str, inventory_id: int, db: Session = Depends(get_db)):
    inventory_item = db.query(models.SectionInventory).options(
        joinedload(models.SectionInventory.material)
    ).filter(
        models.SectionInventory.id == inventory_id,
        models.SectionInventory.section_name == section_name
    ).first()
    
    if not inventory_item:
        return templates.TemplateResponse("error.html", {
            "request": request, "status_code": 404, "detail": "Inventory item not found"
        })
    
    return templates.TemplateResponse("adjust_section_inventory.html", {
        "request": request,
        "section_name": section_name,
        "inventory_item": inventory_item
    })

@router.post("/{section_name}/adjust/{inventory_id}")
async def adjust_section_inventory(
    request: Request,
    section_name: str,
    inventory_id: int,
    db: Session = Depends(get_db)
):
    form_data = await request.form()
    inventory_item = db.query(models.SectionInventory).filter(
        models.SectionInventory.id == inventory_id,
        models.SectionInventory.section_name == section_name
    ).first()
    
    if not inventory_item:
        return RedirectResponse(url=f"/section_inventory/{section_name}", status_code=status.HTTP_303_SEE_OTHER)
    
    try:
        adjustment_type = form_data.get("adjustment_type")  # 'add' or 'remove'
        quantity = float(form_data.get("quantity", 0))
        notes = form_data.get("notes", "")
        
        previous_stock = inventory_item.current_stock
        
        if adjustment_type == 'add':
            inventory_item.current_stock += quantity
            transaction_type = "adjustment_in"
        else:
            if inventory_item.current_stock < quantity:
                return templates.TemplateResponse("adjust_section_inventory.html", {
                    "request": request,
                    "section_name": section_name,
                    "inventory_item": inventory_item,
                    "error": f"Cannot remove {quantity} {inventory_item.unit}. Only {inventory_item.current_stock} available."
                })
            inventory_item.current_stock -= quantity
            transaction_type = "adjustment_out"
        
        inventory_item.last_updated = datetime.now()
        
        # Create transaction record
        transaction = models.SectionInventoryTransaction(
            section_inventory=inventory_item,
            transaction_type=transaction_type,
            quantity=quantity,
            previous_stock=previous_stock,
            new_stock=inventory_item.current_stock,
            reference="Manual Adjustment",
            notes=notes,
            performed_by=form_data.get("performed_by", "System")
        )
        db.add(transaction)
        
        db.commit()
        
        return RedirectResponse(url=f"/section_inventory/{section_name}", status_code=status.HTTP_303_SEE_OTHER)
    
    except Exception as e:
        db.rollback()
        print(f"Error adjusting section inventory: {e}")
        
        return templates.TemplateResponse("adjust_section_inventory.html", {
            "request": request,
            "section_name": section_name,
            "inventory_item": inventory_item,
            "error": f"Error adjusting inventory: {str(e)}"
        })

# API endpoint to get section inventory data
@router.get("/api/{section_name}/inventory")
async def get_section_inventory_api(section_name: str, db: Session = Depends(get_db)):
    inventory_items = db.query(models.SectionInventory).options(
        joinedload(models.SectionInventory.material)
    ).filter(
        models.SectionInventory.section_name == section_name
    ).all()
    
    result = []
    for item in inventory_items:
        result.append({
            "id": item.id,
            "material_name": item.material_name,
            "specification": item.specification,
            "current_stock": item.current_stock,
            "unit": item.unit,
            "minimum_stock": item.minimum_stock,
            "maximum_stock": item.maximum_stock,
            "last_updated": item.last_updated.isoformat() if item.last_updated else None
        })
    
    return JSONResponse({"inventory": result})

# Consumption from section inventory
@router.post("/{section_name}/consume/{inventory_id}")
async def consume_from_section_inventory(
    request: Request,
    section_name: str,
    inventory_id: int,
    db: Session = Depends(get_db)
):
    form_data = await request.form()
    inventory_item = db.query(models.SectionInventory).filter(
        models.SectionInventory.id == inventory_id,
        models.SectionInventory.section_name == section_name
    ).first()
    
    if not inventory_item:
        return RedirectResponse(url=f"/section_inventory/{section_name}", status_code=status.HTTP_303_SEE_OTHER)
    
    try:
        quantity = float(form_data.get("quantity", 0))
        reference = form_data.get("reference", "")
        notes = form_data.get("notes", "")
        
        if inventory_item.current_stock < quantity:
            return JSONResponse({
                "status": "error", 
                "message": f"Insufficient stock. Only {inventory_item.current_stock} {inventory_item.unit} available."
            })
        
        previous_stock = inventory_item.current_stock
        inventory_item.current_stock -= quantity
        inventory_item.last_updated = datetime.now()
        
        # Create transaction record
        transaction = models.SectionInventoryTransaction(
            section_inventory=inventory_item,
            transaction_type="consumption",
            quantity=quantity,
            previous_stock=previous_stock,
            new_stock=inventory_item.current_stock,
            reference=reference,
            notes=notes,
            performed_by=form_data.get("performed_by", "System")
        )
        db.add(transaction)
        
        db.commit()
        
        return JSONResponse({"status": "success", "message": "Consumption recorded successfully"})
    
    except Exception as e:
        db.rollback()
        print(f"Error consuming from section inventory: {e}")
        return JSONResponse({"status": "error", "message": str(e)})