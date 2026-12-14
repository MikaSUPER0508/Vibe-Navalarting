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
foreach($handle in $md.TypeDefinitions){
 $t=$md.GetTypeDefinition($handle)
 $n=$md.GetString($t.Name)
 if($n -notmatch $Types){continue}
 foreach($m in $t.GetMethods()){
  $d=$md.GetMethodDefinition($m); $s=$md.GetString($d.Name)
  if($s -notmatch $Methods -or $d.RelativeVirtualAddress -eq 0){continue}
  $body=[System.Reflection.Metadata.PEReaderExtensions]::GetMethodBody($pe,$d.RelativeVirtualAddress)
  $b=$body.GetILBytes()
  "$n.$s ($($b.Length) B)"
  if($b.Length -gt 9000){continue}
  for($i=0;$i -lt $b.Length;){
   $loc=$i; $c=[int]$b[$i++]
   if($c -eq 254){$c=0xFE00 -bor $b[$i++]}
   $o=$ops[$c]
   if($null -eq $o){throw "Unknown op $c"}
   $value=''
   switch -Regex ([string]$o.OperandType){
    '^InlineNone$' {break}
    '^ShortInlineI$' {$value=[int]$b[$i++];if($value -gt 127){$value-=256}}
    '^ShortInlineVar$' {$value=[int]$b[$i++]}
    '^ShortInlineBrTarget$' {$j=[int]$b[$i++]; if($j -gt 127){$j-=256};$value='->'+($i+$j)}
    '^InlineVar$' {$value=[BitConverter]::ToInt16($b,$i);$i+=2}
    '^InlineBrTarget$' {$j=[BitConverter]::ToInt32($b,$i);$i+=4;$value='->'+($i+$j)}
    '^InlineSwitch$' {$j=[BitConverter]::ToInt32($b,$i);$i+=4+4*$j;$value="cases $j"}
    '^ShortInlineR$' {$value=[BitConverter]::ToSingle($b,$i);$i+=4}
    '^InlineR$' {$value=[BitConverter]::ToDouble($b,$i);$i+=8}
    '^InlineI8$' {$value=[BitConverter]::ToInt64($b,$i);$i+=8}
    '^InlineI$' {$value=[BitConverter]::ToInt32($b,$i);$i+=4}
    '^Inline(Field|Method|Type|Tok|String|Sig)$' {$value=TokenName ([BitConverter]::ToInt32($b,$i));$i+=4}
    default {throw $o.OperandType}
   }
   '{0,4} {1,-16} {2}' -f $loc,$o.Name,$value
  }
 }
}


