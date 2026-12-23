@echo off
setlocal
cd /d "%~dp0"
title PipPostie - local setup
echo PipPostie will check Python and Ollama and download Qwen 2.5 1.5B if needed.
echo On first use, review the Windows package prompts. Keep this window open while using the app.
if exist "%LocalAppData%\Programs\Python\Python312\python.exe" goto installed
where py >nul 2>&1
if not errorlevel 1 (
  py -3 -c "import sys,hashlib;assert sys.version_info>=(3,10) and hasattr(hashlib,'scrypt')" >nul 2>&1
  if not errorlevel 1 goto launcher
)
where python >nul 2>&1
if not errorlevel 1 (
  python -c "import sys,hashlib;assert sys.version_info>=(3,10) and hasattr(hashlib,'scrypt')" >nul 2>&1
  if not errorlevel 1 goto python
)
winget install --id Python.Python.3.12 --exact --source winget --scope user
if not exist "%LocalAppData%\Programs\Python\Python312\python.exe" goto missing
:installed
"%LocalAppData%\Programs\Python\Python312\python.exe" setup_local.py
goto done
:launcher
py -3 setup_local.py
goto done
:python
python setup_local.py
goto done
:missing
echo Install Python 3.12 from https://www.python.org/downloads/windows/ and run this launcher again.
pause
exit /b 1
:done
if errorlevel 1 pause
