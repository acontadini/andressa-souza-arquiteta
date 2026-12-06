[CmdletBinding()]
param([string]$BackupDirectory)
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
if($BackupDirectory){
  $backup=(Resolve-Path $BackupDirectory).Path
  $siteBackup=Join-Path $backup 'site-backups'
  $sql=Get-ChildItem $siteBackup -Filter '*.sql.gz' | Sort-Object LastWriteTime -Descending | Select-Object -First 1
  $public=Get-ChildItem $siteBackup -Filter '*-files.tar' | Where-Object {$_.Name -notmatch 'private'} | Sort-Object LastWriteTime -Descending | Select-Object -First 1
  $private=Get-ChildItem $siteBackup -Filter '*-private-files.tar' | Sort-Object LastWriteTime -Descending | Select-Object -First 1
  if(-not $sql){throw 'Arquivo .sql.gz nao encontrado no backup.'}
  Write-Host 'Restaurando exclusivamente a instalacao V1...' -ForegroundColor Cyan
  Invoke-DockerCompose -ComposeArguments @('up','-d','db','redis-cache','redis-queue','backend')
  Invoke-DockerCompose -ComposeArguments @('cp',$sql.FullName,"backend:/tmp/$($sql.Name)")
  [string[]]$RestoreArguments=@('exec','-T','backend','bench','--site','andressa-v1.localhost','restore',"/tmp/$($sql.Name)",'--force')
  if($public){Invoke-DockerCompose -ComposeArguments @('cp',$public.FullName,"backend:/tmp/$($public.Name)");$RestoreArguments+=@('--with-public-files',"/tmp/$($public.Name)")}
  if($private){Invoke-DockerCompose -ComposeArguments @('cp',$private.FullName,"backend:/tmp/$($private.Name)");$RestoreArguments+=@('--with-private-files',"/tmp/$($private.Name)")}
  Invoke-DockerCompose -ComposeArguments $RestoreArguments
  Invoke-DockerCompose -ComposeArguments @('exec','-T','backend','bench','--site','andressa-v1.localhost','migrate')
  Invoke-DockerCompose -ComposeArguments @('up','-d')
  & (Join-Path $root 'verify.ps1')
  Write-Host 'Backup restaurado na V1. A instalacao anterior nao foi alterada.' -ForegroundColor Green
  exit 0
}
Write-Host 'Parando e removendo apenas os containers da V1; dados e volumes serao preservados...' -ForegroundColor Yellow
Invoke-DockerCompose -ComposeArguments @('down','--remove-orphans')
Write-Host 'Containers V1 removidos; volumes e dados preservados. Execute install.ps1 para reativar.' -ForegroundColor Green
