from fastapi import FastAPI
from pydantic import BaseModel
from typing import Optional

from flood_data import (
    load_flood_zones,
    get_flood_summary,
    check_point_in_flood,
    get_flood_zones,
)


# путь к твоему шейпфайлу в папке data
FLOOD_SHP_PATH = "data/13042025_AKMOLA_Watershape.shp"


class PointRequest(BaseModel):
    lat: float
    lon: float


class AskRequest(BaseModel):
    question: str
    lat: Optional[float] = None
    lon: Optional[float] = None


app = FastAPI(title="Flood AI (simple)", version="0.1.0")


@app.on_event("startup")
def startup_event():
    """
    При старте приложения один раз загружаем шейпфайл.
    """
    load_flood_zones(FLOOD_SHP_PATH)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/flood/summary")
def flood_summary():
    """
    Сводка по зонам подтопления.
    """
    return get_flood_summary()


@app.post("/flood/check_point")
def flood_check_point(req: PointRequest):
    """
    Проверка: находится ли точка в зоне подтопления.
    """
    inside, attrs = check_point_in_flood(req.lat, req.lon)
    return {
        "inside": inside,
        "attributes": attrs,
    }


@app.post("/ask")
def ask(req: AskRequest):
    """
    Простейший "ИИ"-эндпоинт:
    - если есть lat/lon → отвечает, затоплено ли место
    - если нет → даёт общую сводку по подтоплению
    """
    q = req.question.lower()

    # если переданы координаты
    if req.lat is not None and req.lon is not None:
        inside, attrs = check_point_in_flood(req.lat, req.lon)
        if inside:
            txt = "Точка находится в зоне подтопления 2024 года."
            if attrs:
                txt += f" Атрибуты полигона: {attrs[0]}"
        else:
            txt = "Точка вне зоны подтопления 2024 года."

        return {
            "type": "point_check",
            "text_answer": txt,
            "inside": inside,
            "attributes": attrs,
        }

    # если координат нет — просто сводка
    summary = get_flood_summary()
    txt = (
        "По данным шейпфайла подтопления 2024 года:\n"
        f"- количество полигонов: {summary['polygons_count']}\n"
        f"- суммарная площадь: ≈ {summary['total_area_km2']} км²"
    )

    return {
        "type": "summary",
        "text_answer": txt,
        "summary": summary,
    }
@app.get("/flood/zones")
def flood_zones(max_polygons: int = 10):
    """
    Отдаёт списком зоны подтопления с вершинами полигона (lat/lon).
    Эти данные потом будет читать Unreal.
    """
    zones = get_flood_zones(max_polygons=max_polygons)
    return {"zones": zones}

