param(
    [string]$Player = 'D:\NavalArt-plugin-verify-27281328',
    [Parameter(Mandatory)][string]$PluginDll
)
$ErrorActionPreference = 'Stop'
$managed = Join-Path $Player 'NavalArt_Data\Managed'
$data = Join-Path $Player 'NavalArt_Data'
$csc = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'

Copy-Item -LiteralPath $PluginDll -Destination (Join-Path $Player 'BepInEx\plugins\NavalArtConsumables.dll') -Force

$refs = @(
    'mscorlib', 'System', 'System.Core', 'System.Xml', 'netstandard',
    'UnityEngine.ImageConversionModule','UnityEngine', 'UnityEngine.CoreModule', 'UnityEngine.PhysicsModule',
    'UnityEngine.InputLegacyModule', 'UnityEngine.UI', 'UnityEngine.UIModule',
    'UnityEngine.IMGUIModule', 'UnityEngine.TextRenderingModule',
    'Assembly-CSharp', 'Mirror'
) | ForEach-Object { '/r:' + (Join-Path $managed "$_.dll") }
& $csc /nologo /noconfig /nostdlib /optimize+ /target:library $refs `
    "/out:$managed\ConsumablesSmoke.dll" (Join-Path $PSScriptRoot 'ConsumablesSmoke.cs')
if ($LASTEXITCODE) { throw 'ConsumablesSmoke compile failed' }

$sa = Get-Content (Join-Path $data 'ScriptingAssemblies.json') -Raw | ConvertFrom-Json
$names = @($sa.names | Where-Object { $_ -ne 'ConsumablesSmoke.dll' }) + 'ConsumablesSmoke.dll'
$types = @($sa.types)
while ($types.Count -lt $names.Count) { $types += 16 }
$sa.names = $names
$sa.types = @($types[0..($names.Count - 1)])
[IO.File]::WriteAllText((Join-Path $data 'ScriptingAssemblies.json'), ($sa | ConvertTo-Json -Depth 8 -Compress))

$initPath = Join-Path $data 'RuntimeInitializeOnLoads.json'
$init = Get-Content $initPath -Raw | ConvertFrom-Json
$entry = @{ assemblyName = 'ConsumablesSmoke'; nameSpace = ''; className = 'ConsumablesSmoke'; methodName = 'Run'; loadTypes = 1; isUnityClass = $false }
$init.root = @($entry) + @($init.root | Where-Object { $_.assemblyName -notin @('ConsumablesSmoke','BattleLeadSmoke','Mk48Smoke','GuidedTorpedoSmoke') })
[IO.File]::WriteAllText($initPath, ($init | ConvertTo-Json -Depth 8 -Compress))

$result = Join-Path $Player 'consumables-smoke.txt'
Remove-Item -LiteralPath $result -Force -ErrorAction SilentlyContinue
Copy-Item 'D:/STEAM/steamapps/common/NavalArt/BepInEx/config/local.navalart.consumables.cfg' -Destination (Join-Path $Player 'BepInEx/config/local.navalart.consumables.cfg') -Force
$log = Join-Path $PSScriptRoot 'unity-consumables-smoke.log'
Remove-Item -LiteralPath $log -Force -ErrorAction SilentlyContinue
$proc = Start-Process -FilePath (Join-Path $Player 'NavalArt.exe') `
    -ArgumentList @('-batchmode', '-screen-width','960','-screen-height','600', '-logFile', $log) `
    -WorkingDirectory $Player -WindowStyle Hidden -PassThru
$deadline = (Get-Date).AddSeconds(120)
while (-not (Test-Path $result) -and (Get-Date) -lt $deadline -and -not $proc.HasExited) {
    Start-Sleep -Milliseconds 250
}
Start-Sleep -Milliseconds 300
if (-not $proc.HasExited) { $proc.Kill() }
if (Test-Path $result) { Get-Content $result } else { Write-Output 'NO RESULT FILE'; Get-Content $log -Tail 30 }