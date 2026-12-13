#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Замеры локальной LLM (Ollama) для Дня 26 «Запуск локальной LLM и бюджет железа».

Только stdlib. Обращается к HTTP API Ollama (localhost:11434):
  /api/tags      — список моделей;
  /api/generate  — генерация с метриками (eval_count/eval_duration -> токены/с,
                   load_duration -> время загрузки модели в память,
                   prompt_eval_* -> скорость обработки промпта).

RAM во время генерации снимается счётчиками Windows (Get-Process ollama*)
в отдельном потоке с периодом 0,5 с — пиковое значение фиксируется.

Размер модели на диске считается по манифесту Ollama (сумма слоёв-блобов).

Использование:
  python bench.py smoke  <модель>            — дымовой тест (CLI + HTTP)
  python bench.py grid   <модель>            — 3 уровня сложности + холодный/тёплый
  python bench.py prompt <модель>            — короткий vs длинный промпт
  python bench.py ctx    <модель> [sizes]    — граница контекста (num_ctx)
  python bench.py ram    <модель>            — RAM во время генерации
  python bench.py size   <модель>            — размер файлов модели на диске
  python bench.py all    <модель>            — полный набор замеров для модели
"""

import json
import os
import subprocess
import sys
import threading
import time
import urllib.request

BASE = "http://localhost:11434"
POLL_INTERVAL = 0.5

# --- текстовый материал для промптов -----------------------------------------

PROMPT_SIMPLE = "Что такое REST API? Ответь одним предложением."

PROMPT_MIDDLE = (
    "Объясни разницу между векторным поиском и лексическим (BM25) в контексте RAG. "
    "Приведи по одному примеру задачи, где каждый из них силён. Ответ — до 8 предложений."
)

PROMPT_HARD = (
    "Ниже фрагмент документации. Прочитай и ответь: какие три способа попасть в панель "
    "навигации раздела упоминаются, и почему один из них не сработал у разработчика?\n\n"
    "Фрагмент: «Общие команды размещаются в панели навигации раздела только через "
    "состав подсистемы: общая команда добавляется блоком <content>CommonCommand.Имя"
    "</content>. Автоматического показа общих команд во всех разделах нет — без "
    "включения в состав раздел пуст. Эталон — демо-конфигурация 1С. Главный раздел "
    "не показывает команды, включённые хотя бы в одну подсистему. Состав подсистемы "
    "держим минимальным: только общие команды раздела, объекты метаданных не "
    "включаем, иначе в панели появятся их стандартные команды.»"
)

LONG_PROMPT_PREFIX = (
    "Ниже журнал событий системы. Прочитай весь журнал, затем ответь на вопрос "
    "в конце.\n\n"
)

LONG_PROMPT_BODY = "\n".join(
    "Событие %03d: пользователь %d выполнил операцию «%s» над объектом «%s», "
    "длительность %d мс, результат: успех."
    % (i, i % 7 + 1, ("чтение", "запись", "удаление", "изменение")[i % 4],
       ("справочник.Номенклатура", "документ.Заказ", "регистр.Остатки",
        "константа.Настройка")[i % 4], 120 + i * 3)
    for i in range(1, 201)
)

PROMPT_LONG = LONG_PROMPT_PREFIX + LONG_PROMPT_BODY + (
    "\n\nВопрос: сколько всего событий журнала перечислено выше? "
    "Перечисли номера операций удаления."
)

PROMPT_RAM = (
    "Напиши развёрнутый рассказ (8-10 предложений) о том, как устроено "
    "контекстное окно языковой модели и почему длинный диалог дорожает "
    "квадратично. Пиши подробно."
)


# --- HTTP API ----------------------------------------------------------------

def api_get(path, timeout=120):
    with urllib.request.urlopen(BASE + path, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def api_post(path, payload, timeout=1800):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        BASE + path, data=data, headers={"Content-Type": "application/json"})
    t0 = time.monotonic()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = json.loads(r.read().decode("utf-8"))
    return body, time.monotonic() - t0


def ollama_cli(*args):
    """Вызов CLI ollama (возвращает (rc, stdout))."""
    try:
        p = subprocess.run(["ollama"] + list(args), capture_output=True,
                           text=True, timeout=900)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except FileNotFoundError:
        return 127, "ollama CLI не найден в PATH"


def wait_server(deadline_s=180):
    t0 = time.monotonic()
    while time.monotonic() - t0 < deadline_s:
        try:
            api_get("/api/tags", timeout=5)
            return True
        except Exception:
            time.sleep(2)
    return False


# --- замеры RAM ---------------------------------------------------------------

class RamSampler:
    """Потоковый съём WorkingSet процессов ollama* через PowerShell."""

    def __init__(self):
        self.peak_mb = 0.0
        self.samples = []
        self.peak_vram_mb = 0.0
        self.vram_samples = []
        self.vram_baseline_mb = None
        self._stop = threading.Event()
        self._thread = None

    def _sample_once(self):
        cmd = ("Get-Process | Where-Object { $_.ProcessName -like 'ollama*' } "
               "| Measure-Object WorkingSet64 -Sum | Select-Object -ExpandProperty Sum")
        try:
            p = subprocess.run(["powershell", "-NoProfile", "-Command", cmd],
                               capture_output=True, text=True, timeout=20)
            val = (p.stdout or "").strip()
            if val and val != "0":
                mb = int(float(val.replace(",", "."))) / 1024 / 1024
                self.samples.append(mb)
                self.peak_mb = max(self.peak_mb, mb)
        except Exception:
            pass
        try:
            p = subprocess.run(
                ["nvidia-smi", "--query-gpu=memory.used",
                 "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=20)
            val = (p.stdout or "").strip()
            if val:
                mb = float(val.replace(",", "."))
                self.vram_samples.append(mb)
                if self.vram_baseline_mb is None:
                    self.vram_baseline_mb = mb
                self.peak_vram_mb = max(self.peak_vram_mb, mb)
        except Exception:
            pass

    def _loop(self):
        while not self._stop.is_set():
            self._sample_once()
            self._stop.wait(POLL_INTERVAL)

    def start(self):
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5)


def default_tokens(base):
    """Лимит токенов генерации: env BENCH_TOKENS переопределяет умолчание
    (для медленных CPU-моделей прогон с меньшим лимитом)."""
    override = os.environ.get("BENCH_TOKENS")
    if override:
        try:
            return int(override)
        except ValueError:
            pass
    return base


# --- метрики генерации --------------------------------------------------------

def generate(model, prompt, num_ctx=None, num_predict=300, sampler=None):
    options = {"num_predict": num_predict, "temperature": 0.6}
    if num_ctx:
        options["num_ctx"] = num_ctx
    payload = {"model": model, "prompt": prompt, "stream": False,
               "options": options}
    if sampler:
        sampler.start()
    try:
        body, wall = api_post("/api/generate", payload)
    finally:
        if sampler:
            sampler.stop()
    ev = body.get("eval_count", 0)
    ed = body.get("eval_duration", 0) or 0
    pe = body.get("prompt_eval_count", 0)
    ped = body.get("prompt_eval_duration", 0) or 0
    return {
        "wall_s": round(wall, 2),
        "load_s": round(body.get("load_duration", 0) / 1e9, 2),
        "eval_count": ev,
        "tok_per_s": round(ev / (ed / 1e9), 2) if ed else None,
        "prompt_tokens": pe,
        "prompt_tok_per_s": round(pe / (ped / 1e9), 2) if ped else None,
        "done": body.get("done", False),
        "response_head": (body.get("response", "") or "")[:300],
    }


def unload_model(model):
    """Выгрузить модель из памяти для честного замера холодного старта."""
    ollama_cli("stop", model)
    time.sleep(2)


def model_size_mb(model):
    """Размер слоёв модели на диске по манифесту Ollama."""
    home = os.path.expanduser("~")
    name, _, tag = model.partition(":")
    tag = tag or "latest"
    manifest_path = os.path.join(
        home, ".ollama", "models", "manifests",
        "registry.ollama.ai", "library", name, tag)
    if not os.path.exists(manifest_path):
        return None
    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)
    blobs_dir = os.path.join(home, ".ollama", "models", "blobs")
    total = 0
    for layer in manifest.get("layers", []):
        digest = layer.get("digest", "")
        algo, _, hexpart = digest.partition(":")
        blob = os.path.join(blobs_dir, algo + "-" + hexpart)
        if os.path.exists(blob):
            total += os.path.getsize(blob)
    return round(total / 1024 / 1024, 1)


# --- сценарии -----------------------------------------------------------------

def cmd_smoke(model):
    print("== smoke: CLI ==")
    rc, out = ollama_cli("run", model, PROMPT_SIMPLE)
    print("rc=%d, вывод (первые 400 символов):" % rc)
    print(out[:400])
    print("\n== smoke: HTTP ==")
    info = generate(model, PROMPT_SIMPLE, num_predict=80)
    print(json.dumps(info, ensure_ascii=False, indent=2))


def cmd_grid(model):
    print("== grid: 3 уровня сложности, холодный и тёплый старт ==")
    prompts = [("simple", PROMPT_SIMPLE), ("middle", PROMPT_MIDDLE),
               ("hard", PROMPT_HARD)]
    results = {}
    for name, prompt in prompts:
        unload_model(model)
        cold = generate(model, prompt, num_predict=default_tokens(300))
        warm = generate(model, prompt, num_predict=default_tokens(300))
        results[name] = {"cold": cold, "warm": warm}
        print("\n-- %s --" % name)
        print("  холодный: wall=%ss load=%ss tok/s=%s prompt_tok=%s"
              % (cold["wall_s"], cold["load_s"], cold["tok_per_s"],
                 cold["prompt_tokens"]))
        print("  тёплый:   wall=%ss load=%ss tok/s=%s"
              % (warm["wall_s"], warm["load_s"], warm["tok_per_s"]))
    print("\n" + json.dumps(results, ensure_ascii=False, indent=2))


def cmd_prompt(model):
    print("== prompt: короткий vs длинный ==")
    unload_model(model)
    short = generate(model, PROMPT_SIMPLE, num_predict=default_tokens(150))
    long_ = generate(model, PROMPT_LONG, num_predict=default_tokens(150))
    print("короткий: prompt_tok=%s, обработка промпта: %s tok/s, генерация: %s tok/s"
          % (short["prompt_tokens"], short["prompt_tok_per_s"], short["tok_per_s"]))
    print("длинный:  prompt_tok=%s, обработка промпта: %s tok/s, генерация: %s tok/s"
          % (long_["prompt_tokens"], long_["prompt_tok_per_s"], long_["tok_per_s"]))
    print(json.dumps({"short": short, "long": long_},
                     ensure_ascii=False, indent=2))


def cmd_ctx(model, sizes=None):
    sizes = sizes or [2048, 4096, 8192, 16384, 32768, 65536, 131072]
    print("== ctx: граница контекста num_ctx ==")
    print("размер | статус | wall_s | tok/s | примечание")
    for size in sizes:
        try:
            info = generate(model, PROMPT_MIDDLE, num_ctx=size,
                            num_predict=default_tokens(200))
            note = ""
            if not info["done"]:
                note = "done=false"
            print("%s | ok | %s | %s | %s"
                  % (size, info["wall_s"], info["tok_per_s"], note))
        except Exception as e:  # падение по памяти/таймаут — тоже результат
            print("%s | FAIL | - | - | %s: %s" % (size, type(e).__name__, e))
            break


def cmd_ram(model):
    print("== ram: RAM во время генерации ==")
    sampler = RamSampler()
    unload_model(model)
    info = generate(model, PROMPT_RAM, num_predict=default_tokens(600), sampler=sampler)
    print("пик RSS процессов ollama*: %s МБ (сэмплов: %d)"
          % (round(sampler.peak_mb, 1), len(sampler.samples)))
    print("VRAM: база %s МБ -> пик %s МБ (дельта %s МБ, сэмплов: %d)"
          % (sampler.vram_baseline_mb, round(sampler.peak_vram_mb, 1),
             round(sampler.peak_vram_mb - (sampler.vram_baseline_mb or 0), 1),
             len(sampler.vram_samples)))
    print(json.dumps(info, ensure_ascii=False, indent=2))


def cmd_size(model):
    mb = model_size_mb(model)
    print("размер модели %s на диске: %s МБ" % (model, mb))


def cmd_all(model):
    cmd_size(model)
    cmd_ram(model)
    cmd_grid(model)
    cmd_prompt(model)
    cmd_ctx(model)


COMMANDS = {
    "smoke": cmd_smoke,
    "grid": cmd_grid,
    "prompt": cmd_prompt,
    "ctx": cmd_ctx,
    "ram": cmd_ram,
    "size": cmd_size,
    "all": cmd_all,
}


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in COMMANDS:
        print(__doc__)
        return 1
    if not wait_server():
        print("Ollama не отвечает на %s" % BASE)
        return 1
    cmd = sys.argv[1]
    model = sys.argv[2]
    extra = [int(x) for x in sys.argv[3:]]
    if extra:
        COMMANDS[cmd](model, extra) if cmd == "ctx" else COMMANDS[cmd](model)
    else:
        COMMANDS[cmd](model)
    return 0


if __name__ == "__main__":
    sys.exit(main())
