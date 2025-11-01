from sqlalchemy import Column, Integer, String, Float, Text, Boolean, Date, DateTime, ForeignKey, Table
from sqlalchemy.orm import relationship, backref
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime, date
import random

Base = declarative_base()

class Dealer(Base):
    __tablename__ = 'dealer'
    
    id = Column(Integer, primary_key=True)
    name = Column(String(120), nullable=False)
    address = Column(String(250))
    city = Column(String(100))
    state = Column(String(100))
    country = Column(String(100))
    pincode = Column(String(20))
    telephone = Column(String(50))
    mobile = Column(String(50))
    email = Column(String(120))
    gst_no = Column(String(50))
    bank_name = Column(String(100))
    account_no = Column(String(100))
    ifsc_code = Column(String(50))
    
    materials = relationship('Storage', back_populates='dealer', lazy='dynamic')

class ProductMaterial(Base):
    __tablename__ = 'product_material'
    
    product_id = Column(Integer, ForeignKey('product.id'), primary_key=True)
    storage_id = Column(Integer, ForeignKey('storage.id'), primary_key=True)
    quantity_needed = Column(Integer, nullable=False, default=1)

    product = relationship('Product', back_populates='product_materials')
    storage = relationship('Storage', back_populates='product_materials')

class Product(Base):
    __tablename__ = 'product'
    
    id = Column(Integer, primary_key=True)
    product_name = Column(String(128), nullable=False)
    product_description = Column(Text)
    section_id = Column(Integer, ForeignKey('section.id'))  # Foreign key to section
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    product_materials = relationship('ProductMaterial', back_populates='product', cascade='all, delete-orphan')
    boms = relationship('BOM', back_populates='product')
    
    # Relationship to section
    section = relationship('Section', back_populates='products')

class Storage(Base):
    __tablename__ = 'storage'
    
    id = Column(Integer, primary_key=True)
    base_name = Column(String(128))
    defined_name_with_spec = Column(String(256))
    brand = Column(String(128))
    hsn_code = Column(String(32))
    dealer_id = Column(Integer, ForeignKey('dealer.id'))
    tax = Column(Float)
    price = Column(Float)
    current_stock = Column(Float)
    units = Column(String(32))
    created_at = Column(DateTime, default=datetime.now)  # Make sure this exists
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)  # And this
    
    dealer = relationship('Dealer', back_populates='materials')
    product_materials = relationship('ProductMaterial', back_populates='storage')
    bom_materials = relationship('BOMMaterial', back_populates='storage')
    supply_items = relationship('BOMSupplyItem', back_populates='storage')
    po_items = relationship('PurchaseOrderItem', back_populates='material')

class BOM(Base):
    __tablename__ = 'bom'
    
    id = Column(Integer, primary_key=True)
    product_id = Column(Integer, ForeignKey('product.id'))
    product_quantity = Column(Integer)
    consignee = Column(String(128))
    date = Column(Date, default=date.today)
    status = Column(String(20), default='pending')
    completion_date = Column(Date, nullable=True)
    notes = Column(Text)
    bom_identifier = Column(String(50), unique=True, nullable=False)
    
    product = relationship('Product', back_populates='boms')
    materials = relationship('BOMMaterial', back_populates='bom', cascade='all, delete-orphan')
    supply_transactions = relationship('BOMSupplyTransaction', back_populates='bom', cascade='all, delete-orphan')
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if not self.bom_identifier:
            self.bom_identifier = f"BOM-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{random.randint(1000, 9999)}"
    
    @property
    def total_required_materials(self):
        return sum(m.quantity_required for m in self.materials)
    
    @property
    def total_provided_materials(self):
        provided = 0
        for transaction in self.supply_transactions:
            for item in transaction.supply_items:
                provided += item.quantity_provided
        return provided
    
    @property
    def progress_percentage(self):
        if self.total_required_materials == 0:
            return 0
        return (self.total_provided_materials / self.total_required_materials) * 100

