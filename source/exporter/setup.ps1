# Gets CUE4Parse (the library that reads Fortnite's files) and builds the exporter.  Run once:  powershell -ExecutionPolicy Bypass -File setup.ps1
# A newer CUE4Parse after a Fortnite update:  setup.ps1 -Commit master
param([string]$Commit='7d38ec367ee22a43cdb01c76df539a33fa8a819b', [string]$Natives='1.2.2.202612')
$ErrorActionPreference='Stop'; Set-Location $PSScriptRoot
if(-not (Get-Command git -ErrorAction SilentlyContinue)){ throw 'git is missing: https://git-scm.com/downloads' }
if(-not (Get-Command dotnet -ErrorAction SilentlyContinue)){ throw '.NET SDK 10 is missing: https://dotnet.microsoft.com/download' }
if(-not (Test-Path CUE4Parse\.git)){ git init -q CUE4Parse; git -C CUE4Parse remote add origin https://github.com/FabianFG/CUE4Parse }
git -C CUE4Parse fetch -q --depth 1 origin $Commit; if($LASTEXITCODE){ throw 'could not download CUE4Parse' }
git -C CUE4Parse checkout -q -f FETCH_HEAD
# emotes with sound annotations (Rage Quit ...) can't be read without this; a newer CUE4Parse may have its own fix
git -C CUE4Parse apply --ignore-whitespace ..\cue4parse.patch; if($LASTEXITCODE){ Write-Host 'cue4parse.patch does not fit this version, going on without it' -ForegroundColor Yellow }
# its small C++ part (animation decompression) ready-made from the official package, so no C++ compiler is needed
if(-not (Test-Path native\CUE4Parse-Natives.dll)){
  New-Item -ItemType Directory -Force native | Out-Null; $z=Join-Path $env:TEMP 'cue4parse_pkg.zip'
  [Net.ServicePointManager]::SecurityProtocol='Tls12'; Invoke-WebRequest "https://github.com/FabianFG/CUE4Parse/releases/download/$Natives/CUE4Parse.$Natives.nupkg" -OutFile $z -UseBasicParsing
  Add-Type -AssemblyName System.IO.Compression.FileSystem; $a=[IO.Compression.ZipFile]::OpenRead($z)
  $e=$a.Entries | Where-Object { $_.Name -eq 'CUE4Parse-Natives.dll' } | Select-Object -First 1; [IO.Compression.ZipFileExtensions]::ExtractToFile($e,(Join-Path $PWD 'native\CUE4Parse-Natives.dll'),$true); $a.Dispose(); Remove-Item $z
}
dotnet build -c Release; if($LASTEXITCODE){ throw 'build failed' }
Write-Host "`nDone: exporter\bin\Release\net10.0\FortniteExport.exe" -ForegroundColor Green
