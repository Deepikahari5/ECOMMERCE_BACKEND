from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from app.database import Base, engine
from app.routers import (
    auth, vendor, products, cart,
    category, order, payments,
    inventory, review, wishlist,
    analytics, search, audit_log, role
)
from app.models import (
    user, role as role_model,
    vendor as vendor_model,
    category as category_model,
    products as product_model,
    cart as cart_model,
    order as order_model,
    payments as payment_model,
    inventory as inventory_model,
    review as review_model,
    wishlist as wishlist_model,
    audit_log as audit_log_model,
    password_reset
)

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Multi Vendor E-Commerce API")

# Global Exception Handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"detail": f"Internal server error: {str(exc)}"}
    )

app.include_router(auth.router)
app.include_router(role.router)
app.include_router(vendor.router)
app.include_router(category.router)
app.include_router(products.router)
app.include_router(cart.router)
app.include_router(order.router)
app.include_router(payments.router)
app.include_router(inventory.router)
app.include_router(review.router)
app.include_router(wishlist.router)
app.include_router(analytics.router)
app.include_router(search.router)
app.include_router(audit_log.router)