from fastapi import FastAPI

app = FastAPI(
    title="TrafikAPI",
    description="REST API Web Service",
    version="1.0.0"
)


@app.get("/")
async def root() -> dict[str, str]:
    """Root endpoint returning a welcome message."""
    return {"message": "Welcome to TrafikAPI"}


@app.get("/health")
async def health_check() -> dict[str, str]:
    """Health check endpoint."""
    return {"status": "healthy"}
