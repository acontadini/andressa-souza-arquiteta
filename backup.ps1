[CmdletBinding()]
param([string]$OutputRoot = (Join-Path (Split-Path -Parent $MyInvocation.MyCommand.Path) 'backups'))
$ErrorActionPreference='Stop'; Set-StrictMode -Version 2
$root=Split-Path -Parent $MyInvocation.MyCommand.Path; Set-Location $root
function Invoke-DockerCompose {
  [CmdletBinding()]
  param(
    [Parameter(Mandatory=$true, Position=0)]
    [ValidateNotNullOrEmpty()]
    [string[]]$ComposeArguments
  )
  [string[]]$DockerArguments = @('compose','--project-name','andressa_v1') + $ComposeArguments
  & docker @DockerArguments
  $exitCode = $LASTEXITCODE
  if ($exitCode -ne 0) {
    throw "Docker Compose falhou (codigo $exitCode): docker $($DockerArguments -join ' ')"
  }
}
$stamp=Get-Date -Format 'yyyyMMdd-HHmmss'; $target=Join-Path $OutputRoot $stamp
New-Item -ItemType Directory -Force -Path $target | Out-Null
Invoke-DockerCompose -ComposeArguments @('exec','-T','backend','bench','--site','andressa-v1.localhost','backup','--with-files')
Invoke-DockerCompose -ComposeArguments @('cp','backend:/home/frappe/frappe-bench/sites/andressa-v1.localhost/private/backups/.',(Join-Path $target 'site-backups'))
Copy-Item '.env' (Join-Path $target '.env') -Force
Invoke-DockerCompose -ComposeArguments @('config') | Set-Content -Encoding UTF8 (Join-Path $target 'compose-resolved.yaml')
[string[]]$ImageInspectArguments = @('image','inspect','andressa-souza-arquiteta:1.0.0')
& docker @ImageInspectArguments | Set-Content -Encoding UTF8 (Join-Path $target 'image-inspect.json')
if($LASTEXITCODE -ne 0){throw 'Nao foi possivel inspecionar a imagem da V1.'}
Get-ChildItem -File -Recurse $target | Get-FileHash -Algorithm SHA256 | ForEach-Object { "$($_.Hash.ToLower())  $($_.Path.Substring($target.Length+1))" } | Set-Content -Encoding ASCII (Join-Path $target 'SHA256SUMS.txt')
Write-Host "Backup concluido: $target" -ForegroundColor Green
