param([string]$Types,[string]$Methods)
$path='D:/STEAM/steamapps/common/NavalArt/NavalArt_Data/Managed/Assembly-CSharp.dll'
$stream=[IO.File]::OpenRead($path)
$pe=[System.Reflection.PortableExecutable.PEReader]::new($stream)
$md=[System.Reflection.Metadata.PEReaderExtensions]::GetMetadataReader($pe)
$mt=[System.Reflection.Metadata.Ecma335.MetadataTokens]
$ops=@{}
foreach($f in [Reflection.Emit.OpCodes].GetFields()){ $o=$f.GetValue($null); $ops[([int]$o.Value -band 65535)]=$o }
function TokenName([int]$token){
 $rid=$token -band 16777215
 try{
 switch ($token -shr 24){
  4 {return $md.GetString($md.GetFieldDefinition($mt::FieldDefinitionHandle($rid)).Name)}
  6 {return $md.GetString($md.GetMethodDefinition($mt::MethodDefinitionHandle($rid)).Name)}
  10 {return $md.GetString($md.GetMemberReference($mt::MemberReferenceHandle($rid)).Name)}
  112 {return $md.GetUserString($mt::UserStringHandle($rid))}
  default{return ('0x{0:X8}' -f $token)}
 }
 } catch { return ('0x{0:X8}' -f $token) }
}
$targets=@{}
foreach($h in $md.TypeDefinitions){
 $t=$md.GetTypeDefinition($h);$n=$md.GetString($t.Name)
 if($n -notmatch '^PartAttribute$|^AdjustableHull$'){continue}
 foreach($mh in $t.GetMethods()){
  $m=$md.GetMethodDefinition($mh);$k=$md.GetString($m.Name)
  if($k -match '^GetWeight$|^TryGetWorldCenterOfMass$|^ArmorEquivalentDensity$'){
   $row=[System.Reflection.Metadata.Ecma335.MetadataTokens]::GetRowNumber([System.Reflection.Metadata.EntityHandle]$mh)
   $targets[($row -bor 0x06000000)]=$k
  }
 }
 foreach($fh in $t.GetFields()){
  $f=$md.GetFieldDefinition($fh);$k=$md.GetString($f.Name)
  if($k -eq 'armor'){
   $row=[System.Reflection.Metadata.Ecma335.MetadataTokens]::GetRowNumber([System.Reflection.Metadata.EntityHandle]$fh)
   $targets[($row -bor 0x04000000)]='armor field write'
  }
 }
}
foreach($h in $md.TypeDefinitions){
 $t=$md.GetTypeDefinition($h);$n=$md.GetString($t.Name)
 if($n -notmatch $Types){continue}
 foreach($mh in $t.GetMethods()){
  $m=$md.GetMethodDefinition($mh);$k=$md.GetString($m.Name)
  if($m.RelativeVirtualAddress -eq 0 -or $k -notmatch $Methods){continue}
  $b=[System.Reflection.Metadata.PEReaderExtensions]::GetMethodBody($pe,$m.RelativeVirtualAddress).GetILBytes()
  $matches=@(for($i=0;$i -lt $b.Length-4;$i++){
    if([int]$b[$i] -notin (0x28,0x6F,0x7D)){continue}
    $token=[BitConverter]::ToInt32($b,$i+1)
    if($targets.ContainsKey($token)){$targets[$token]+' @'+$i}
  })
  if($matches.Count){"$n.$k $($b.Length) $($matches -join ', ') "}
 }
}
