@echo off
echo === APPOINTMENT_NOSHOW_PREDICTION — Windows Quick Start ===
echo.

echo [1/4] Installing Python dependencies...
pip install -r requirements.txt -r requirements-dev.txt

echo [2/4] Training model (quick mode)...
python -m ml.train --csv data/raw/KaggleV2-May-2016.csv --quick

echo [3/4] Installing frontend dependencies...
cd frontend && npm install && cd ..

echo [4/4] Starting services...
echo Backend:  python scripts/start_backend.py
echo Frontend: cd frontend ^&^& npm run dev
echo.
echo Open http://localhost:5173 in your browser.
pause
