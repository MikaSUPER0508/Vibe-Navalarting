param([string]$Player = 'D:\NavalArt-plugin-verify-27281328')
$ErrorActionPreference = 'Stop'
$managed = Join-Path $Player 'NavalArt_Data\Managed'
$data = Join-Path $Player 'NavalArt_Data'
$csc = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'

$refs = @(
    'mscorlib', 'System', 'System.Core', 'System.Xml', 'netstandard',
    'UnityEngine', 'UnityEngine.CoreModule', 'UnityEngine.AssetBundleModule',
    'UnityEngine.PhysicsModule', 'UnityEngine.InputLegacyModule',
    'Assembly-CSharp', 'Mirror'
) | ForEach-Object { '/r:' + (Join-Path $managed "$_.dll") }
& $csc /nologo /noconfig /nostdlib /optimize+ /target:library $refs `
    "/out:$managed\Mk48Smoke.dll" (Join-Path $PSScriptRoot 'Mk48Smoke.cs')
if ($LASTEXITCODE) { throw 'Mk48Smoke compile failed' }

$sa = Get-Content (Join-Path $data 'ScriptingAssemblies.json') -Raw | ConvertFrom-Json
$names = @($sa.names | Where-Object { $_ -ne 'Mk48Smoke.dll' }) + 'Mk48Smoke.dll'
$types = @($sa.types)
while ($types.Count -lt $names.Count) { $types += 16 }
$sa.names = $names
$sa.types = @($types[0..($names.Count - 1)])
[IO.File]::WriteAllText((Join-Path $data 'ScriptingAssemblies.json'), ($sa | ConvertTo-Json -Depth 8 -Compress))

$initPath = Join-Path $data 'RuntimeInitializeOnLoads.json'
$init = Get-Content $initPath -Raw | ConvertFrom-Json
$entry = @{ assemblyName = 'Mk48Smoke'; nameSpace = ''; className = 'Mk48Smoke'; methodName = 'Run'; loadTypes = 1; isUnityClass = $false }
$init.root = @($entry) + @($init.root | Where-Object { $_.assemblyName -ne 'Mk48Smoke' })
[IO.File]::WriteAllText($initPath, ($init | ConvertTo-Json -Depth 8 -Compress))

$result = Join-Path $Player 'mk48-smoke.txt'
Remove-Item -LiteralPath $result -Force -ErrorAction SilentlyContinue
$log = Join-Path $PSScriptRoot 'unity-mk48-smoke.log'
Remove-Item -LiteralPath $log -Force -ErrorAction SilentlyContinue
$proc = Start-Process -FilePath (Join-Path $Player 'NavalArt.exe') `
    -ArgumentList @('-batchmode', '-nographics', '-logFile', $log) `
    -WorkingDirectory $Player -WindowStyle Hidden -PassThru
$deadline = (Get-Date).AddSeconds(120)
while (-not (Test-Path $result) -and (Get-Date) -lt $deadline -and -not $proc.HasExited) {
    Start-Sleep -Milliseconds 250
}
Start-Sleep -Milliseconds 300
if (-not $proc.HasExited) { $proc.Kill() }
if (Test-Path $result) { Get-Content $result } else { Write-Output 'NO RESULT FILE'; Get-Content $log -Tail 30 }
