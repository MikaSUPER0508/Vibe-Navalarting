param(
    [string]$GameRoot = 'D:\STEAM\steamapps\common\NavalArt',
    [Parameter(Mandatory)][string]$BepInExCore
)

$ErrorActionPreference = 'Stop'
$managed = Join-Path $GameRoot 'NavalArt_Data\Managed'
$csc = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$references = @(
    'mscorlib', 'System', 'System.Core', 'netstandard', 'Assembly-CSharp', 'Mirror',
    'UnityEngine', 'UnityEngine.CoreModule', 'UnityEngine.PhysicsModule',
    'UnityEngine.InputLegacyModule', 'UnityEngine.UI', 'UnityEngine.UIModule',
    'UnityEngine.IMGUIModule', 'UnityEngine.TextRenderingModule'
) | ForEach-Object { '/r:' + (Join-Path $managed "$_.dll") }
$references += '/r:' + (Join-Path $BepInExCore 'BepInEx.dll')
$references += '/r:' + (Join-Path $BepInExCore '0Harmony.dll')
$output = Join-Path $PSScriptRoot 'NavalArtGuidedTorpedo.dll'
$source = Join-Path $PSScriptRoot 'GuidedTorpedo.cs'
& $csc /nologo /noconfig /nostdlib /optimize+ /target:library $references "/out:$output" $source
if ($LASTEXITCODE) { throw 'Guided torpedo compilation failed' }
Get-FileHash -LiteralPath $output
