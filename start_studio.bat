@echo off
rem Starts GMod Studio Plus. The first start on a new computer sets up its own Python packages in .venv.
rem .venv\installed.txt is the list of packages that are in there. A new version of the program can need others.
cd /d "%~dp0"
if not exist "requirements.txt" goto packed
fc /b "requirements.txt" ".venv\installed.txt" >nul 2>nul && goto start
if exist ".venv\Scripts\python.exe" goto packages

py -3 -c "import sys; sys.exit(sys.version_info < (3, 12) or sys.maxsize < 2**32)" || goto python
echo First start: downloading the Python packages, about 21 MB, into this folder.
set fresh=1
py -3 -m venv .venv || goto folder

:packages
echo Getting the Python packages ready.
".venv\Scripts\python.exe" -m pip --version >nul 2>nul || ".venv\Scripts\python.exe" -m ensurepip >nul
".venv\Scripts\python.exe" -m pip install --require-hashes -r requirements.txt || goto download
copy /y "requirements.txt" ".venv\installed.txt" >nul

:start
start "" ".venv\Scripts\pythonw.exe" studio_window.py %*
exit /b

:packed
echo.
echo The other files of the program are missing here. Please unpack the whole ZIP file first,
echo then start start_studio.bat from the unpacked folder.
pause
exit /b 1

:python
echo.
echo The program needs Python 3.12 or newer, the 64-bit version, from python.org.
pause
exit /b 1

:folder
rem Remove the unfinished folder, so that the next start tries again.
if exist ".venv" rmdir /s /q ".venv"
echo.
echo The folder .venv could not be made here. Is there enough space, and may you write in this folder?
pause
exit /b 1

:download
if defined fresh rmdir /s /q ".venv"
echo.
echo The packages could not be downloaded. Check the internet connection and start again.
if not defined fresh echo If that does not help, close the program and delete the folder .venv here.
pause
exit /b 1
