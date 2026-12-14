param([Parameter(Mandatory=$true)][string]$ShipFile,[Parameter(Mandatory=$true)][string]$OutputFile)
$ErrorActionPreference='Stop'
$managed='D:\STEAM\steamapps\common\NavalArt\NavalArt_Data\Managed'
foreach($lib in @('UnityEngine.SharedInternalsModule.dll','UnityEngine.CoreModule.dll','UnityEngine.dll','Assembly-CSharp.dll')) {
    [System.Runtime.Loader.AssemblyLoadContext]::Default.LoadFromAssemblyPath((Join-Path $managed $lib)) | Out-Null
}
$xml=[System.Xml.XmlDocument]::new()
$xml.Load($ShipFile)
$inv=[System.Globalization.CultureInfo]::InvariantCulture
$writer=[System.IO.StreamWriter]::new($OutputFile)
$normalWriter=[System.IO.StreamWriter]::new($OutputFile+'.normals')
try {
    foreach($part in $xml.SelectNodes("/root/ship/part[@id='1669']")) {
        $id=$part.GetAttribute('instanceId')
        $document=$null
        $why=''
        if(-not [AdvancedHullDesignCodec]::TryReadXmlNode($part['advancedHullDesign'],[ref]$document,[ref]$why)){throw "$id decode $why"}
        $mesh=$null
        if(-not [AdvancedHullSplineEvaluator]::TryEvaluate($document,[ref]$mesh,[ref]$why) -or -not $mesh.HasSurface){throw "$id mesh $why"}
        $verts=$mesh.SamplePositions.ToArray()
        $faces=$mesh.Faces.ToArray()
        $writer.WriteLine("part $id $($verts.Length) $($faces.Length)")
        foreach($v in $verts) {$writer.WriteLine('v '+$v.x.ToString('R',$inv)+' '+$v.y.ToString('R',$inv)+' '+$v.z.ToString('R',$inv))}
        foreach($f in $faces) {$writer.WriteLine("f $($f.A) $($f.B) $($f.C) $([int]$f.Kind)")}
        $normals=$mesh.CornerNormals.ToArray()
        $normalWriter.WriteLine("$id $($normals.Length)")
        foreach($v in $normals) {$normalWriter.WriteLine($v.x.ToString('R',$inv)+' '+$v.y.ToString('R',$inv)+' '+$v.z.ToString('R',$inv))}
        Write-Output "$id accepted by installed game's managed codec and spline evaluator ($($verts.Length) vertices, $($faces.Length) faces)"
    }
} finally {
    $writer.Dispose()
    $normalWriter.Dispose()
}
