# MEEM Cut — Build Instructions
Video Editor Software by MEEM ONLINE ACADEMY

GitHub Actions (recommended): create public repo alquraninstitute/meem-cut,
upload all files with exact structure, commit .github/workflows/build-windows.yml
LAST. Actions installs PySide6 + FFmpeg, runs tests/test_engine.py, builds
single-file "MEEM Cut.exe" + portable folder + MEEM_Cut_Complete_Package.zip,
and publishes Release v1.0.0.

Local Windows: install Python 3.12 + FFmpeg, run build_windows.bat.
