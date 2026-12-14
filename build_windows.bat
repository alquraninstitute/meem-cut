@echo off
REM MEEM Cut — Professional Video Editor — local Windows build
REM Video Editor Software by MEEM ONLINE ACADEMY
pip install PySide6 PyInstaller
pyinstaller --noconfirm --onefile --windowed --name "MEEM Cut" --icon assets/icon.ico --version-file version_info.txt --add-data "assets;assets" app.py
echo Built: dist\MEEM Cut.exe  (FFmpeg must be on PATH or beside the EXE)
pause
