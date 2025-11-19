import geopandas as gpd
from shapely.geometry import Point

# Здесь будет храниться загруженный слой подтопления
_flood_gdf = None


def load_flood_zones(path: str):
    """
    Загружаем шейпфайл зон подтопления и переводим его в WGS84 (широта/долгота).
    """
    global _flood_gdf
    gdf = gpd.read_file(path)

    # Если система координат не WGS84 (EPSG:4326) — переведём
    if gdf.crs is not None and gdf.crs.to_epsg() != 4326:
        gdf = gdf.to_crs(epsg=4326)

    _flood_gdf = gdf
    print(f"Загружено {len(gdf)} полигонов зон подтопления. CRS: {gdf.crs}")


def _ensure_loaded():
    """
    Внутренняя проверка: загружен ли слой.
    """
    if _flood_gdf is None:
        raise RuntimeError("Слой подтопления ещё не загружен. Сначала вызовите load_flood_zones().")


def get_flood_summary():
    """
    Сводка: количество полигонов и суммарная площадь в км².
    """
    _ensure_loaded()
    gdf = _flood_gdf

    # Для площади переведём во что-то метрическое (Web Mercator)
    gdf_m = gdf.to_crs(epsg=3857)
    total_area_m2 = gdf_m.geometry.area.sum()
    total_area_km2 = total_area_m2 / 1_000_000.0

    return {
        "polygons_count": int(len(gdf)),
        "total_area_km2": round(float(total_area_km2), 3),
        "crs": str(gdf.crs)
    }


def check_point_in_flood(lat: float, lon: float):
    """
    Проверка: попадает ли точка (lat, lon) в зону подтопления.

    Возвращает:
      inside: bool
      attrs_list: список словарей с атрибутами полигонов, куда точка попала.
    """
    _ensure_loaded()

    # Важно: Point(x=lon, y=lat)
    pt = Point(lon, lat)

    matches = _flood_gdf[_flood_gdf.geometry.contains(pt)]

    if matches.empty:
        return False, []

    attrs_list = []
    for _, row in matches.iterrows():
        # убираем geometry, оставляем атрибуты
        attrs = row.drop(labels="geometry").to_dict()
        attrs_list.append(attrs)

    return True, attrs_list
def get_flood_zones(max_polygons: int = 10):
    """
    Возвращает список зон подтопления в удобном виде:
    [
      {
        "id": <индекс>,
        "attributes": {...},
        "points": [
          {"lat": ..., "lon": ...},
          ...
        ]
      },
      ...
    ]

    max_polygons - максимум полигонов для отдачи (чтобы не перегружать UE).
    """
    _ensure_loaded()

    zones = []
    gdf = _flood_gdf

    # Берём только первые max_polygons полигонов
    for idx, row in gdf.head(max_polygons).iterrows():
        geom = row.geometry
        if geom is None or geom.is_empty:
            continue

        # Если MultiPolygon — берём первый полигон
        if geom.geom_type == "MultiPolygon":
            poly = list(geom.geoms)[0]
        elif geom.geom_type == "Polygon":
            poly = geom
        else:
            # Линии и точки пропускаем
            continue

        exterior = poly.exterior
        # coords: (x, y) = (lon, lat)
        points = [
            {"lat": float(y), "lon": float(x)}
            for (x, y) in exterior.coords
        ]

        attrs = row.drop(labels="geometry").to_dict()

        zones.append({
            "id": int(idx),
            "attributes": attrs,
            "points": points,
        })

    return zones
