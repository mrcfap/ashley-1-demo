param([string]$Destino = "$HOME\Desktop\Ashley Oficial final")
$ErrorActionPreference = 'Stop'
$fonte = Join-Path $PSScriptRoot 'Ashley Oficial final'
if (!(Test-Path $fonte)) { throw 'Extraia o ZIP inteiro antes de executar este script.' }
if (!(Test-Path $Destino)) { throw "Pasta de destino nao encontrada: $Destino" }
$backup = "$Destino`_backup_$(Get-Date -Format yyyyMMdd_HHmmss)"
Write-Host "Criando backup completo em: $backup"
Copy-Item -LiteralPath $Destino -Destination $backup -Recurse -Force
if (!(Test-Path (Join-Path $backup 'app\API\app.py'))) { throw 'Backup nao validado; instalacao interrompida.' }
Write-Host 'Copiando codigo e recursos sem sobrescrever arquivos locais sensiveis...'
$excluidos = @('.env','.env.backup-antes-sqlite')
Get-ChildItem -LiteralPath $fonte -Recurse -File | ForEach-Object {
  $rel = $_.FullName.Substring($fonte.Length).TrimStart('\')
  $ext = [IO.Path]::GetExtension($_.Name).ToLowerInvariant()
  if ($excluidos -contains $_.Name -or $ext -in @('.db','.sqlite','.sqlite3')) { return }
  $alvo = Join-Path $Destino $rel
  $dir = Split-Path -Parent $alvo
  if (!(Test-Path $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
  Copy-Item -LiteralPath $_.FullName -Destination $alvo -Force
}
Write-Host 'Atualizacao aplicada. Dados e .env existentes foram preservados.'
Write-Host 'Execute no PowerShell, dentro da pasta do projeto:'
Write-Host 'python -m pytest -q'
Write-Host 'python -m uvicorn app.API.app:app --reload'
Write-Host 'Caso haja falha, pare o servidor e restaure a pasta de backup criada.'
