@echo off
REM Inicia el SRI en Windows (doble clic). Requiere haber creado .venv e instalado requirements.txt
cd /d %~dp0
call .venv\Scripts\activate.bat
python servir.py
pause
