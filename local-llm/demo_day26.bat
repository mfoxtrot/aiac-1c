@echo off
rem День 26. Демо локальной LLM для видео-записи.
rem Перед записью: откройте Task Manager (Производительность) рядом с окном.
chcp 65001 >nul
title День 26 — локальная LLM: демо
mode con: cols=140 lines=50
set PATH=%LOCALAPPDATA%\Programs\Ollama;%PATH%
set PYTHONIOENCODING=utf-8
rem явный путь: иначе в PATH первым встретится стаб WindowsApps (rc=49)
set PY=%LOCALAPPDATA%\Python\bin\python.exe
if not exist "%PY%" set PY=python
cd /d "%~dp0"
"%PY%" demo_day26.py
pause
