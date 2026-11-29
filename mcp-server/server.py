#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MCP-сервер «Трекер задач» — День 17 учебного курса AI Advent Challenge
(проект aitest, конфигурация 1С).

Свой MCP-сервер вокруг публичного API JSONPlaceholder
(https://jsonplaceholder.typicode.com) — тестового REST API, имитирующего
сервис управления задачами (ресурсы /todos и /users). Ключ не требуется.

Реализован минимальный протокол MCP (спецификация 2025-06-18) по транспорту
Streamable HTTP — ровно в объёме, который использует клиент 1С (общий модуль
KimiMCPSервер, День 16):

  * POST /mcp — JSON-RPC 2.0: initialize, notifications/initialized, ping,
    tools/list, tools/call; ответ — один документ application/json
    (SSE-поток сервер не использует — спецификация это допускает);
  * сессия назначается заголовком Mcp-Session-Id в ответе на initialize
    и проверяется на последующих запросах (без неё — 400, неизвестная — 404);
  * уведомления (JSON-RPC без id) — 202 Accepted без тела;
  * DELETE /mcp — закрытие сессии (идемпотентно, 200);
  * GET /mcp — 405 (серверный SSE-канал не поддерживается).

Инструменты (регистрация — tools/list, входные параметры — JSON Schema,
результат — content с частью типа text):

  * tasks_find — поиск задач трекера: фильтры по владельцу, признаку
    выполнения, подстроке заголовка, лимиту выдачи;
  * tasks_get — карточка задачи по номеру с данными владельца (обогащение
    вторым запросом к /users).

День 18 (планировщик и фоновые задачи) добавляет инструменты сбора телеметрии,
которые регламентные задания 1С дёргают по расписанию (общий модуль
KimiПланировщикСервер вызывает их напрямую через клиент MCP, без модели):

  * weather_collect — инструмент получения данных: текущая погода из
    публичного API Open-Meteo (https://open-meteo.com, без ключа); возвращает
    чистый JSON с метриками — он же является payload для сохранения;
  * metrics_store — инструмент сохранения: валидирует payload и пишет запись
    в накопитель SQLite (файл data/telemetry.db рядом с server.py, stdlib
    sqlite3); данные переживают перезапуск сервера;
  * metrics_read — инструмент чтения накопленного за период: агрегаты
    (count/avg/min/max) по всем записям периода + список замеров.

День 19 (композиция MCP-инструментов) добавляет пайплайн из трёх инструментов,
который агент 1С выполняет цепочкой через function calling (модель сама
передаёт результат каждого шага следующему):

  * search — инструмент получения данных: поиск постов блога в JSONPlaceholder
    (/posts) по подстроке; возвращает чистый JSON {query, count, items} — его
    строкой передают в summarize как есть;
  * summarize — инструмент обработки: извлекательная суммаризация кодом
    сервера (частотный анализ слов, топ-N предложений); пустой вход — ошибка
    (кодовая защита от обработки пустых данных), параметр simulate_error —
    учебная поломка шага;
  * saveToFile — инструмент сохранения: пишет текст в файл в папке output/
    рядом с сервером; пустой content — ошибка; возвращает {file, bytes, path}.

Запуск (Python 3.10+, сторонних зависимостей нет):

  python server.py [--host 127.0.0.1] [--port 8000]

Адрес для подключения из 1С (константа «Адрес MCP-сервера»):
  http://localhost:8000/mcp
"""

import argparse
import json
import logging
import os
import re
import sqlite3
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PROTOCOL_VERSION = "2025-06-18"
SERVER_INFO = {"name": "tasks-mcp-jsonplaceholder", "version": "1.2.0"}

API_BASE = "https://jsonplaceholder.typicode.com"
API_TIMEOUT = 30  # секунд на один вызов внешнего API

# День 18: телеметрия планировщика — источник данных и файл накопителя.
OPEN_METEO_BASE = "https://api.open-meteo.com/v1/forecast"
DEFAULT_LATITUDE = 55.75    # Москва
DEFAULT_LONGITUDE = 37.62
DB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
DB_PATH = os.path.join(DB_DIR, "telemetry.db")

# День 19: пайплайн search → summarize → saveToFile — папка результатов.
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")

# Стоп-слова английского для извлекательной суммаризации (посты JSONPlaceholder
# на английском): служебные слова не участвуют в скоринге предложений.
STOP_WORDS = set(
    "the a an and or but if then else when at by for with about into through "
    "during before after above below to from up down in out on off over under "
    "again further once here there all any both each few more most other some "
    "such no nor not only own same so than too very can will just should now "
    "i me my we our you your he him his she her it its they them their this "
    "that these those am is are was were be been being have has had having do "
    "does did doing would could as of".split()
)

# Имя файла для saveToFile: без пути и обходов каталога (учебный сервер не
# должен писать за пределы своей папки output/).
FILENAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")

# Реестр инструментов сервера: имя, описание и JSON Schema входных параметров —
# именно этот блок отдаётся клиенту методом tools/list и дальше почти 1:1
# уходит в параметр tools запроса к модели (function calling).
TOOLS = [
    {
        "name": "tasks_find",
        "description": (
            "Поиск задач в учебном трекере задач (JSONPlaceholder /todos). "
            "Возвращает список задач: номер, заголовок, признак выполнения "
            "и номер владельца. Фильтры комбинируются (И)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "user_id": {
                    "type": "integer",
                    "description": "Номер владельца задач (userId), например 3. Если не задан — задачи всех владельцев.",
                },
                "completed": {
                    "type": "boolean",
                    "description": "Фильтр по выполнению: true — только выполненные, false — только невыполненные. Если не задан — все.",
                },
                "title_contains": {
                    "type": "string",
                    "description": "Подстрока заголовка задачи (регистронезависимо).",
                },
                "limit": {
                    "type": "integer",
                    "description": "Максимум задач в ответе (1-50, по умолчанию 10).",
                    "default": 10,
                    "minimum": 1,
                    "maximum": 50,
                },
            },
        },
    },
    {
        "name": "tasks_get",
        "description": (
            "Карточка одной задачи трекера по её номеру: заголовок, статус "
            "и владелец (имя, email, компания) из справочника пользователей."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_id": {
                    "type": "integer",
                    "description": "Номер задачи (id), например 17.",
                },
            },
            "required": ["task_id"],
        },
    },
    {
        "name": "weather_collect",
        "description": (
            "Инструмент получения данных (День 18): текущая погода из API "
            "Open-Meteo — температура, влажность, скорость ветра, код погоды. "
            "Возвращает чистый JSON замера; его строкой передавайте в "
            "metrics_store для сохранения в накопитель."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "latitude": {
                    "type": "number",
                    "description": "Широта точки замера (по умолчанию 55.75 — Москва).",
                    "default": DEFAULT_LATITUDE,
                },
                "longitude": {
                    "type": "number",
                    "description": "Долгота точки замера (по умолчанию 37.62 — Москва).",
                    "default": DEFAULT_LONGITUDE,
                },
            },
        },
    },
    {
        "name": "metrics_store",
        "description": (
            "Инструмент сохранения (День 18): записывает замер телеметрии "
            "(JSON-строка из weather_collect) в накопитель SQLite. Данные "
            "накапливаются между запусками и переживают перезапуск сервера. "
            "Возвращает номер записи и общее число записей в накопителе."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "payload": {
                    "type": "string",
                    "description": (
                        "JSON-строка замера с полями collected_at, "
                        "temperature_c, humidity_pct, wind_speed_kmh, "
                        "weather_code (как возвращает weather_collect)."
                    ),
                },
            },
            "required": ["payload"],
        },
    },
    {
        "name": "metrics_read",
        "description": (
            "Инструмент чтения накопленного (День 18): возвращает агрегаты "
            "всех замеров за период (число замеров, средняя/минимальная/"
            "максимальная температура, средний ветер) и список замеров. "
            "Используется для отчёта по расписанию — читает ВСЕ запуски "
            "периода, а не последний."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "minutes": {
                    "type": "integer",
                    "description": "Глубина периода в минутах от текущего момента (по умолчанию 60).",
                    "default": 60,
                    "minimum": 1,
                },
                "limit": {
                    "type": "integer",
                    "description": "Максимум замеров в списке ответа (1-200, по умолчанию 50); агрегаты считаются по всем.",
                    "default": 50,
                    "minimum": 1,
                    "maximum": 200,
                },
            },
        },
    },
    {
        "name": "metrics_clear",
        "description": (
            "Очистка накопителя (День 18, доработка приёмки): удаляет ВСЕ "
            "замеры из накопителя SQLite. Возвращает число удалённых записей. "
            "Действие необратимо — вызывать по явной команде пользователя."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "search",
        "description": (
            "Инструмент получения данных (День 19, шаг 1 пайплайна): поиск "
            "постов блога в JSONPlaceholder (/posts) по подстроке в заголовке "
            "или тексте. Возвращает чистый JSON {query, count, items:[{id, "
            "title, body}]} — его строкой передавайте в summarize как "
            "items_json. Если count = 0 (ничего не найдено), шаги summarize "
            "и saveToFile вызывать не нужно."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Подстрока поиска в заголовке и тексте поста (регистронезависимо), например molestiae.",
                },
                "user_id": {
                    "type": "integer",
                    "description": "Номер автора (userId); если не задан — посты всех авторов.",
                },
                "limit": {
                    "type": "integer",
                    "description": "Максимум постов в items (1-20, по умолчанию 5); count всегда полный.",
                    "default": 5,
                    "minimum": 1,
                    "maximum": 20,
                },
            },
            "required": ["query"],
        },
    },
    {
        "name": "summarize",
        "description": (
            "Инструмент обработки (День 19, шаг 2 пайплайна): строит выдержку "
            "из постов, найденных search (извлекательная суммаризация кодом "
            "сервера: частотный анализ слов, топ-N предложений в исходном "
            "порядке). Принимает items_json — JSON-строку результата search "
            "как есть. Пустой вход (items = []) — ошибка: не вызывайте этот "
            "инструмент на пустых данных. Возвращает JSON {summary, "
            "sentences_used, source_items}."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "items_json": {
                    "type": "string",
                    "description": "JSON-строка результата search как есть (объект с полем items).",
                },
                "max_sentences": {
                    "type": "integer",
                    "description": "Сколько предложений включить в выдержку (1-10, по умолчанию 4).",
                    "default": 4,
                    "minimum": 1,
                    "maximum": 10,
                },
                "simulate_error": {
                    "type": "boolean",
                    "description": (
                        "Учебная поломка (День 19): true — инструмент возвращает "
                        "ошибку, не выполняя обработку. Выставляйте только когда "
                        "пользователь явно просит смоделировать сбой шага."
                    ),
                    "default": False,
                },
            },
            "required": ["items_json"],
        },
    },
    {
        "name": "saveToFile",
        "description": (
            "Инструмент сохранения (День 19, шаг 3 пайплайна): сохраняет текст "
            "(например, выдержку из summarize) в файл в папке output/ рядом с "
            "сервером. Возвращает JSON {file, bytes, path}. Пустой content — "
            "ошибка: сохранять нечего, не вызывайте этот инструмент на пустых "
            "данных."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "filename": {
                    "type": "string",
                    "description": "Имя файла без пути (латиница, цифры, '.', '_', '-'), например pipeline_summary.txt.",
                },
                "content": {
                    "type": "string",
                    "description": "Текст для сохранения (непустой).",
                },
            },
            "required": ["filename", "content"],
        },
    },
]


class ToolError(Exception):
    """Ожидаемая ошибка выполнения инструмента — уходит клиенту как isError: true."""


# Активные идентификаторы сессий (назначаются на initialize, снимаются DELETE).
SESSIONS = set()


def api_get(path):
    """GET к JSONPlaceholder с разбором JSON; HTTP-ошибки всплывают вызывающему."""
    request = urllib.request.Request(
        API_BASE + path,
        headers={"Accept": "application/json", "User-Agent": "tasks-mcp-server/1.0"},
    )
    with urllib.request.urlopen(request, timeout=API_TIMEOUT) as response:
        return json.loads(response.read().decode("utf-8"))


def tool_tasks_find(arguments):
    """Инструмент tasks_find: фильтрация /todos по параметрам вызова."""
    todos = api_get("/todos")

    user_id = arguments.get("user_id")
    completed = arguments.get("completed")
    needle = (arguments.get("title_contains") or "").lower()
    try:
        limit = int(arguments.get("limit") or 10)
    except (TypeError, ValueError):
        raise ToolError("параметр limit должен быть целым числом")
    limit = max(1, min(50, limit))

    found = [
        todo for todo in todos
        if (user_id is None or todo.get("userId") == user_id)
        and (completed is None or bool(todo.get("completed")) == completed)
        and (not needle or needle in todo.get("title", "").lower())
    ]

    shown = found[:limit]
    lines = ["Найдено задач: %d. Показаны первые %d:" % (len(found), len(shown))]
    for todo in shown:
        mark = "x" if todo.get("completed") else " "
        lines.append("#%s [%s] %s (владелец: userId %s)"
                     % (todo["id"], mark, todo["title"], todo["userId"]))
    if len(found) > len(shown):
        lines.append("…и ещё %d. Уточните фильтры или увеличьте limit."
                     % (len(found) - len(shown)))
    return "\n".join(lines)


def tool_tasks_get(arguments):
    """Инструмент tasks_get: задача /todos/{id} + владелец /users/{userId}."""
    task_id = arguments.get("task_id")
    if not isinstance(task_id, int) or isinstance(task_id, bool):
        raise ToolError("параметр task_id обязателен и должен быть целым числом")

    try:
        todo = api_get("/todos/%d" % task_id)
    except urllib.error.HTTPError as error:
        if error.code == 404:
            raise ToolError("задача с номером %d не найдена" % task_id)
        raise

    owner = api_get("/users/%d" % todo["userId"])
    status = "выполнена" if todo.get("completed") else "в работе"
    return (
        "Задача #%d: %s\n"
        "Статус: %s\n"
        "Владелец: %s (@%s), email %s\n"
        "Компания: %s"
        % (todo["id"], todo["title"], status,
           owner["name"], owner["username"], owner["email"],
           owner["company"]["name"])
    )


# --- День 18: телеметрия планировщика (получение → сохранение → чтение) ---

def http_get_json(url):
    """GET с разбором JSON; сетевые ошибки всплывают вызывающему (urllib
    подхватывает системные настройки прокси Windows — урок Дня 17)."""
    request = urllib.request.Request(
        url,
        headers={"Accept": "application/json", "User-Agent": "tasks-mcp-server/1.1"},
    )
    with urllib.request.urlopen(request, timeout=API_TIMEOUT) as response:
        return json.loads(response.read().decode("utf-8"))


def db_connect():
    """Открывает накопитель SQLite (файл data/telemetry.db), создавая его
    при первом обращении. Файл персистентен: данные накапливаются между
    запусками планировщика и переживают перезапуск сервера."""
    os.makedirs(DB_DIR, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.execute(
        "CREATE TABLE IF NOT EXISTS samples ("
        " id INTEGER PRIMARY KEY AUTOINCREMENT,"
        " collected_at TEXT NOT NULL,"
        " temperature_c REAL,"
        " humidity_pct REAL,"
        " wind_speed_kmh REAL,"
        " weather_code INTEGER,"
        " payload TEXT NOT NULL)"
    )
    return connection


def tool_weather_collect(arguments):
    """Инструмент weather_collect: текущая погода Open-Meteo чистым JSON.

    Возвращаемая строка — одновременно payload для metrics_store: планировщик
    передаёт её без разбора (получение и сохранение — разные инструменты,
    как предписывает задание дня).
    """
    try:
        latitude = float(arguments.get("latitude") or DEFAULT_LATITUDE)
        longitude = float(arguments.get("longitude") or DEFAULT_LONGITUDE)
    except (TypeError, ValueError):
        raise ToolError("latitude/longitude должны быть числами")

    url = ("%s?latitude=%s&longitude=%s"
           "&current=temperature_2m,relative_humidity_2m,wind_speed_10m,weather_code"
           "&timezone=Europe%%2FMoscow" % (OPEN_METEO_BASE, latitude, longitude))
    data = http_get_json(url)
    current = data.get("current") or {}

    sample = {
        "collected_at": datetime.now().isoformat(timespec="seconds"),
        "latitude": latitude,
        "longitude": longitude,
        "temperature_c": current.get("temperature_2m"),
        "humidity_pct": current.get("relative_humidity_2m"),
        "wind_speed_kmh": current.get("wind_speed_10m"),
        "weather_code": current.get("weather_code"),
    }
    return json.dumps(sample, ensure_ascii=False)


def tool_metrics_store(arguments):
    """Инструмент metrics_store: валидация payload и запись в накопитель."""
    payload = arguments.get("payload")
    if not isinstance(payload, str) or not payload.strip():
        raise ToolError("параметр payload обязателен (JSON-строка замера)")
    try:
        sample = json.loads(payload)
    except ValueError:
        raise ToolError("payload — не JSON; передайте строку из weather_collect как есть")
    if not isinstance(sample, dict) or "collected_at" not in sample:
        raise ToolError("в payload нет поля collected_at — это не замер weather_collect")

    with db_connect() as connection:
        cursor = connection.execute(
            "INSERT INTO samples (collected_at, temperature_c, humidity_pct,"
            " wind_speed_kmh, weather_code, payload) VALUES (?, ?, ?, ?, ?, ?)",
            (str(sample.get("collected_at")),
             sample.get("temperature_c"), sample.get("humidity_pct"),
             sample.get("wind_speed_kmh"), sample.get("weather_code"),
             payload),
        )
        sample_id = cursor.lastrowid
        total = connection.execute("SELECT COUNT(*) FROM samples").fetchone()[0]

    logging.info("замер #%d сохранён (всего %d)", sample_id, total)
    return ("Замер #%d сохранён в накопитель (%s): температура %s °C, влажность %s %%, "
            "ветер %s км/ч. Всего записей в накопителе: %d."
            % (sample_id, sample.get("collected_at"),
               sample.get("temperature_c"), sample.get("humidity_pct"),
               sample.get("wind_speed_kmh"), total))


def tool_metrics_read(arguments):
    """Инструмент metrics_read: агрегаты всех замеров периода + список замеров."""
    try:
        minutes = int(arguments.get("minutes") or 60)
        limit = int(arguments.get("limit") or 50)
    except (TypeError, ValueError):
        raise ToolError("minutes/limit должны быть целыми числами")
    minutes = max(1, minutes)
    limit = max(1, min(200, limit))

    since = (datetime.now() - timedelta(minutes=minutes)).isoformat(timespec="seconds")
    with db_connect() as connection:
        totals = connection.execute(
            "SELECT COUNT(*), AVG(temperature_c), MIN(temperature_c),"
            " MAX(temperature_c), AVG(wind_speed_kmh), AVG(humidity_pct)"
            " FROM samples WHERE collected_at >= ?", (since,),
        ).fetchone()
        rows = connection.execute(
            "SELECT id, collected_at, temperature_c, humidity_pct, wind_speed_kmh"
            " FROM samples WHERE collected_at >= ? ORDER BY id DESC LIMIT ?",
            (since, limit),
        ).fetchall()
        all_time = connection.execute("SELECT COUNT(*) FROM samples").fetchone()[0]

    count = totals[0]
    lines = ["Период: последние %d мин (с %s). Замеров за период: %d. Всего в накопителе: %d."
             % (minutes, since, count, all_time)]
    if count:
        lines.append("Агрегаты по всем %d замерам периода: температура средняя %.1f °C "
                     "(мин %.1f, макс %.1f), влажность средняя %.0f %%, ветер средний %.1f км/ч."
                     % (count, totals[1], totals[2], totals[3], totals[5], totals[4]))
        lines.append("Замеры (новые первыми, до %d):" % limit)
        for row in rows:
            lines.append("#%d %s — %.1f °C, влажность %.0f %%, ветер %.1f км/ч"
                         % (row[0], row[1], row[2], row[3], row[4]))
    else:
        lines.append("За период замеров нет — накопитель ждёт первых запусков планировщика.")
    return "\n".join(lines)


def tool_metrics_clear(arguments):
    """Инструмент metrics_clear: полная очистка накопителя (по явной команде
    пользователя с формы 1С; действие необратимо)."""
    with db_connect() as connection:
        total = connection.execute("SELECT COUNT(*) FROM samples").fetchone()[0]
        connection.execute("DELETE FROM samples")
    logging.info("накопитель очищен (%d записей)", total)
    return "Накопитель очищен: удалено %d записей." % total


# --- День 19: композиция инструментов (пайплайн search → summarize → saveToFile) ---

def tool_search(arguments):
    """Инструмент search: поиск постов /posts по подстроке, чистый JSON.

    Строка результата — одновременно items_json для summarize: агент передаёт
    её без разбора (получение и обработка — разные инструменты, как в Дне 18).
    """
    query = (arguments.get("query") or "").strip()
    if not query:
        raise ToolError("параметр query обязателен и не должен быть пустым")
    user_id = arguments.get("user_id")
    needle = query.lower()
    try:
        limit = int(arguments.get("limit") or 5)
    except (TypeError, ValueError):
        raise ToolError("параметр limit должен быть целым числом")
    limit = max(1, min(20, limit))

    posts = api_get("/posts")
    found = [
        post for post in posts
        if (user_id is None or post.get("userId") == user_id)
        and (needle in post.get("title", "").lower()
             or needle in post.get("body", "").lower())
    ]

    items = [{"id": post["id"], "title": post["title"], "body": post["body"]}
             for post in found[:limit]]
    result = {"query": query, "count": len(found), "shown": len(items), "items": items}
    if not items:
        # Честная пометка для модели: пустой результат — не ошибка, но
        # продолжать пайплайн нечем (правило цепочки из системного промпта).
        result["note"] = ("ничего не найдено — шаги summarize и saveToFile "
                          "вызывать не нужно")
    logging.info("search '%s': найдено %d, показано %d", query, len(found), len(items))
    return json.dumps(result, ensure_ascii=False)


def split_sentences(text):
    """Разбивает текст на предложения (эвристика: ., !, ? + пробел/перевод строки)."""
    parts = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [part.strip() for part in parts if part.strip()]


def extractive_summary(items, max_sentences):
    """Извлекательная суммаризация кодом сервера: предложения скорятся суммой
    частот значимых слов (без стоп-слов), нормированной на длину; топ-N
    предложений возвращаются в исходном порядке. Детерминированно: одинаковый
    вход даёт одинаковую выдержку — проверки дня воспроизводимы."""
    sentences = []
    for item in items:
        sentences.extend(split_sentences("%s. %s" % (item.get("title", ""), item.get("body", ""))))

    frequencies = {}
    for sentence in sentences:
        for word in re.findall(r"[a-zA-Z']+", sentence.lower()):
            if word not in STOP_WORDS:
                frequencies[word] = frequencies.get(word, 0) + 1

    scored = []
    for position, sentence in enumerate(sentences):
        words = [word for word in re.findall(r"[a-zA-Z']+", sentence.lower())
                 if word not in STOP_WORDS]
        if not words:
            continue
        score = sum(frequencies[word] for word in words) / (len(words) ** 0.5)
        scored.append((score, position, sentence))

    top = sorted(scored, key=lambda entry: (-entry[0], entry[1]))[:max_sentences]
    top.sort(key=lambda entry: entry[1])
    return " ".join(sentence for _, _, sentence in top), len(top)


def tool_summarize(arguments):
    """Инструмент summarize: выдержка из результата search (обработка кодом)."""
    if arguments.get("simulate_error") is True:
        raise ToolError("смоделированная ошибка обработки (simulate_error=true): "
                        "шаг summarize намеренно сломан для проверки цепочки")
    items_json = arguments.get("items_json")
    if not isinstance(items_json, str) or not items_json.strip():
        raise ToolError("параметр items_json обязателен (JSON-строка результата search)")
    try:
        data = json.loads(items_json)
    except ValueError:
        raise ToolError("items_json — не JSON; передайте строку из search как есть")
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise ToolError("в items_json нет массива items — это не результат search")
    items = data["items"]
    if not items:
        raise ToolError("вход пуст (items = []): нечего суммаризировать — при пустом "
                        "поиске шаги summarize и saveToFile вызывать не нужно")
    try:
        max_sentences = int(arguments.get("max_sentences") or 4)
    except (TypeError, ValueError):
        raise ToolError("параметр max_sentences должен быть целым числом")
    max_sentences = max(1, min(10, max_sentences))

    summary, used = extractive_summary(items, max_sentences)
    logging.info("summarize: %d постов → %d предложений", len(items), used)
    return json.dumps({"summary": summary, "sentences_used": used,
                       "source_items": len(items)}, ensure_ascii=False)


def tool_save_to_file(arguments):
    """Инструмент saveToFile: сохранение текста в файл в папке output/."""
    filename = (arguments.get("filename") or "").strip()
    if not FILENAME_RE.match(filename) or ".." in filename:
        raise ToolError("недопустимое имя файла: только латиница, цифры, '.', '_', '-', "
                        "без пути и '..', начинать с буквы или цифры "
                        "(например, pipeline_summary.txt)")
    content = arguments.get("content")
    if not isinstance(content, str) or not content.strip():
        raise ToolError("параметр content пуст — сохранять нечего; при пустом "
                        "результате предыдущих шагов saveToFile вызывать не нужно")

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    path = os.path.join(OUTPUT_DIR, filename)
    with open(path, "w", encoding="utf-8") as output_file:
        output_file.write(content)
    size = os.path.getsize(path)
    logging.info("файл сохранён: %s (%d байт)", path, size)
    return json.dumps({"file": filename, "bytes": size, "path": path},
                      ensure_ascii=False)


TOOL_HANDLERS = {
    "tasks_find": tool_tasks_find,
    "tasks_get": tool_tasks_get,
    "weather_collect": tool_weather_collect,
    "metrics_store": tool_metrics_store,
    "metrics_read": tool_metrics_read,
    "metrics_clear": tool_metrics_clear,
    "search": tool_search,
    "summarize": tool_summarize,
    "saveToFile": tool_save_to_file,
}


def rpc_error(message_id, code, text):
    """Конверт ошибки JSON-RPC 2.0."""
    return {"jsonrpc": "2.0", "id": message_id,
            "error": {"code": code, "message": text}}


def rpc_result(message_id, result):
    """Конверт успешного ответа JSON-RPC 2.0."""
    return {"jsonrpc": "2.0", "id": message_id, "result": result}


def handle_message(message, headers):
    """Разбор одного JSON-RPC-сообщения.

    Возвращает (http_status, payload, extra_headers): payload=None для
    уведомлений (202 без тела); extra_headers — заголовки ответа
    (Mcp-Session-Id на initialize).
    """
    method = message.get("method", "")
    message_id = message.get("id")
    is_notification = message_id is None
    logging.info("метод %s (id=%s)", method, message_id)

    if method == "initialize":
        session_id = uuid.uuid4().hex
        SESSIONS.add(session_id)
        result = {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": SERVER_INFO,
        }
        return 200, rpc_result(message_id, result), {"Mcp-Session-Id": session_id}

    # Дальше — только в рамках сессии: спецификация требует заголовок
    # Mcp-Session-Id на каждом запросе после initialize.
    session_id = headers.get("Mcp-Session-Id", "")
    if not session_id:
        return 400, rpc_error(message_id, -32600,
                              "Нет заголовка Mcp-Session-Id: сначала initialize"), {}
    if session_id not in SESSIONS:
        return 404, rpc_error(message_id, -32600,
                              "Сессия не найдена (переоткройте initialize)"), {}

    if is_notification:
        # notifications/initialized и прочие уведомления — 202 без тела.
        return 202, None, {}

    if method == "ping":
        return 200, rpc_result(message_id, {}), {}

    if method == "tools/list":
        return 200, rpc_result(message_id, {"tools": TOOLS}), {}

    if method == "tools/call":
        params = message.get("params") or {}
        name = params.get("name", "")
        arguments = params.get("arguments") or {}
        handler = TOOL_HANDLERS.get(name)
        if handler is None:
            return 200, rpc_error(message_id, -32602,
                                  "Неизвестный инструмент: %s" % name), {}
        try:
            text = handler(arguments)
            result = {"content": [{"type": "text", "text": text}],
                      "isError": False}
        except ToolError as error:
            result = {"content": [{"type": "text", "text": "ОШИБКА: %s" % error}],
                      "isError": True}
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            result = {"content": [{"type": "text",
                                   "text": "ОШИБКА: недоступен API трекера (%s): %s"
                                           % (API_BASE, error)}],
                      "isError": True}
        return 200, rpc_result(message_id, result), {}

    return 200, rpc_error(message_id, -32601,
                          "Метод не поддерживается: %s" % method), {}


class McpRequestHandler(BaseHTTPRequestHandler):
    """HTTP-транспорт Streamable HTTP: один endpoint /mcp, POST/DELETE."""

    server_version = "TasksMCP/1.0"
    protocol_version = "HTTP/1.1"

    def do_POST(self):
        if self.path != "/mcp":
            self._respond(404, rpc_error(None, -32601, "Неизвестный путь: " + self.path))
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
            message = json.loads(self.rfile.read(length).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            self._respond(400, rpc_error(None, -32700, "Тело запроса — не JSON"))
            return

        status, payload, extra_headers = handle_message(message, self.headers)
        self._respond(status, payload, extra_headers)

    def do_DELETE(self):
        # Закрытие сессии — идемпотентно: неизвестную тоже считаем закрытой.
        if self.path == "/mcp":
            SESSIONS.discard(self.headers.get("Mcp-Session-Id", ""))
            logging.info("сессия закрыта (DELETE)")
            self._respond(200, None)
        else:
            self._respond(404, rpc_error(None, -32601, "Неизвестный путь: " + self.path))

    def do_GET(self):
        # Серверный SSE-канал не поддерживаем — спецификация разрешает 405.
        self._respond(405, rpc_error(None, -32601, "GET не поддерживается: только POST/DELETE"))

    def _respond(self, status, payload=None, extra_headers=None):
        body = b"" if payload is None else json.dumps(
            payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        for name, value in (extra_headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        if body:
            self.wfile.write(body)

    def log_message(self, format, *args):
        logging.info("%s %s", self.address_string(), format % args)


def main():
    parser = argparse.ArgumentParser(
        description="MCP-сервер «Трекер задач» (JSONPlaceholder) + телеметрия планировщика (Open-Meteo/SQLite) + пайплайн search→summarize→saveToFile, Дни 17-19")
    parser.add_argument("--host", default="127.0.0.1",
                        help="адрес привязки (по умолчанию 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000,
                        help="порт (по умолчанию 8000)")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    with db_connect() as connection:
        total = connection.execute("SELECT COUNT(*) FROM samples").fetchone()[0]
    server = ThreadingHTTPServer((args.host, args.port), McpRequestHandler)
    print("MCP-сервер «Трекер задач» слушает http://%s:%d/mcp" % (args.host, args.port))
    print("Инструменты: %s." % ", ".join(TOOL_HANDLERS))
    print("Внешние API: %s (задачи), %s (погода)." % (API_BASE, OPEN_METEO_BASE))
    print("Накопитель телеметрии: %s (записей: %d)." % (DB_PATH, total))
    print("Остановка: Ctrl+C")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
