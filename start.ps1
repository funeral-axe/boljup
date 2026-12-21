$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$Host.UI.RawUI.WindowTitle = "EPAM - BOLJUP"
if (!(Test-Path '.venv\Scripts\python.exe')) {
    python -m venv .venv
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
}
$py = '.\.venv\Scripts\python.exe'
& $py -m pip install -r requirements.txt
if ($LASTEXITCODE) { exit $LASTEXITCODE }
& $py -m pip check
if ($LASTEXITCODE) { exit $LASTEXITCODE }
& $py -m unittest discover -s tests -v
if ($LASTEXITCODE) { exit $LASTEXITCODE }
& $py -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
