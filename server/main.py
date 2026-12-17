from fastapi import FastAPI

app = FastAPI(title="Project MSN LAN")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
