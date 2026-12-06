[CmdletBinding()]
param([switch]$SkipBrowserTests)
$ErrorActionPreference='Stop'; Set-StrictMode -Version 2
Set-Location (Split-Path -Parent $MyInvocation.MyCommand.Path)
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
Write-Host 'Validando containers...' -ForegroundColor Cyan
Invoke-DockerCompose -ComposeArguments @('ps')
Write-Host 'Validando aplicacao e configuracao...' -ForegroundColor Cyan
Invoke-DockerCompose -ComposeArguments @('exec','-T','backend','bench','--site','andressa-v1.localhost','doctor')
Invoke-DockerCompose -ComposeArguments @('exec','-T','backend','bench','--site','andressa-v1.localhost','execute','andressa_studio.tests.smoke.run')
if(-not $SkipBrowserTests){
  Write-Host 'Abrindo Chromium e validando telas reais...' -ForegroundColor Cyan
  Invoke-DockerCompose -ComposeArguments @('--profile','test','run','--rm','ui-tests')
}
Write-Host 'V1.0 validada com sucesso.' -ForegroundColor Green
