# Run from D:\BHAI_OS with the virtual environment active
pytest -q
pyinstaller --noconfirm --name BHAI --add-data "static;static" --collect-all chromadb main.py
# Then open installer\bhai.iss in Inno Setup and press Compile
