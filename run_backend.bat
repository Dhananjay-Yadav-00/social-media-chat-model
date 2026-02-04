@echo off
SET "ScriptDir=%~dp0"
cd /d "%ScriptDir%"

IF EXIST ".\venv\Scripts\uvicorn.exe" (
    echo Starting Backend with Virtual Environment...
    ".\venv\Scripts\uvicorn" backend.app.main:app --reload --port 8000
) ELSE (
    echo Error: Virtual environment not found.
    pause
)
