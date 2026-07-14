from fastapi import FastAPI, Depends, HTTPException, status
from pydantic import BaseModel, Field
from typing import List, Optional
from sqlalchemy import create_engine, Column, Integer, String, Float, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session, relationship

# 1. DATABASE SETUP
SQLALCHEMY_DATABASE_URL = "sqlite:///./sandwich_maker.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# 2. DATABASE MODELS
class Sandwich(Base):
    __tablename__ = "sandwiches"
    id = Column(Integer, primary_key=True, index=True)
    sandwich_name = Column(String, unique=True, index=True, nullable=False)
    price = Column(Float, nullable=False)
    recipes = relationship("Recipe", back_populates="sandwich", cascade="all, delete-orphan")

class Resource(Base):
    __tablename__ = "resources"
    id = Column(Integer, primary_key=True, index=True)
    item_name = Column(String, unique=True, index=True, nullable=False)
    amount = Column(Integer, default=0)

class Recipe(Base):
    __tablename__ = "recipes"
    id = Column(Integer, primary_key=True, index=True)
    sandwich_id = Column(Integer, ForeignKey("sandwiches.id", ondelete="CASCADE"), nullable=False)
    resource_id = Column(Integer, ForeignKey("resources.id", ondelete="CASCADE"), nullable=False)
    amount_required = Column(Integer, nullable=False)
    sandwich = relationship("Sandwich", back_populates="recipes")

class OrderDetail(Base):
    __tablename__ = "order_details"
    id = Column(Integer, primary_key=True, index=True)
    sandwich_id = Column(Integer, ForeignKey("sandwiches.id"), nullable=False)
    customer_name = Column(String, nullable=False)
    quantity = Column(Integer, nullable=False)

# Auto-create tables on startup
Base.metadata.create_all(bind=engine)

# 3. PYDANTIC SCHEMAS
class SandwichCreate(BaseModel):
    sandwich_name: str
    price: float
class SandwichResponse(SandwichCreate):
    id: int
    class Config: from_attributes = True

class ResourceCreate(BaseModel):
    item_name: str
    amount: int
class ResourceResponse(ResourceCreate):
    id: int
    class Config: from_attributes = True

class RecipeCreate(BaseModel):
    sandwich_id: int
    resource_id: int
    amount_required: int
class RecipeResponse(RecipeCreate):
    id: int
    class Config: from_attributes = True

class OrderDetailCreate(BaseModel):
    sandwich_id: int
    customer_name: str
    quantity: int
class OrderDetailResponse(OrderDetailCreate):
    id: int
    class Config: from_attributes = True

# 4. FASTAPI APP & ENDPOINTS
app = FastAPI(title="Sandwich Maker Machine Program")

# --- SANDWICHES ---
@app.post("/sandwiches/", response_model=SandwichResponse, status_code=201, tags=["Sandwiches"])
def create_sandwich(obj: SandwichCreate, db: Session = Depends(get_db)):
    db_obj = Sandwich(**obj.model_dump())
    db.add(db_obj); db.commit(); db.refresh(db_obj)
    return db_obj

@app.get("/sandwiches/", response_model=List[SandwichResponse], tags=["Sandwiches"])
def read_sandwiches(db: Session = Depends(get_db)):
    return db.query(Sandwich).all()

@app.get("/sandwiches/{id}", response_model=SandwichResponse, tags=["Sandwiches"])
def read_sandwich(id: int, db: Session = Depends(get_db)):
    res = db.query(Sandwich).filter(Sandwich.id == id).first()
    if not res: raise HTTPException(status_code=404, detail="Sandwich record not found")
    return res

@app.put("/sandwiches/{id}", response_model=SandwichResponse, tags=["Sandwiches"])
def update_sandwich(id: int, obj: SandwichCreate, db: Session = Depends(get_db)):
    res = db.query(Sandwich).filter(Sandwich.id == id).first()
    if not res: raise HTTPException(status_code=404, detail="Sandwich record not found")
    res.sandwich_name, res.price = obj.sandwich_name, obj.price
    db.commit(); db.refresh(res)
    return res

@app.delete("/sandwiches/{id}", status_code=204, tags=["Sandwiches"])
def delete_sandwich(id: int, db: Session = Depends(get_db)):
    res = db.query(Sandwich).filter(Sandwich.id == id).first()
    if not res: raise HTTPException(status_code=404, detail="Sandwich record not found")
    db.delete(res); db.commit()

# --- RESOURCES ---
@app.post("/resources/", response_model=ResourceResponse, status_code=201, tags=["Resources"])
def create_resource(obj: ResourceCreate, db: Session = Depends(get_db)):
    db_obj = Resource(**obj.model_dump())
    db.add(db_obj); db.commit(); db.refresh(db_obj)
    return db_obj

@app.get("/resources/", response_model=List[ResourceResponse], tags=["Resources"])
def read_resources(db: Session = Depends(get_db)):
    return db.query(Resource).all()

