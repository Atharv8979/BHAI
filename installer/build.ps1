# Run from the project root with the virtual environment active
pytest -q
python installer\download_models.py
pyinstaller --noconfirm --name BHAI --add-data "static;static" --collect-all chromadb main.py
# Then open installer\bhai.iss in Inno Setup and press Compile