class BOMMaterial(Base):
    __tablename__ = 'bom_material'
    
    id = Column(Integer, primary_key=True)
    bom_id = Column(Integer, ForeignKey('bom.id'))
    storage_id = Column(Integer, ForeignKey('storage.id'))
    quantity_required = Column(Float)
    quantity_provided = Column(Float, default=0)
    is_fully_provided = Column(Boolean, default=False)
    
    bom = relationship('BOM', back_populates='materials')
    storage = relationship('Storage', back_populates='bom_materials')

class BOMSupplyTransaction(Base):
    __tablename__ = 'bom_supply_transaction'
    
    id = Column(Integer, primary_key=True)
    bom_id = Column(Integer, ForeignKey('bom.id'))
    supply_date = Column(Date, default=date.today)
    supply_type = Column(String(20))
    notes = Column(Text)
    
    bom = relationship('BOM', back_populates='supply_transactions')
    supply_items = relationship('BOMSupplyItem', back_populates='transaction', cascade='all, delete-orphan')

class BOMSupplyItem(Base):
    __tablename__ = 'bom_supply_item'
    
    id = Column(Integer, primary_key=True)
    transaction_id = Column(Integer, ForeignKey('bom_supply_transaction.id'))
    bom_id = Column(Integer, ForeignKey('bom.id'))
    storage_id = Column(Integer, ForeignKey('storage.id'))
    quantity_provided = Column(Float)
    
    transaction = relationship('BOMSupplyTransaction', back_populates='supply_items')
    storage = relationship('Storage', back_populates='supply_items')
    bom = relationship('BOM')

class CompanyBranch(Base):
    __tablename__ = 'company_branches'
    
    id = Column(Integer, primary_key=True)
    company_name = Column(String(120), nullable=False)
    branch_name = Column(String(120), nullable=False)
    address = Column(String(250), nullable=False)
    city = Column(String(100), nullable=False)
    state = Column(String(100), nullable=False)
    pincode = Column(String(20), nullable=False)
    gst_no = Column(String(50), nullable=False)
    state_code = Column(String(10), nullable=False)
    email = Column(String(120), nullable=False)
    branch_indicator = Column(String(1), nullable=False)
    
    def __repr__(self):
        return f'<CompanyBranch {self.branch_name}>'

class Consignee(Base):
    __tablename__ = 'consignees'
    
    id = Column(Integer, primary_key=True)
    company_name = Column(String(120), nullable=False)
    branch_name = Column(String(120), nullable=False)
    address = Column(String(250), nullable=False)
    city = Column(String(100), nullable=False)
    state = Column(String(100), nullable=False)
    pincode = Column(String(20), nullable=False)
    gst_no = Column(String(50), nullable=False)
    state_code = Column(String(10), nullable=False)
    email = Column(String(120), nullable=False)
    branch_indicator = Column(String(1), nullable=False)
    
    def __repr__(self):
        return f'<Consignee {self.branch_name}>'

class PurchaseOrder(Base):
    __tablename__ = 'purchase_order'
    
    po_no = Column(Integer, primary_key=True)
    dealer_id = Column(Integer, ForeignKey('dealer.id'))
    date = Column(Date, default=date.today)
    status = Column(String(20))
    notes = Column(Text)
    discount = Column(Float, default=0.0)
    invoice_branch_id = Column(Integer, ForeignKey('company_branches.id'))
    consignee_id = Column(Integer, ForeignKey('consignees.id'))
    
    dealer = relationship('Dealer', backref='purchase_orders')
    invoice_branch = relationship('CompanyBranch', foreign_keys=[invoice_branch_id])
    consignee = relationship('Consignee', foreign_keys=[consignee_id])
    items = relationship('PurchaseOrderItem', back_populates='purchase_order', cascade='all, delete-orphan')
    
    @property
    def total_quantity(self):
        return sum(item.quantity for item in self.items)
    
    @property
    def subtotal(self):
        return sum(item.price * item.quantity for item in self.items)
    
    @property
    def tax_amount(self):
        return self.subtotal * 0.1  # 10% tax
    
    @property
    def discount_amount(self):
        return self.subtotal * (self.discount / 100)
    
    @property
    def grand_total(self):
        return self.subtotal + self.tax_amount - self.discount_amount
    
    @property
    def total(self):
        return self.subtotal
    
    @property
    def voucher_number(self):
        current_year = self.date.year % 100
        next_year = current_year + 1
        return f"PO-{self.invoice_branch.branch_indicator if self.invoice_branch else 'N'}-{self.po_no}-{current_year}-{next_year}"