@app.get("/resources/{id}", response_model=ResourceResponse, tags=["Resources"])
def read_resource(id: int, db: Session = Depends(get_db)):
    res = db.query(Resource).filter(Resource.id == id).first()
    if not res: raise HTTPException(status_code=404, detail="Resource item not found")
    return res

@app.put("/resources/{id}", response_model=ResourceResponse, tags=["Resources"])
def update_resource(id: int, obj: ResourceCreate, db: Session = Depends(get_db)):
    res = db.query(Resource).filter(Resource.id == id).first()
    if not res: raise HTTPException(status_code=404, detail="Resource item not found")
    res.item_name, res.amount = obj.item_name, obj.amount
    db.commit(); db.refresh(res)
    return res

@app.delete("/resources/{id}", status_code=204, tags=["Resources"])
def delete_resource(id: int, db: Session = Depends(get_db)):
    res = db.query(Resource).filter(Resource.id == id).first()
    if not res: raise HTTPException(status_code=404, detail="Resource item not found")
    db.delete(res); db.commit()

# --- RECIPES ---
@app.post("/recipes/", response_model=RecipeResponse, status_code=201, tags=["Recipes"])
def create_recipe(obj: RecipeCreate, db: Session = Depends(get_db)):
    # Validate foreign keys exist
    if not db.query(Sandwich).filter(Sandwich.id == obj.sandwich_id).first() or \
       not db.query(Resource).filter(Resource.id == obj.resource_id).first():
        raise HTTPException(status_code=400, detail="Invalid sandwich_id or resource_id referenced")
    db_obj = Recipe(**obj.model_dump())
    db.add(db_obj); db.commit(); db.refresh(db_obj)
    return db_obj

@app.get("/recipes/", response_model=List[RecipeResponse], tags=["Recipes"])
def read_recipes(db: Session = Depends(get_db)):
    return db.query(Recipe).all()

@app.get("/recipes/{id}", response_model=RecipeResponse, tags=["Recipes"])
def read_recipe(id: int, db: Session = Depends(get_db)):
    res = db.query(Recipe).filter(Recipe.id == id).first()
    if not res: raise HTTPException(status_code=404, detail="Recipe combination not found")
    return res

@app.put("/recipes/{id}", response_model=RecipeResponse, tags=["Recipes"])
def update_recipe(id: int, obj: RecipeCreate, db: Session = Depends(get_db)):
    res = db.query(Recipe).filter(Recipe.id == id).first()
    if not res: raise HTTPException(status_code=404, detail="Recipe combination not found")
    res.sandwich_id, res.resource_id, res.amount_required = obj.sandwich_id, obj.resource_id, obj.amount_required
    db.commit(); db.refresh(res)
    return res

@app.delete("/recipes/{id}", status_code=204, tags=["Recipes"])
def delete_recipe(id: int, db: Session = Depends(get_db)):
    res = db.query(Recipe).filter(Recipe.id == id).first()
    if not res: raise HTTPException(status_code=404, detail="Recipe combination not found")
    db.delete(res); db.commit()

# --- ORDER DETAILS ---
@app.post("/orders/", response_model=OrderDetailResponse, status_code=201, tags=["Order Details"])
def create_order(obj: OrderDetailCreate, db: Session = Depends(get_db)):
    if not db.query(Sandwich).filter(Sandwich.id == obj.sandwich_id).first():
        raise HTTPException(status_code=400, detail="Sandwich targeted does not exist")
    db_obj = OrderDetail(**obj.model_dump())
    db.add(db_obj); db.commit(); db.refresh(db_obj)
    return db_obj

@app.get("/orders/", response_model=List[OrderDetailResponse], tags=["Order Details"])
def read_orders(db: Session = Depends(get_db)):
    return db.query(OrderDetail).all()

@app.get("/orders/{id}", response_model=OrderDetailResponse, tags=["Order Details"])
def read_order(id: int, db: Session = Depends(get_db)):
    res = db.query(OrderDetail).filter(OrderDetail.id == id).first()
    if not res: raise HTTPException(status_code=404, detail="Order details not found")
    return res

@app.put("/orders/{id}", response_model=OrderDetailResponse, tags=["Order Details"])
def update_order(id: int, obj: OrderDetailCreate, db: Session = Depends(get_db)):
    res = db.query(OrderDetail).filter(OrderDetail.id == id).first()
    if not res: raise HTTPException(status_code=404, detail="Order details not found")
    res.sandwich_id, res.customer_name, res.quantity = obj.sandwich_id, obj.customer_name, obj.quantity
    db.commit(); db.refresh(res)
    return res

@app.delete("/orders/{id}", status_code=204, tags=["Order Details"])
def delete_order(id: int, db: Session = Depends(get_db)):
    res = db.query(OrderDetail).filter(OrderDetail.id == id).first()
    if not res: raise HTTPException(status_code=404, detail="Order details not found")
    db.delete(res); db.commit()