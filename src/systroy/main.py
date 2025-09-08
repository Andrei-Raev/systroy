from pathlib import Path
from fastapi import FastAPI, File, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
import time

from system.logs import systroy_logger
from system.config import settings
from systroy.schemas import SimulationParams, SimulationResult
from systroy.simulate import simulate

app = FastAPI(title=settings.project.name, description=settings.project.description)

# cors
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# API сначала
@app.post("/simulate")
async def simulate_wrapper(params: SimulationParams) -> SimulationResult:
    systroy_logger.info(f"Simulating with params: {params.model_dump_json()}")
    _simulation_start_time = time.time()
    res = await simulate(params)
    _simulation_end_time = time.time()
    systroy_logger.info(f"Simulation time: {_simulation_end_time - _simulation_start_time}")
    res.simulation_time = _simulation_end_time - _simulation_start_time
    return res

@app.get("/simulation-source")
async def simulation_source():
    return FileResponse(settings.paths.project_dir / "src" / "systroy" / "simulate.py")

@app.get("/simulation-algorithm")
async def simulation_algorithm():
    return FileResponse(settings.paths.project_dir / "docs" / "ALGORITHM.md")

# корневая страница
@app.get("/")
async def index():
    index_file = settings.paths.static_dir / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    return {"message": "ok"}


# статика на корень — монтируем ПОСЛЕ маршрутов API
app.mount(
    "/", StaticFiles(directory=settings.paths.static_dir, html=True), name="static"
)


def main():
    import uvicorn

    uvicorn.run("systroy.main:app", host="0.0.0.0", port=8220, reload=settings.debug)


if __name__ == "__main__":
    main()
