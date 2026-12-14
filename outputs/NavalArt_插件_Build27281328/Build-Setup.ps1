param([string]$GameRoot = 'D:\STEAM\steamapps\common\NavalArt')

$ErrorActionPreference = 'Stop'
$workspace = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$work = Join-Path $workspace 'work\navalart_plugins_27281328'
$loader = Join-Path $work 'loader'
$core = Join-Path $loader 'BepInEx\core'
$managed = Join-Path $GameRoot 'NavalArt_Data\Managed'
$csc = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$geometry = Join-Path $work 'DockScaleGeometry.dll'
$patcher = Join-Path $work 'NavalArtDockScale.dll'
$payload = Join-Path $work 'NavalArtPayload.zip'
$setup = Join-Path $PSScriptRoot 'NavalArt-Plugins-Setup.exe'

$references = @(
    'mscorlib', 'System', 'System.Core', 'netstandard', 'UnityEngine.CoreModule',
    'UnityEngine.PhysicsModule', 'UnityEngine', 'Assembly-CSharp'
) | ForEach-Object { '/r:' + (Join-Path $managed "$_.dll") }
& $csc /nologo /noconfig /nostdlib /optimize+ /target:library $references "/out:$geometry" (Join-Path $PSScriptRoot 'ScaleHooks.cs')
if ($LASTEXITCODE) { throw 'Dock geometry compilation failed' }
& $csc /nologo /optimize+ /target:library "/r:$core\BepInEx.dll" "/r:$core\Mono.Cecil.dll" "/resource:$geometry,DockScaleGeometry" "/out:$patcher" (Join-Path $PSScriptRoot 'DockScalePatcher.cs')
if ($LASTEXITCODE) { throw 'Dock preloader compilation failed' }
& (Join-Path $PSScriptRoot 'Build-BattleLead.ps1') -GameRoot $GameRoot -BepInExCore $core

Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
$payloadFile = [IO.File]::Open($payload, [IO.FileMode]::Create)
$zip = [IO.Compression.ZipArchive]::new($payloadFile, [IO.Compression.ZipArchiveMode]::Create)
try {
    foreach ($name in @('winhttp.dll','doorstop_config.ini','.doorstop_version')) {
        [IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, (Join-Path $loader $name), $name) | Out-Null
    }
    foreach ($file in (Get-ChildItem -LiteralPath $core -File)) {
        [IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, $file.FullName, ('BepInEx/core/' + $file.Name)) | Out-Null
    }
    [IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, $patcher, 'BepInEx/patchers/NavalArtDockScale.dll') | Out-Null
    $lead = Join-Path $PSScriptRoot 'NavalArtBattleLead.dll'
    [IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, $lead, 'BepInEx/plugins/NavalArtBattleLead.dll') | Out-Null
    $notice = $zip.CreateEntry('BepInEx/NOTICE.txt')
    $writer = [IO.StreamWriter]::new($notice.Open())
    try {
        $writer.WriteLine('BepInEx 5.4.23.6 and the loader files from its official Windows x64 release:')
        $writer.WriteLine('https://github.com/BepInEx/BepInEx/releases/tag/v5.4.23.6')
        $writer.WriteLine('https://github.com/NeighTools/UnityDoorstop')
        $writer.WriteLine()
        $writer.Write([IO.File]::ReadAllText((Join-Path $work 'BepInEx-LICENSE.txt')))
    } finally { $writer.Dispose() }
} finally {
    $zip.Dispose()
}

$framework = Split-Path $csc -Parent
& $csc /nologo /optimize+ /target:exe /platform:x64 "/r:$framework\System.IO.Compression.dll" /r:System.Windows.Forms.dll "/resource:$payload,NavalArtPayload" "/out:$setup" (Join-Path $PSScriptRoot 'Setup.cs')
if ($LASTEXITCODE) { throw 'One-click installer compilation failed' }
Get-FileHash -LiteralPath $setup | Format-List Hash,Path
