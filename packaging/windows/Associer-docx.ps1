# Associe les fichiers .docx à Vispa Word pour l'utilisateur Windows courant.
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$Python = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) { $Python = "python" }
$env:PYTHONPATH = $Root
& $Python -c "from vispa_word.windows_assoc import register_docx_handler; print(register_docx_handler())"
Write-Host "Vispa Word est enregistré pour les fichiers .docx de cet utilisateur."
Write-Host "Sous Windows 10/11, confirmez le choix dans Paramètres > Applications par défaut si Windows le demande."
