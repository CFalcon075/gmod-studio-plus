@echo off
rem Starts GMod Studio Plus. The first start on a new computer sets up its own Python packages in .venv.
cd /d "%~dp0"
if not exist "requirements.txt" goto packed
if exist ".venv\Scripts\pythonw.exe" goto start

py -3 -c "import sys; sys.exit(sys.version_info < (3, 12) or sys.maxsize < 2**32)" || goto python
echo First start: downloading the Python packages, about 17 MB, into this folder.
py -3 -m venv .venv || goto folder
".venv\Scripts\python.exe" -m pip install --require-hashes -r requirements.txt || goto download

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
if exist ".venv" rmdir /s /q ".venv"
echo.
echo The packages could not be downloaded. Check the internet connection and start again.
pause
exit /b 1
