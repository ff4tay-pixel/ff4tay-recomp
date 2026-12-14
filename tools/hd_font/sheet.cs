// Draws the high resolution letter sheet: see make.py.
using System;using System.Drawing;using System.Drawing.Drawing2D;using System.Drawing.Text;using System.IO;using System.Text;using System.Collections.Generic;using System.Runtime.InteropServices;
public class Fit{
 static byte[] S=File.ReadAllBytes("sheet.gray"); static Encoding E=Encoding.GetEncoding(1252);
 public static float[] Cell(int n){var r=new float[576];for(int y=0;y<24;y++)for(int x=0;x<24;x++)r[y*24+x]=S[((n/21)*24+y)*512+(n%21)*24+x]/255f;return r;}
 // Renders one character at `k` times the cell, baseline and origin in cell pixels.
 public static float[] Draw(FontFamily f,FontStyle st,string c,float em,float sx,float ox,float by,int k){
  int w=24*k;using(var b=new Bitmap(w,w,System.Drawing.Imaging.PixelFormat.Format32bppArgb))using(var g=Graphics.FromImage(b))using(var p=new GraphicsPath()){
   g.Clear(Color.Black);g.SmoothingMode=SmoothingMode.AntiAlias;g.PixelOffsetMode=PixelOffsetMode.Half;
   p.AddString(c,f,(int)st,100f,new PointF(0,0),StringFormat.GenericTypographic);
   float asc=100f*f.GetCellAscent(st)/f.GetEmHeight(st);
   using(var m=new Matrix(em/100f*sx*k,0,0,em/100f*k,ox*k,(by-asc*em/100f)*k)){p.Transform(m);}
   p.FillMode=FillMode.Winding;g.FillPath(Brushes.White,p);
   var d=b.LockBits(new Rectangle(0,0,w,w),System.Drawing.Imaging.ImageLockMode.ReadOnly,b.PixelFormat);var raw=new byte[w*w*4];Marshal.Copy(d.Scan0,raw,0,raw.Length);b.UnlockBits(d);
   var r=new float[w*w];for(int i=0;i<r.Length;i++)r[i]=raw[i*4]/255f;return r;}}
 public static float[] Down(float[] a,int k){var r=new float[576];for(int y=0;y<24*k;y++)for(int x=0;x<24*k;x++)r[(y/k)*24+x/k]+=a[y*24*k+x]/(k*k);return r;}
 public static double Err(float[] a,float[] b){double s=0,t=0;for(int i=0;i<576;i++){s+=(a[i]-b[i])*(a[i]-b[i]);t+=a[i]*a[i];}return s/Math.Max(t,1);}
 public static string Try(string name,FontStyle st){
  FontFamily f;try{f=new FontFamily(name);}catch{return name+": no";}
  if(f.Name!=name)return name+": no"; if(!f.IsStyleAvailable(st))return name+": no style";
  string T="HOxgaepRS5&Ek";var cells=new List<float[]>();foreach(char c in T)cells.Add(Cell(E.GetBytes(c.ToString())[0]-32));
  double best=1e9;string at="";
  foreach(float em in new float[]{18,18.5f,19,19.5f,20,20.5f,21,21.5f,22})foreach(float by in new float[]{17,17.5f,18,18.5f,19,19.5f})foreach(float sx in new float[]{.95f,1f})foreach(float ox in new float[]{-.5f,0,.5f,1f}){
   double e=0;for(int i=0;i<T.Length&&e<best;i++)e+=Err(cells[i],Down(Draw(f,st,T[i].ToString(),em,sx,ox,by,3),3));
   if(e<best){best=e;at="em "+em+" base "+by+" sx "+sx+" ox "+ox;}}
  return String.Format("{0,-28} {1:F3}  {2}",name,best/T.Length,at);}

 public static string Make(string name,string file,string preview){
  var f=new FontFamily(name);var st=FontStyle.Regular;int k=4;var big=new byte[2048*2048];string bad="";double sum=0;int n=0;
  for(int i=0;i<224;i++){var o=Cell(i);float t=0;foreach(float v in o)t+=v;if(t==0)continue;
   string c=i==0xAD-32?"-":E.GetString(new byte[]{(byte)(i+32)});double best=1e9;float bx=0,bs=1;
   foreach(float sx in new float[]{.92f,.96f,1f,1.04f})for(float ox=-2f;ox<=2.01f;ox+=.25f){double e=Err(o,Down(Draw(f,st,c,20,sx,ox,19,2),2));if(e<best){best=e;bx=ox;bs=sx;}}
   sum+=best;n++;if(best>.45)bad+=c+"("+best.ToString("F2")+") ";
   var g=Draw(f,st,c,20,bs,bx,19,k);for(int y=0;y<96;y++)for(int x=0;x<96;x++)big[((i/21)*96+y)*2048+(i%21)*96+x]=(byte)(g[y*96+x]*255+.5f);}
  var head=new byte[18];head[2]=3;head[13]=8;head[15]=8;head[16]=8;head[17]=0x20;using(var w=File.Create(file)){w.Write(head,0,18);w.Write(big,0,big.Length);}
  using(var b=new Bitmap(1200,1200)){int[] pick={'A'-32,'g'-32,'a'-32,'R'-32,'&'-32,'5'-32,'S'-32,'e'-32,'%'-32,0xf1-32,'@'-32,'M'-32};
   for(int j=0;j<12;j++)for(int y=0;y<96;y++)for(int x=0;x<96;x++){int i=pick[j];int v=S[((i/21)*24+y/4)*512+(i%21)*24+x/4],q=big[((i/21)*96+y)*2048+(i%21)*96+x];
    b.SetPixel(j*96+x,y,Color.FromArgb(v,v,v));b.SetPixel(j*96+x,100+y,Color.FromArgb(q,q,q));}
   using(var c2=b.Clone(new Rectangle(0,0,1152,200),b.PixelFormat))c2.Save(preview);}
  return n+" letters, mean error "+(sum/n).ToString("F3")+", poor: "+bad;}
}
