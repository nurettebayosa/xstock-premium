from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse

from xprem.page import PAGE
from xprem.sources import history, snapshot

app = FastAPI(title="xStock Premium")


@app.get("/", response_class=HTMLResponse)
async def home():
    return PAGE


@app.get("/api/premiums")
async def premiums():
    return JSONResponse(await snapshot(), headers={"Cache-Control": "public, max-age=15"})


@app.get("/api/history/{symbol}")
async def hist(symbol: str):
    data = await history(symbol)
    return JSONResponse(data, status_code=404 if "error" in data else 200,
                        headers={"Cache-Control": "public, max-age=120"})
