@echo off
cd /d "%~dp0"
py -3.12 -m venv .venv || python -m venv .venv
call .venv\Scripts\activate.bat
pip install -r requirements.txt
pyinstaller nova_binder.spec --noconfirm
echo.
echo Готово: dist\NovaBinder.exe
pause