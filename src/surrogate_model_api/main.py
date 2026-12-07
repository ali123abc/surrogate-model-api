from fastapi import FastAPI

app = FastAPI(
    title="Surrogate Model API",
    description="Train, evaluate, and run inference with surrogate models.",
    version="0.1.0",
)


@app.get("/health", tags=["health"])
def health_check() -> dict[str, str]:
    return {"status": "ok"}
