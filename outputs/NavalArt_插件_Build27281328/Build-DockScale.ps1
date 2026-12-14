param(
    [string]$GameRoot = 'D:\STEAM\steamapps\common\NavalArt',
    [Parameter(Mandatory)][string]$Output
)

$ErrorActionPreference = 'Stop'
$managed = Join-Path $GameRoot 'NavalArt_Data\Managed'
$live = Join-Path $managed 'Assembly-CSharp.dll'
if ((Get-FileHash $live).Hash -ne '5410904738BD2C70280F010F5C6904A6E212307DDD6B06C75869C1109C2EE066') { throw 'Unexpected input build' }
$csc = 'C:/Windows/Microsoft.NET/Framework64/v4.0.30319/csc.exe'
$refs = @('mscorlib','System','System.Core','netstandard','UnityEngine.CoreModule','UnityEngine.PhysicsModule','UnityEngine','Assembly-CSharp') | ForEach-Object { '/r:' + (Join-Path $managed "$_.dll") }
$outputPath = [IO.Path]::GetFullPath($Output)
if ($outputPath -ieq [IO.Path]::GetFullPath($live)) { throw 'Build to a staging path' }
[IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($outputPath)) | Out-Null
$hookAssembly = Join-Path ([IO.Path]::GetDirectoryName($outputPath)) 'ScaleHooks.dll'
& $csc /nologo /noconfig /nostdlib /optimize+ /target:library $refs "/out:$hookAssembly" (Join-Path $PSScriptRoot "ScaleHooks.cs")
if ($LASTEXITCODE) {throw 'Hook compile failed'}
$workspace = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
Add-Type -Path (Join-Path $workspace 'work\tool_analysis_20261129\ilspycmd\tools\net8.0\any\Mono.Cecil.dll')
$resolver = [Mono.Cecil.DefaultAssemblyResolver]::new()
$resolver.AddSearchDirectory($managed)
$rp = [Mono.Cecil.ReaderParameters]::new()
$rp.AssemblyResolver = $resolver
$game = [Mono.Cecil.ModuleDefinition]::ReadModule($live,$rp)
$hooks = [Mono.Cecil.ModuleDefinition]::ReadModule($hookAssembly,$rp)
function ImportType($type) {
    $local = $game.GetType($type.FullName)
    if ($local) {return $local}
    return $game.ImportReference($type)
}
function ImportMethod($ref) {
    if ($ref -is [Mono.Cecil.GenericInstanceMethod]) {
        $instance = [Mono.Cecil.GenericInstanceMethod]::new((ImportMethod $ref.ElementMethod))
        foreach ($a in $ref.GenericArguments) { $instance.GenericArguments.Add((ImportType $a)) }
        return $instance
    }
    $local = $game.GetType($ref.DeclaringType.FullName)
    if ($local) {
        $found = @($local.Methods.Where({$_.FullName -ceq $ref.FullName}))
        if ($found.Count -ne 1) {throw "Missing method $ref"}
        return $found[0]
    }
    return $game.ImportReference($ref)
}
function GetMethod([string]$type,[string]$name) {
    $found = @($game.GetType($type).Methods.Where({$_.Name -ceq $name}))
    if ($found.Length -ne 1) {throw "Missing $type.$name"}
    return $found[0]
}
$helper = [Mono.Cecil.TypeDefinition]::new('', 'DockVolumeScale', [Mono.Cecil.TypeAttributes]'Abstract,Sealed,NotPublic,BeforeFieldInit', $game.TypeSystem.Object)
$game.Types.Add($helper)
foreach ($source in $hooks.GetType('DockVolumeScale').Methods) {
    $dest = [Mono.Cecil.MethodDefinition]::new($source.Name,$source.Attributes,(ImportType $source.ReturnType))
    $helper.Methods.Add($dest)
    foreach($par in $source.Parameters) { $dest.Parameters.Add([Mono.Cecil.ParameterDefinition]::new($par.Name,$par.Attributes,(ImportType $par.ParameterType))) }
    $dest.Body.InitLocals = $source.Body.InitLocals
    foreach($v in $source.Body.Variables){ $dest.Body.Variables.Add([Mono.Cecil.Cil.VariableDefinition]::new((ImportType $v.VariableType))) }
    $il = $dest.Body.GetILProcessor()
    $map = @{}
    foreach($ins in $source.Body.Instructions) {
        $copy = $il.Create([Mono.Cecil.Cil.OpCodes]::Nop)
        $copy.OpCode = $ins.OpCode
        $map[$ins.Offset] = $copy
        $il.Append($copy)
    }
    foreach($ins in $source.Body.Instructions) {
        $arg = $ins.Operand
        if ($arg -is [Mono.Cecil.Cil.Instruction]) {$arg = $map[$arg.Offset]}
        elseif ($arg -is [Mono.Cecil.Cil.VariableDefinition]) {$arg = $dest.Body.Variables[$arg.Index]}
        elseif ($arg -is [Mono.Cecil.MethodReference]) {$arg = ImportMethod $arg}
        elseif ($arg -is [Mono.Cecil.TypeReference]) {$arg = ImportType $arg}
        elseif ($arg -is [Mono.Cecil.ParameterDefinition]) {$arg = $dest.Parameters[$arg.Index]}
        elseif ($arg -is [Mono.Cecil.FieldReference]) {$arg = $game.ImportReference($arg)}
        $map[$ins.Offset].Operand = $arg
    }
}
$can = GetMethod 'Builder_Camera' 'CanVolumeScale'
$can.Body.Instructions.Clear()
$il = $can.Body.GetILProcessor()
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldarg_1)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Call,(GetMethod 'DockVolumeScale' 'CanUse'))
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
$start = GetMethod 'BuilderGroupScaler' 'OnDragStart'
$il = $start.Body.GetILProcessor()
$writes = @($start.Body.Instructions.Where({$_.Opcode.Code -eq 'Stfld' -and $_.Operand.Name -ceq 'startProperties'}))
if ($writes.Count -ne 2) {throw 'Expected two native geometry paths'}
$flag = $game.GetType('BuilderGroupScaler/PartSnapshot').Fields.Where({$_.Name -ceq 'canVolumeScale'})[0]
foreach ($write in $writes) {
    $addr = $write.Previous.Previous.Previous
    if ($addr.OpCode.Code -ne 'Ldloca_S') { throw "Snapshot local pattern changed at $write" }
    $set = $il.Create([Mono.Cecil.Cil.OpCodes]::Stfld,$flag)
    $il.InsertAfter($write,$set)
    $il.InsertAfter($write,$il.Create([Mono.Cecil.Cil.OpCodes]::Ldc_I4_0))
    $il.InsertAfter($write,$il.Create($addr.OpCode,[Mono.Cecil.Cil.VariableDefinition]$addr.Operand))
}
# Adding instructions can take an existing short branch outside its signed-byte span.
foreach($ins in $start.Body.Instructions) {
    if ($ins.OpCode.OperandType -eq 'ShortInlineBrTarget') {
        $longName = $ins.OpCode.Code.ToString() -replace '_S$',''
        $ins.OpCode = [Mono.Cecil.Cil.OpCodes].GetField($longName).GetValue($null)
    }
}
$target = GetMethod 'ZigEditor.VolumeScaleGizmo' 'GetTargetObject'
$meshCalls = @($target.Body.Instructions.Where({$_.Operand -is [Mono.Cecil.MethodReference] -and $_.Operand.Name -ceq 'HasMesh'}))
if ($meshCalls.Count -ne 2) {throw 'Target selection pattern changed'}
$meshCalls[0].Operand = GetMethod 'DockVolumeScale' 'IsTarget'
$bounds = GetMethod 'ZigEditor.VolumeScaleGizmo' 'UpdateTargetOOBB'
$query = @($bounds.Body.Instructions.Where({$_.Operand -is [Mono.Cecil.MethodReference] -and $_.Operand.Name -ceq 'GetWorldOrientedBox'}))
if ($query.Count -ne 1) {throw 'Bounds query changed'}
$query[0].Operand = GetMethod 'DockVolumeScale' 'GetBounds'
$update = GetMethod 'Builder_Camera' 'UpdateEditorGizmo'
$groupBounds = @($update.Body.Instructions.Where({$_.Operand -is [Mono.Cecil.MethodReference] -and $_.Operand.Name -ceq 'GetSelectObjectWorldBounds'}))
if ($groupBounds.Count -ne 1) {throw 'Group bounds query changed'}
$groupBounds[0].OpCode = [Mono.Cecil.Cil.OpCodes]::Call
$groupBounds[0].Operand = GetMethod 'DockVolumeScale' 'GetGroupBounds'
if ($game.AssemblyReferences.Name -contains 'ScaleHooks' -or $game.AssemblyReferences.Name -contains 'Assembly-CSharp') {throw 'Unexpected extra assembly dependency'}
$game.Write($outputPath)
$game.Dispose()
$hooks.Dispose()
Get-FileHash -LiteralPath $outputPath | Format-List Hash
