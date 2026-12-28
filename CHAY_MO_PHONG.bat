@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0" || goto folder_error
title PLA for QKD Networks
echo === Physical Layer Authentication for QKD Networks ===
if not exist "app.py" goto folder_error
if not exist "requirements.txt" goto folder_error
if not exist "core\session.py" goto folder_error
if not exist "views\session.py" goto folder_error

set "PY=.venv\Scripts\python.exe"
if exist "%PY%" goto check_env
if exist ".venv" goto env_error
echo Dang tim Python 3.12...
py -0p 2>nul | findstr /L /C:"3.12" >nul
if not errorlevel 1 goto launcher
python -c "import sys; sys.exit(sys.version_info[:2] != (3,12))" >nul 2>&1
if errorlevel 1 goto python_error
python -m venv .venv
if errorlevel 1 goto env_error
goto check_env

:launcher
py -3.12 -m venv .venv
if errorlevel 1 goto env_error

:check_env
"%PY%" -c "import sys; sys.exit(sys.version_info[:2] != (3,12) or sys.prefix == sys.base_prefix)" >nul 2>&1
if errorlevel 1 goto env_error
echo Dang kiem tra thu vien trong thu muc du an...
"%PY%" -c "from importlib.metadata import version; from packaging.requirements import Requirement; import sys, numpy, matplotlib, streamlit; reqs=(Requirement(s.strip()) for s in open('requirements.txt', encoding='utf-8') if s.strip() and not s.lstrip().startswith('#')); sys.exit(not all(version(r.name) in r.specifier for r in reqs))" >nul 2>&1
if not errorlevel 1 goto run
echo Dang cai thu vien vao .venv. Lan dau can ket noi Internet.
"%PY%" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto install_error

:run
echo Trinh duyet se tu mo. Neu khong, bam vao URL hien ben duoi.
echo Giu cua so nay khi dung. Nhan Ctrl+C de dung.
set "STREAMLIT_SERVER_SHOW_EMAIL_PROMPT=false"
"%PY%" -m streamlit run app.py --server.address 127.0.0.1 --browser.serverAddress 127.0.0.1 --server.headless false --browser.gatherUsageStats false
if errorlevel 1 goto run_error
popd
exit /b 0

:python_error
echo Can cai Python 3.12 cho Windows tu https://www.python.org/downloads/release/python-31210/
echo Chon Windows installer 64-bit va danh dau Add Python to PATH, sau do chay lai tep nay.
goto fail
:folder_error
echo Hay giai nen toan bo tep ZIP truoc. Mo CHAY_MO_PHONG.bat cung thu muc voi app.py.
goto fail
:env_error
echo Khong dung duoc .venv. Hay giai nen lai vao thu muc moi co quyen ghi va kiem tra Python 3.12.
goto fail
:install_error
echo Chua cai du thu vien. Kiem tra ket noi Internet va chay lai tep nay.
goto fail
:run_error
echo Streamlit da dung. Xem thong bao ben tren neu gap loi.
:fail
echo Co the mo ban web tai https://manhhoang160805-hust.github.io/PLAforQKDNetworks/
pause
exit /b 1
