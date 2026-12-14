$ErrorActionPreference='Stop'
$lib="D:/STEAM/steamapps/common/NavalArt/NavalArt_Data/Managed/Assembly-CSharp.dll"
$assembly=[Reflection.Assembly]::LoadFrom($lib)
$method=$assembly.GetType("ShipDisplacement").GetMethod("BuildFromParts",[Reflection.BindingFlags]"Static,NonPublic")
$method.ToString()
$code=Get-Content -Raw ../navalart_plugins_27281328/inspect/ShipDisplacement.cs
$stub=@"
namespace UnityEngine {
 public struct Vector2 { public float x,y; public Vector2(float a,float b){x=a;y=b;} }
 public struct Vector3 {public float x,y,z;}
 public struct Bounds {public Vector3 center,extents;}
 public struct Matrix4x4 {public float m10,m11,m12; public Vector3 MultiplyPoint3x4(Vector3 v){return v;}}
 public static class Mathf {
 public static float Max(float a,float b)=>Math.Max(a,b);
 public static float Abs(float a)=>Math.Abs(a);
 public static float Clamp(float a,float b,float c)=>Math.Max(b,Math.Min(c,a));
 public static float Lerp(float a,float b,float f)=>a+(b-a)*Clamp(f,0,1);
 }
 public struct Keyframe {public float time,value,inTangent,outTangent;public Keyframe(float a,float b){time=a;value=b;inTangent=outTangent=0;}}
 public class AnimationCurve {Keyframe[] k; public AnimationCurve(Keyframe[] a){k=a;} public int length=>k.Length;public Keyframe this[int i]=>k[i];}
}
public interface IPartDisplacementCurve {int Count{get;}float GetHeight(int i);double Evaluate(float h);}
public static class DockCheck {
 public static float Run(string path,float mass,float vol){
 var rows=new List<ShipDisplacement.PartVolume>();
 float min=0,max=0;
 foreach(var line in System.IO.File.ReadLines(path)){
 var f=Array.ConvertAll(line.Split(' '),v=>float.Parse(v,System.Globalization.CultureInfo.InvariantCulture));
 var b=new Bounds{center=new Vector3{y=(f[0]+f[1])/2},extents=new Vector3{y=(f[1]-f[0])/2}};
 var part=new ShipDisplacement.PartVolume(b,new Matrix4x4{m11=1},f[2]);
 min=Math.Min(min,part.Bottom);max=Math.Max(max,part.Top);rows.Add(part);
 }
 var curve=ShipDisplacement.BuildFromParts(rows,new List<IPartDisplacementCurve>(),min,vol,mass);
 return min+ShipDisplacement.FindDraft(curve,mass,vol,max-min);
 }
}
"@
Add-Type -TypeDefinition ($code+$stub)
foreach($name in 'old','new'){
 $data=Get-Content ($name+"phys.json") -Raw | ConvertFrom-Json
 $y=[DockCheck]::Run((Resolve-Path "$name.txt").Path,$data.mass,$data.volume)
 "$name $y"
 if($name -eq 'new' -and [Math]::Abs($y-.8) -gt .003){throw 'check failed'}
}


