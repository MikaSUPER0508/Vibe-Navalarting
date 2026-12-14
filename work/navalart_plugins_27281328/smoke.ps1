param([Parameter(Mandatory)][string]$Player)
$ErrorActionPreference='Stop'
$data=Join-Path $Player 'NavalArt_Data'
$managed=Join-Path $data Managed
$csc='C:/Windows/Microsoft.NET/Framework64/v4.0.30319/csc.exe'
$refs=@('mscorlib','System','System.Core','System.Xml','netstandard','UnityEngine','UnityEngine.CoreModule','UnityEngine.PhysicsModule','UnityEngine.InputLegacyModule','Assembly-CSharp','UnityEngine.UI','UnityEngine.UIModule','Translation') | ForEach-Object {'/r:' + (Join-Path $managed "$_.dll")}
& $csc /nologo /noconfig /nostdlib /optimize+ /target:library $refs "/out:$managed\DockScaleSmoke.dll" "$PSScriptRoot\Smoke.cs"
if($LASTEXITCODE){throw 'Smoke compile failed'}
$sa=Get-Content 'D:/steam/steamapps/common/NavalArt/NavalArt_Data/ScriptingAssemblies.json' -Raw | ConvertFrom-Json
$sa.names+=@('DockScaleSmoke.dll'); $sa.types+=@(16)
[IO.File]::WriteAllText((Join-Path $data ScriptingAssemblies.json),($sa | ConvertTo-Json -Depth 8 -Compress))
$init=Get-Content 'D:/steam/steamapps/common/NavalArt/NavalArt_Data/RuntimeInitializeOnLoads.json' -Raw | ConvertFrom-Json
$entry=@{assemblyName='DockScaleSmoke';nameSpace='';className='DockScaleSmoke';methodName='Run';loadTypes=1;isUnityClass=$false}
$init.root=@($entry)+$init.root
[IO.File]::WriteAllText((Join-Path $data RuntimeInitializeOnLoads.json),($init | ConvertTo-Json -Depth 8 -Compress))
$p=Start-Process -FilePath (Join-Path $Player 'NavalArt.exe') -ArgumentList @('-batchmode','-nographics','-logFile',(Join-Path $PSScriptRoot 'unity-test.log')) -WorkingDirectory $Player -WindowStyle Hidden -PassThru
$p | Select-Object Id,ProcessName
