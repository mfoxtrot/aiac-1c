#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Демо-сценарий Дня 26 для видео-записи.

Проигрывает сцены подряд с баннерами и паузами (Enter). Перед записью:
откройте Task Manager (производительность) рядом с консолью — сцены 5 и 7
показывают рост RAM/VRAM на графике.

Запуск: demo_day26.bat (или python demo_day26.py)
"""

import json
import re
import subprocess
import time

from bench import (PROMPT_HARD, PROMPT_MIDDLE, PROMPT_SIMPLE, api_get,
                   generate, unload_model)
from mem_probe import sys_mem

ANSI = re.compile(r"\x1b\[[0-9;?]*[a-zA-Z]|\x1b\][^\x07]*\x07")


def banner(text):
    print("\n" + "=" * 78)
    print(text)
    print("=" * 78)


def pause(note="Enter — следующая сцена"):
    try:
        input("\n>>> %s <<<" % note)
    except EOFError:
        pass


def sh(args, timeout=300):
    p = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    return ANSI.sub("", (p.stdout or "") + (p.stderr or "")).strip()


def scene_1_stend():
    banner("СЦЕНА 1. Стенд: железо под тестом")
    print(sh(["nvidia-smi", "--query-gpu=name,memory.total,memory.used",
              "--format=csv,noheader"]))
    ram = sys_mem()
    print("RAM: всего %.1f ГБ, занято %.1f ГБ в простое"
          % (ram["total_gb"], ram["used_gb"]))
    print("\nРядом с консолью держите открытым Task Manager -> Производительность")


def scene_2_cli():
    banner("СЦЕНА 2. Модель запускается ЛОКАЛЬНО и отвечает через CLI")
    print(sh(["ollama", "list"]))
    pause("Enter — вопрос модели qwen3:0.6b через ollama run")
    print("Вопрос: Что такое REST API? Ответь одним предложением.\n")
    out = sh(["ollama", "run", "qwen3:0.6b",
              "Что такое REST API? Ответь одним предложением."], timeout=180)
    print(out)


def scene_3_http():
    banner("СЦЕНА 3. Обращение через HTTP API (localhost:11434)")
    tags = api_get("/api/tags")
    print("GET /api/tags -> моделей в кэше: %d" % len(tags.get("models", [])))
    pause("Enter — POST /api/generate")
    info = generate("qwen3:0.6b", PROMPT_SIMPLE, num_predict=80)
    print(json.dumps({k: info[k] for k in
                      ("done", "eval_count", "tok_per_s", "prompt_tokens",
                       "load_s", "wall_s")},
                     ensure_ascii=False, indent=2))
    print("done=true — модель ответила, метрики в каждом ответе")


def scene_4_complexity():
    banner("СЦЕНА 4. Три запроса РАЗНОЙ СЛОЖНОСТИ (qwen3:4b)")
    for name, prompt in (("ПРОСТОЙ", PROMPT_SIMPLE),
                         ("СРЕДНИЙ", PROMPT_MIDDLE),
                         ("СЛОЖНЫЙ (чтение фрагмента)", PROMPT_HARD)):
        pause("Enter — %s запрос" % name)
        info = generate("qwen3:4b", prompt, num_predict=150)
        print("Вопрос: %s" % prompt[:90])
        print("-> %d ток ответа, %.1f ток/с\n" % (info["eval_count"],
                                                  info["tok_per_s"]))


def scene_5_cold_warm():
    banner("СЦЕНА 5. Холодный vs тёплый старт (qwen3:4b)")
    print("Смотрите Task Manager: при холодном старте RAM прыгает на +1,7 ГБ")
    pause("Enter — выгрузка модели (ollama stop)")
    unload_model("qwen3:4b")
    cold = generate("qwen3:4b", PROMPT_MIDDLE, num_predict=150)
    print("ХОЛОДНЫЙ: загрузка %.1f с, генерация %.1f ток/с"
          % (cold["load_s"], cold["tok_per_s"]))
    warm = generate("qwen3:4b", PROMPT_MIDDLE, num_predict=150)
    print("ТЁПЛЫЙ:  загрузка %.2f с, генерация %.1f ток/с"
          % (warm["load_s"], warm["tok_per_s"]))


def scene_6_ctx():
    banner("СЦЕНА 6. Граница КОНТЕКСТА: num_ctx 2k -> 128k (qwen3:0.6b)")
    print("размер | ток/с")
    for size in (2048, 8192, 16384, 32768, 65536, 131072):
        info = generate("qwen3:0.6b", PROMPT_MIDDLE, num_ctx=size,
                        num_predict=150)
        print("%6d | %.0f" % (size, info["tok_per_s"]))
    print("\nПадение скорости — управляемая деградация (клэмпинг окна Ollama),"
          "\nжёсткого OOM нет")


def scene_7_memory():
    banner("СЦЕНА 7. Граница ПАМЯТИ: qwen3:32b (19,3 ГБ на диске)")
    print("Смотрите Task Manager: RAM вырастет до ~26,5 ГБ из 32 ГБ")
    pause("Enter — загрузка 32b (чтение 19,3 ГБ с SSD, ~30 с)")
    before = sys_mem()
    info = generate("qwen3:32b", PROMPT_MIDDLE, num_predict=60)
    after = sys_mem()
    print("used RAM: %.1f -> %.1f ГБ" % (before["used_gb"], after["used_gb"]))
    print(sh(["ollama", "ps"]))
    print("Генерация: %.2f ток/с — модель РАБОТАЕТ, но неинтерактивна."
          % info["tok_per_s"])
    print("Вывод: 32b — потолок RAM; 70b (~40 ГБ) в 32 ГБ не поместится.")


SCENES = [scene_1_stend, scene_2_cli, scene_3_http, scene_4_complexity,
          scene_5_cold_warm, scene_6_ctx, scene_7_memory]


def main():
    print("ДЕНЬ 26. Локальная LLM (Ollama + Qwen3) — демо для видео")
    print("Сцены: 1-стенд 2-CLI 3-HTTP 4-сложность 5-старт 6-контекст 7-память")
    print("Команды: номер сцены или Enter по порядку, q — выход")
    idx = 0
    while idx < len(SCENES):
        try:
            raw = input("\n[сцена %d/%d] Enter — дальше, номер — переход, q — выход: "
                        % (idx + 1, len(SCENES))).strip()
        except EOFError:
            break
        if raw.lower() == "q":
            break
        if raw.isdigit() and 1 <= int(raw) <= len(SCENES):
            idx = int(raw) - 1
        try:
            SCENES[idx]()
        except Exception as e:
            print("Сцена упала: %s: %s" % (type(e).__name__, e))
        idx += 1
    print("\nДемо завершено.")


if __name__ == "__main__":
    main()
