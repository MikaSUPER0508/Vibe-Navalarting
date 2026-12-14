param([string]$TypeName,[string]$MethodPattern='snap|save|load|GUI|init|awake|start|onEnable|constructor|\.ctor|build')
$ErrorActionPreference='Stop'
$managed='D:\STEAM\steamapps\common\NavalArt\NavalArt_Data\Managed'
foreach($f in (Get-ChildItem -LiteralPath $managed -Filter '*.dll')) {
    if ($f.Name -notmatch '^(System|mscorlib|netstandard|Mono\.|Assembly-CSharp)') {
        try { [System.Runtime.Loader.AssemblyLoadContext]::Default.LoadFromAssemblyPath($f.FullName) | Out-Null } catch {}
    }
}
$a=[System.Runtime.Loader.AssemblyLoadContext]::Default.LoadFromAssemblyPath((Join-Path $managed 'Assembly-CSharp.dll'))
try { $types=$a.GetTypes() } catch [System.Reflection.ReflectionTypeLoadException] { $types=$_.Exception.Types | Where-Object { $null -ne $_ } }
$flags=[Reflection.BindingFlags]'Instance,Static,Public,NonPublic,DeclaredOnly'
if(!$TypeName) {
    foreach($t in $types) {
        try {
            $fields=$t.GetFields($flags) | Where-Object Name -Match '^boundarySnap|^snapTolerance$|snapHullList|snapVertexEdit'
            $methods=$t.GetMethods($flags) | Where-Object Name -Match 'SetBoundarySnap|SnapSurroundingHulls|DetectNearbySnapHulls|SnapTolerance'
            if($fields -or $methods) {
                [pscustomobject]@{Type=$t.FullName;Fields=($fields | ForEach-Object {"$($_.FieldType.Name) $($_.Name)"}) -join '; ';Methods=($methods | ForEach-Object ToString) -join '; '}
            }
       } catch {}
    }
    return
}

# Disassemble only the named local tool to locate the numeric setting and its storage.
$codes=@{}
foreach($field in [Reflection.Emit.OpCodes].GetFields([Reflection.BindingFlags]'Public,Static')) {
    $op=$field.GetValue($null)
    $codes[([int]$op.Value -band 0xffff)]=$op
}
$t=$types | Where-Object FullName -eq $TypeName | Select-Object -First 1
if(-not $t) {throw "Type not found: $TypeName"}
foreach($f in $t.GetFields($flags)) { "field $($f.FieldType) $($f.Name)" }
$methods=$t.GetMethods($flags)+$t.GetConstructors($flags)
foreach($method in $methods) {
    if($method.Name -notmatch $MethodPattern) { continue }
    $b=$method.GetMethodBody()
    if($null -eq $b){continue}
    $il=$b.GetILAsByteArray()
    "method $method"
    for($i=0;$i -lt $il.Length;) {
        $ip=$i
        $code=[int]$il[$i]; $i++
        if($code -eq 0xfe){$code=0xfe00 -bor [int]$il[$i];$i++}
        $op=$codes[$code];$operand='';$length=0
        switch($op.OperandType.ToString()) {
            'InlineNone' {}
            'ShortInlineI' { $length=1;$operand=[int]$il[$i];if($operand -gt 127){$operand-=256} }
            'ShortInlineVar' { $length=1;$operand=$il[$i] }
            'ShortInlineBrTarget' { $length=1;$j=[int]$il[$i];if($j -gt 127){$j-=256};$operand=$i+1+$j }
            'InlineVar' { $length=2;$operand=[BitConverter]::ToUInt16($il,$i) }
            'InlineI' { $length=4;$operand=[BitConverter]::ToInt32($il,$i) }
            'InlineBrTarget' { $length=4;$operand=$i+4+[BitConverter]::ToInt32($il,$i) }
            'ShortInlineR' { $length=4;$operand=[BitConverter]::ToSingle($il,$i) }
            'InlineR' { $length=8;$operand=[BitConverter]::ToDouble($il,$i) }
            'InlineI8' { $length=8;$operand=[BitConverter]::ToInt64($il,$i) }
            'InlineSwitch' { $n=[BitConverter]::ToInt32($il,$i);$length=4+4*$n;$operand="$n options" }
            'InlineString' { $length=4;$operand=$a.ManifestModule.ResolveString([BitConverter]::ToInt32($il,$i)) }
            {$_ -in @('InlineMethod','InlineType','InlineTok','InlineField','InlineSig')} {
                $length=4;$token=[BitConverter]::ToInt32($il,$i)
                try {
                    $member=$a.ManifestModule.ResolveMember($token)
                    $operand="$($member.DeclaringType.FullName)::$member"
                } catch { $operand='token '+$token }
            }
            default {throw "Operand $($op.OperandType) at $ip"}
        }
        '{0,5} {1,-15} {2}' -f $ip,$op.Name,$operand
        $i+=$length
    }
}
