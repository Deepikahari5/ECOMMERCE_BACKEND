# ECOMPRO – Enterprise E-Commerce Order Management System

## Overview

ECOMPRO is a scalable backend application built using FastAPI and MySQL. The system manages customers, vendors, products, inventory, carts, orders, payments, shipping, returns, reviews, and role-based access control (RBAC).

## Tech Stack

* FastAPI
* MySQL
* SQLAlchemy ORM
* Pydantic
* JWT Authentication
* bcrypt Password Hashing
* Alembic Migrations

## Features

### Authentication

* User Registration
* User Login
* JWT Token Authentication
* Role-Based Access Control (RBAC)

### User Management

* Super Admin
* Admin
* Vendor
* Customer

### Product Management

* Create Products
* Update Products
* Delete Products
* Product Categories

### Inventory Management

* Stock Tracking
* Inventory Updates

### Cart Management

* Add to Cart
* Update Cart
* Remove from Cart

### Order Management

* Create Orders
* Order Status Tracking
* Order History

### Payment Management

* Payment Processing
* Payment Status Tracking

### Shipping Management

* Shipment Tracking

### Returns & Reviews

* Product Returns
* Product Reviews

## Installation

```bash
git clone <repository_url>
cd ECOMMERCE_BACKEND

python -m venv venv
venv\Scripts\activate

pip install -r requirements.txt
```

## Database Configuration

Update the `.env` file:

```env
DATABASE_URL=mysql+pymysql://username:password@localhost/ecommerce_db
SECRET_KEY=your_secret_key
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
```

## Run the Application

```bash
uvicorn app.main:app --reload
```

## API Documentation

Swagger UI:

http://127.0.0.1:8000/docs

ReDoc:

http://127.0.0.1:8000/redoc



## Author

Deepika H
