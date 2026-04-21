@echo off
cd /d "%~dp0"

echo Controllo dipendenze Python...
pip install -r requirements.txt --quiet
if errorlevel 1 (
    echo ERRORE: pip non trovato. Installa Python da https://python.org
    pause
    exit /b 1
)

if not exist "assets\frames\" (
    echo Prima estrazione degli asset (solo la prima volta, ~30 secondi)...
    python extract_assets.py
    if errorlevel 1 (
        echo ERRORE durante l'estrazione.
        pause
        exit /b 1
    )
)

python sherma_pet.py
if errorlevel 1 (
    echo.
    echo ERRORE - vedi messaggio sopra
    pause
)