class PurchaseOrderItem(Base):
    __tablename__ = 'purchase_order_item'
    
    id = Column(Integer, primary_key=True)
    po_no = Column(Integer, ForeignKey('purchase_order.po_no'))
    material_id = Column(Integer, ForeignKey('storage.id'))
    material_name = Column(String(256))
    spec = Column(String(256))
    brand = Column(String(128))
    dealer_name = Column(String(120))
    quantity = Column(Integer)
    price = Column(Float)
    unit = Column(String(50))
    
    purchase_order = relationship('PurchaseOrder', back_populates='items')
    material = relationship('Storage', back_populates='po_items')


class MaterialInward(Base):
    __tablename__ = 'material_inward'
    
    id = Column(Integer, primary_key=True)
    po_no = Column(Integer, ForeignKey('purchase_order.po_no'))
    dealer_name = Column(String(128))
    po_date = Column(Date)
    date_of_inward = Column(Date, default=date.today)
    bill_no = Column(String(64))
    bill_date = Column(Date)
    cost = Column(Float)
    payment_method = Column(String(64))
    status = Column(String(20), default='partial')  # partial, completed
    is_pending_inward = Column(Boolean, default=False)  # Flag for pending material inwards
    
    # Relationships
    items = relationship('MaterialInwardItem', back_populates='material_inward')
    pending_materials_list = relationship('PendingMaterial', back_populates='material_inward')
    resolution_history = relationship('PendingMaterialResolution', back_populates='material_inward')
    purchase_order = relationship('PurchaseOrder')

class MaterialInwardItem(Base):
    __tablename__ = 'material_inward_items'
    
    id = Column(Integer, primary_key=True)
    material_inward_id = Column(Integer, ForeignKey('material_inward.id'))
    po_item_id = Column(Integer, ForeignKey('purchase_order_item.id'))
    material_name = Column(String(256))
    spec = Column(String(256))
    brand = Column(String(128))
    ordered_quantity = Column(Integer)
    quantity_received = Column(Integer, default=0)
    unit = Column(String(50))
    status = Column(String(20), default='pending')  # pending, partial, completed
    
    material_inward = relationship('MaterialInward', back_populates='items')
    po_item = relationship('PurchaseOrderItem')



# Add a new model for tracking resolution of pending materials
class PendingMaterialResolution(Base):
    __tablename__ = 'pending_material_resolution'
    
    id = Column(Integer, primary_key=True)
    material_inward_id = Column(Integer, ForeignKey('material_inward.id'))
    pending_material_id = Column(Integer, ForeignKey('pending_materials.id'))
    resolution_date = Column(Date, default=date.today)
    resolution_bill_no = Column(String(64))
    resolved_quantity = Column(Integer)
    proof_document_path = Column(String(255))
    notes = Column(Text)
    
    material_inward = relationship('MaterialInward', back_populates='resolution_history')
    pending_material = relationship('PendingMaterial', back_populates='resolutions')



# Update the PendingMaterial model
class PendingMaterial(Base):
    __tablename__ = 'pending_materials'
    
    id = Column(Integer, primary_key=True)
    po_no = Column(Integer, ForeignKey('purchase_order.po_no'))
    po_item_id = Column(Integer, ForeignKey('purchase_order_item.id'))
    material_name = Column(String(256))
    spec = Column(String(256))
    brand = Column(String(128))
    ordered_quantity = Column(Integer)
    received_quantity = Column(Integer, default=0)
    pending_quantity = Column(Integer)
    unit = Column(String(50))
    status = Column(String(20), default='pending')  # pending, partially_resolved, resolved
    original_inward_id = Column(Integer, ForeignKey('material_inward.id'))
    
    purchase_order = relationship('PurchaseOrder')
    po_item = relationship('PurchaseOrderItem')
    original_inward = relationship('MaterialInward')
    material_inward = relationship('MaterialInward', back_populates='pending_materials_list')
    resolutions = relationship(
        "PendingMaterialResolution",
        back_populates="pending_material",
        cascade="all, delete-orphan"
    )

