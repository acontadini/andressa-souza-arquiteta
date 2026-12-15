[CmdletBinding()]
param(
  [string]$InstallRoot = (Join-Path $HOME 'Andressa-Souza-Arquiteta-V1'),
  [switch]$SkipBrowserTests
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

function Step([string]$Text) { Write-Host "`n==> $Text" -ForegroundColor Cyan }
function Require-Command([string]$Name) { if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) { throw "Comando obrigatorio nao encontrado: $Name" } }
function New-Secret([int]$Length = 28) {
  $bytes = New-Object byte[] $Length
  $rng = [Security.Cryptography.RandomNumberGenerator]::Create(); $rng.GetBytes($bytes); $rng.Dispose()
  $alphabet = 'abcdefghijkmnopqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789!@#%_-'
  -join ($bytes | ForEach-Object { $alphabet[$_ % $alphabet.Length] })
}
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

$source = Split-Path -Parent $MyInvocation.MyCommand.Path
$sourceResolved = (Resolve-Path $source).Path
$installResolved = if (Test-Path $InstallRoot) { (Resolve-Path $InstallRoot).Path } else { $InstallRoot }
if ($sourceResolved -ne $installResolved) {
  Step "Copiando baseline unica para $InstallRoot"
  New-Item -ItemType Directory -Force -Path $InstallRoot | Out-Null
  Get-ChildItem -LiteralPath $source -Force | Where-Object { $_.Name -notin @('.env','backups','artifacts','.install-state.json','.git','.github') } | ForEach-Object {
    Copy-Item -LiteralPath $_.FullName -Destination $InstallRoot -Recurse -Force
  }
}
Set-Location $InstallRoot

if (-not (Test-Path '.env')) {
  $dbPassword = New-Secret 32
  $adminPassword = New-Secret 28
  $operatorPassword = New-Secret 24
  $envText = @"
COMPOSE_PROJECT_NAME=andressa_v1
ERPNEXT_VERSION=v15.128.0
CUSTOM_IMAGE=andressa-souza-arquiteta
CUSTOM_TAG=1.2.9
SITE_NAME=andressa-v1.localhost
HTTP_PORT=8091
DB_ROOT_PASSWORD=$dbPassword
ADMIN_PASSWORD=$adminPassword
OPERATOR_EMAIL=andressa@local.test
OPERATOR_PASSWORD=$operatorPassword
TIMEZONE=America/Sao_Paulo
"@
  [IO.File]::WriteAllText((Join-Path $InstallRoot '.env'), $envText, (New-Object Text.UTF8Encoding($false)))
} else {
  Step 'Arquivo .env existente encontrado; credenciais, banco e volumes serao preservados'
}

$envMap = @{}
Get-Content '.env' | Where-Object { $_ -match '^[A-Z0-9_]+=' } | ForEach-Object { $p=$_.Split('=',2); $envMap[$p[0]]=$p[1] }
$requiredEnv = @('ERPNEXT_VERSION','CUSTOM_IMAGE','CUSTOM_TAG','SITE_NAME','HTTP_PORT','DB_ROOT_PASSWORD','ADMIN_PASSWORD','OPERATOR_EMAIL','OPERATOR_PASSWORD')
$missingEnv = @($requiredEnv | Where-Object { -not $envMap.ContainsKey($_) -or [string]::IsNullOrWhiteSpace($envMap[$_]) })
if ($missingEnv.Count -gt 0) {
  throw "Arquivo .env incompleto. Preencha as variaveis obrigatorias: $($missingEnv -join ', ')"
}
$credentialKeys = @('DB_ROOT_PASSWORD','ADMIN_PASSWORD','OPERATOR_PASSWORD')
$placeholderEnv = @($credentialKeys | Where-Object { $envMap[$_] -eq 'GENERATED_BY_INSTALLER' })
if ($placeholderEnv.Count -gt 0) {
  throw "Arquivo .env contem valores de exemplo em: $($placeholderEnv -join ', '). Execute o instalador para gerar credenciais ou substitua os valores."
}
if ($envMap['HTTP_PORT'] -notmatch '^\d{1,5}$' -or [int]$envMap['HTTP_PORT'] -lt 1 -or [int]$envMap['HTTP_PORT'] -gt 65535) {
  throw 'HTTP_PORT no arquivo .env deve ser um numero entre 1 e 65535.'
}
$adminPassword = $envMap['ADMIN_PASSWORD']; $operatorPassword = $envMap['OPERATOR_PASSWORD']

