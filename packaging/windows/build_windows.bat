@echo off
setlocal

echo Installing Windows build dependencies...
python -m pip install -r requirements.txt pyinstaller

echo Building Neokart POS executable...
pyinstaller --noconfirm --clean packaging\windows\neokart.spec

echo Build complete.
echo Portable app folder: dist\NeokartPOS
echo Executable: dist\NeokartPOS\NeokartPOS.exe
