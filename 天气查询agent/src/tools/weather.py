"""天气查询工具 — 获取全球城市实时天气。

数据源:
- 主源: Open-Meteo (免费，无 API Key，支持全球城市)
- 备源: wttr.in (Open-Meteo 不可用时自动切换)
"""

import json
import urllib.request
from urllib.parse import quote

import requests

from .base import BaseTool


# ── WMO Weather Code 映射 ──

WMO_CODES: dict[int, str] = {
    0: "晴天",
    1: "大部晴朗",
    2: "多云",
    3: "阴天",
    45: "雾",
    48: "雾凇",
    51: "小毛毛雨",
    53: "毛毛雨",
    55: "大毛毛雨",
    56: "冻毛毛雨",
    57: "冻毛毛雨",
    61: "小雨",
    63: "中雨",
    65: "大雨",
    66: "冻雨",
    67: "冻雨",
    71: "小雪",
    73: "中雪",
    75: "大雪",
    77: "雪粒",
    80: "阵雨",
    81: "中阵雨",
    82: "大阵雨",
    85: "小阵雪",
    86: "大阵雪",
    95: "雷暴",
    96: "雷暴伴小冰雹",
    99: "雷暴伴大冰雹",
}


class WeatherTool(BaseTool):
    """天气查询工具。"""

    GEOCODING_API = "https://geocoding-api.open-meteo.com/v1/search"
    WEATHER_API = "https://api.open-meteo.com/v1/forecast"

    @property
    def name(self) -> str:
        return "get_weather"

    @property
    def description(self) -> str:
        return (
            "查询指定城市的当前天气信息，包括温度、体感温度、湿度、风速、"
            "降水量和天气状况。支持全球城市，中英文名称均可。"
            "当用户询问某地天气时，必须先调用此工具获取实时数据，"
            "不要凭记忆回答天气信息。"
        )

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "city": {
                    "type": "string",
                    "description": "要查询的城市名称，例如：北京、Tokyo、New York、London",
                }
            },
            "required": ["city"],
        }

    def execute(self, params: dict) -> str:
        city = params.get("city", "").strip()
        if not city:
            return json.dumps({"error": "城市名不能为空"}, ensure_ascii=False)

        # 尝试主源 Open-Meteo
        try:
            result = self._query_open_meteo(city)
            return json.dumps(result, ensure_ascii=False)
        except Exception:
            pass

        # Fallback: wttr.in
        try:
            result = self._query_wttr(city)
            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": f"天气查询失败: {e}"}, ensure_ascii=False)

    # ── Open-Meteo ──────────────────────────────────────────────

    def _query_open_meteo(self, city: str) -> dict:
        """通过 Open-Meteo 查询天气。"""
        # Step 1: Geocoding
        geo = self._geocode(city)

        # Step 2: Weather forecast
        params = {
            "latitude": geo["lat"],
            "longitude": geo["lon"],
            "current": "temperature_2m,relative_humidity_2m,apparent_temperature,"
                       "weather_code,wind_speed_10m,precipitation",
            "timezone": geo.get("timezone", "auto"),
        }
        resp = requests.get(self.WEATHER_API, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        cur = data.get("current", {})

        return {
            "city": geo["name"],
            "country": geo.get("country", "未知"),
            "temperature_celsius": cur.get("temperature_2m"),
            "feels_like_celsius": cur.get("apparent_temperature"),
            "weather_description": WMO_CODES.get(cur.get("weather_code", -1), "未知"),
            "humidity_percent": cur.get("relative_humidity_2m"),
            "wind_speed_kmh": cur.get("wind_speed_10m"),
            "precipitation_mm": cur.get("precipitation", 0),
            "source": "Open-Meteo",
        }

    def _geocode(self, city: str) -> dict:
        """地理编码：城市名 → 经纬度。"""
        params = {"name": city, "count": 1, "language": "zh", "format": "json"}
        resp = requests.get(self.GEOCODING_API, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        results = data.get("results")
        if not results:
            raise ValueError(f"未找到城市: {city}")
        return results[0]

    # ── wttr.in Fallback ────────────────────────────────────────

    def _query_wttr(self, city: str) -> dict:
        """通过 wttr.in 查询天气（备用源）。"""
        encoded = quote(city, safe="")
        url = f"https://wttr.in/{encoded}?format=j1"

        with urllib.request.urlopen(url, timeout=15) as resp:
            data = json.load(resp)

        # .get() 默认值只在 key 不存时生效，空 list 仍需防空
        cur = (data.get("current_condition") or [{}])[0]
        desc_list = cur.get("weatherDesc") or []
        desc_en = (desc_list[0].get("value", "Unknown") if desc_list else "Unknown").strip()
        desc_zh = self._translate_desc(desc_en)

        return {
            "city": city,
            "country": "",
            "temperature_celsius": float(cur.get("temp_C", 0)),
            "feels_like_celsius": float(cur.get("FeelsLikeC", cur.get("temp_C", 0))),
            "weather_description": desc_zh,
            "humidity_percent": float(cur.get("humidity", 0)),
            "wind_speed_kmh": float(cur.get("windspeedKmph", 0)),
            "precipitation_mm": float(cur.get("precipMM", 0)),
            "source": "wttr.in (备用)",
        }

    def _translate_desc(self, desc_en: str) -> str:
        """简单英→中天气描述翻译。"""
        mapping = {
            "sunny": "晴天", "clear": "晴朗",
            "partly cloudy": "多云", "cloudy": "阴天", "overcast": "阴天",
            "mist": "薄雾", "fog": "雾", "freezing fog": "冻雾",
            "light drizzle": "小毛毛雨", "drizzle": "毛毛雨",
            "heavy drizzle": "大毛毛雨",
            "light rain": "小雨", "moderate rain": "中雨", "heavy rain": "大雨",
            "light snow": "小雪", "moderate snow": "中雪", "heavy snow": "大雪",
            "light rain shower": "小阵雨", "rain shower": "阵雨",
            "heavy rain shower": "大阵雨",
            "light sleet": "小雨夹雪", "sleet": "雨夹雪",
            "thunderstorm": "雷暴", "thunder": "雷暴",
            "hail": "冰雹",
        }
        low = desc_en.lower()
        return mapping.get(low, desc_en)