Step 'Validando pre-requisitos'
Require-Command docker
[string[]]$DockerVersionArguments = @('version')
& docker @DockerVersionArguments | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'Docker Desktop nao esta disponivel. Abra o Docker Desktop e execute novamente.' }
[string[]]$ComposeVersionArguments = @('compose','version')
& docker @ComposeVersionArguments | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'Docker Compose v2 nao esta disponivel.' }

[string[]]$ExistingContainerArguments = @('compose','--project-name','andressa_v1','ps','-a','-q')
$existingContainers = @(& docker @ExistingContainerArguments)
if ($LASTEXITCODE -ne 0) { throw 'Nao foi possivel verificar os containers existentes da V1. Nenhuma alteracao foi iniciada.' }
$hadExistingContainers = $existingContainers.Count -gt 0

try {
  Step 'Construindo a imagem imutavel da V1.0'
  Invoke-DockerCompose -ComposeArguments @('build','--pull')

  Step 'Criando ou reutilizando o banco da V1 em volumes isolados'
  Invoke-DockerCompose -ComposeArguments @('up','-d','db','redis-cache','redis-queue')
  Invoke-DockerCompose -ComposeArguments @('run','--rm','configurator')
  Invoke-DockerCompose -ComposeArguments @('run','--rm','create-site')

  Step 'Iniciando aplicacao'
  Invoke-DockerCompose -ComposeArguments @('up','-d','backend','websocket','queue-short','queue-long','scheduler','frontend')

  Step 'Aguardando a aplicacao responder'
  $ready = $false
  for ($i=0; $i -lt 60; $i++) {
    try {
      $response = Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8091/api/method/ping' -Headers @{Host='andressa-v1.localhost'} -TimeoutSec 5
      if ($response.StatusCode -eq 200) { $ready=$true; break }
    } catch { Start-Sleep -Seconds 5 }
  }
  if (-not $ready) { throw 'A aplicacao nao respondeu em ate cinco minutos.' }

  Step 'Executando smoke tests do Frappe'
  Invoke-DockerCompose -ComposeArguments @('exec','-T','backend','bench','--site','andressa-v1.localhost','execute','andressa_studio.tests.smoke.run')

  if (-not $SkipBrowserTests) {
    Step 'Executando testes reais de tela em Chromium'
    Invoke-DockerCompose -ComposeArguments @('--profile','test','run','--rm','ui-tests')
  }

  $state = [ordered]@{ version='1.2.9'; installer_revision='1.2.9'; installed_at=(Get-Date).ToString('o'); project='andressa_v1'; site='andressa-v1.localhost'; port=8091; browser_tests=(-not $SkipBrowserTests) }
  $state | ConvertTo-Json | Set-Content -Encoding UTF8 '.install-state.json'
  Step 'Instalacao concluida e validada'
  Write-Host 'URL: http://localhost:8091/app/andressa-inicio' -ForegroundColor Green
  Write-Host "Usuaria operacional: $($envMap['OPERATOR_EMAIL'])"
  Write-Host "Senha operacional: $operatorPassword"
  Write-Host 'Administrador: Administrator'
  Write-Host "Senha do administrador: $adminPassword"
  Write-Host 'A instalacao anterior e os volumes existentes nao foram alterados.' -ForegroundColor Green
  Start-Process 'http://localhost:8091/app/andressa-inicio'
} catch {
  Write-Host "`nFalha: $($_.Exception.Message)" -ForegroundColor Red
  New-Item -ItemType Directory -Force -Path 'artifacts' | Out-Null
  try { Invoke-DockerCompose -ComposeArguments @('logs','--no-color','--tail','300') | Set-Content -Encoding UTF8 'artifacts\install-failure.log' } catch {}
  if (-not $hadExistingContainers) {
    try { Invoke-DockerCompose -ComposeArguments @('down','--remove-orphans') | Out-Null } catch {}
    Write-Host 'Containers criados por esta tentativa foram removidos; volumes foram preservados.' -ForegroundColor Yellow
  } else {
    Write-Host 'A instalacao V1 existente foi preservada; nenhum container ou volume foi removido.' -ForegroundColor Yellow
  }
  throw
}