class MaterialOutward(Base):
    __tablename__ = 'material_outward'
    
    id = Column(Integer, primary_key=True)
    outward_type = Column(String(20), default='material')  # 'material' or 'product'
    material_id = Column(Integer, ForeignKey('storage.id'), nullable=True)
    product_id = Column(Integer, ForeignKey('product.id'), nullable=True)
    material_name = Column(String(256))
    specification = Column(String(256))
    receiver_section = Column(String(128))
    quantity = Column(Integer)
    product_quantity = Column(Integer, default=1)  # For product type
    date = Column(Date, default=date.today)
    reason = Column(String(256))
    issued_by = Column(String(128))
    received_by = Column(String(128))
    status = Column(String(20), default='issued')
    
    # Relationships
    material = relationship('Storage')
    product = relationship('Product')
    pending_outward_materials = relationship('PendingOutwardMaterial', back_populates='material_outward', cascade='all, delete-orphan')

class PendingOutwardMaterial(Base):
    __tablename__ = 'pending_outward_materials'
    
    id = Column(Integer, primary_key=True)
    material_outward_id = Column(Integer, ForeignKey('material_outward.id'))
    material_id = Column(Integer, ForeignKey('storage.id'))
    material_name = Column(String(256))
    required_quantity = Column(Integer)
    available_quantity = Column(Integer)
    issued_quantity = Column(Integer)
    pending_quantity = Column(Integer)
    status = Column(String(20), default='pending')
    
    # Relationships
    material_outward = relationship('MaterialOutward', back_populates='pending_outward_materials')
    material = relationship('Storage')

class Section(Base):
    __tablename__ = 'section'
    
    id = Column(Integer, primary_key=True)
    section_name = Column(String(128), unique=True, nullable=False)
    products_they_create = Column(Text)
    inventory_details = Column(Text)
    product_development_status = Column(String(256))
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)
    
    # Relationship to products created by this section
    products = relationship('Product', back_populates='section')

class SectionInventory(Base):
    __tablename__ = 'section_inventory'
    
    id = Column(Integer, primary_key=True)
    section_name = Column(String(128), nullable=False)
    material_id = Column(Integer, ForeignKey('storage.id'))
    material_name = Column(String(256))
    specification = Column(String(256))
    current_stock = Column(Float, default=0.0)
    unit = Column(String(50))
    minimum_stock = Column(Float, default=0.0)  # Alert when stock goes below this
    maximum_stock = Column(Float, default=0.0)  # Maximum capacity for this material in section
    last_updated = Column(DateTime, default=datetime.now, onupdate=datetime.now)
    
    # Relationships
    material = relationship('Storage')
    transactions = relationship('SectionInventoryTransaction', back_populates='section_inventory', cascade='all, delete-orphan')

class SectionInventoryTransaction(Base):
    __tablename__ = 'section_inventory_transactions'
    
    id = Column(Integer, primary_key=True)
    section_inventory_id = Column(Integer, ForeignKey('section_inventory.id'))
    material_outward_id = Column(Integer, ForeignKey('material_outward.id'), nullable=True)
    transaction_type = Column(String(20))  # 'inward', 'outward', 'adjustment', 'consumption'
    quantity = Column(Float)
    previous_stock = Column(Float)
    new_stock = Column(Float)
    reference = Column(String(100))  # PO Number, Production Order, etc.
    notes = Column(Text)
    transaction_date = Column(DateTime, default=datetime.now)
    performed_by = Column(String(128))
    
    # Relationships
    section_inventory = relationship('SectionInventory', back_populates='transactions')
    material_outward = relationship('MaterialOutward')    