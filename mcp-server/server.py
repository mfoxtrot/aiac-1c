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

Запуск (Python 3.10+, сторонних зависимостей нет):

  python server.py [--host 127.0.0.1] [--port 8000]

Адрес для подключения из 1С (константа «Адрес MCP-сервера»):
  http://localhost:8000/mcp
"""

import argparse
import json
import logging
import urllib.error
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PROTOCOL_VERSION = "2025-06-18"
SERVER_INFO = {"name": "tasks-mcp-jsonplaceholder", "version": "1.0.0"}

API_BASE = "https://jsonplaceholder.typicode.com"
API_TIMEOUT = 30  # секунд на один вызов внешнего API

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


TOOL_HANDLERS = {
    "tasks_find": tool_tasks_find,
    "tasks_get": tool_tasks_get,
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
        description="MCP-сервер «Трекер задач» (JSONPlaceholder), День 17")
    parser.add_argument("--host", default="127.0.0.1",
                        help="адрес привязки (по умолчанию 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000,
                        help="порт (по умолчанию 8000)")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    server = ThreadingHTTPServer((args.host, args.port), McpRequestHandler)
    print("MCP-сервер «Трекер задач» слушает http://%s:%d/mcp" % (args.host, args.port))
    print("Инструменты: %s. Внешний API: %s" % (", ".join(TOOL_HANDLERS), API_BASE))
    print("Остановка: Ctrl+C")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
