from fastapi import FastAPI

from backend.routes import chatbot, products, orders, cart
import os
import uvicorn
import logfire

# Initialize FastAPI app
app = FastAPI()


# Configure Logfire for Observability
logfire.configure(send_to_logfire='if-token-present')
logfire.instrument_fastapi(app)
logfire.instrument_pydantic()

# Create uploads folder for product images
UPLOAD_FOLDER = "uploads"
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)
    

# Include API route modules
app.include_router(products.router)
app.include_router(orders.router)
app.include_router(cart.router)
app.include_router(chatbot.router)

# Serve uploaded files statically
from fastapi.staticfiles import StaticFiles
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")


# Serve Frontend natively
app.mount("/", StaticFiles(directory="Frontend", html=True), name="frontend")

#main function to call service new
if __name__ == "__main__":
    print("⚙️ Starting backend server (FastAPI)...")
    uvicorn.run(app, host="0.0.0.0", port=8000)
