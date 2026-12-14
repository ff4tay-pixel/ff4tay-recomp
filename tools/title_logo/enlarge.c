// enlarge in.raw w h out.raw : 4x in two steps; each is a Lanczos enlargement whose edges are then made steeper between the local extremes
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
static float at(float*p,int w,int h,int x,int y,int c){x=x<0?0:x>=w?w-1:x;y=y<0?0:y>=h?h-1:y;return p[(y*w+x)*3+c];}
static float lz(float x){x=fabsf(x);if(x<1e-5)return 1;if(x>=3)return 0;x*=3.14159265f;return 3*sinf(x)*sinf(x/3)/(x*x);}
static float*twice(float*p,int w,int h,float strength){
  int W=w*2,H=h*2;float*t=malloc(sizeof(float)*W*h*3),*o=malloc(sizeof(float)*W*H*3),*r=malloc(sizeof(float)*W*H*3);
  for(int y=0;y<h;y++)for(int x=0;x<W;x++)for(int c=0;c<3;c++){float u=(x+.5f)/2-.5f,s=0,n=0;int i=floorf(u);for(int k=i-2;k<=i+3;k++){float q=lz(u-k);s+=q*at(p,w,h,k,y,c);n+=q;}t[(y*W+x)*3+c]=s/n;}
  for(int y=0;y<H;y++)for(int x=0;x<W;x++)for(int c=0;c<3;c++){float u=(y+.5f)/2-.5f,s=0,n=0;int i=floorf(u);for(int k=i-2;k<=i+3;k++){float q=lz(u-k);s+=q*at(t,W,h,x,k,c);n+=q;}o[(y*W+x)*3+c]=s/n;}
  for(int y=0;y<H;y++)for(int x=0;x<W;x++)for(int c=0;c<3;c++){float lo=1e9,hi=-1e9;
    for(int j=-2;j<=2;j++)for(int i=-2;i<=2;i++)if(i*i+j*j<=5){float v=at(o,W,H,x+i,y+j,c);if(v<lo)lo=v;if(v>hi)hi=v;}
    float v=o[(y*W+x)*3+c],d=hi-lo,e=v;if(d>1){float z=(v-lo)/d;e=lo+d*z*z*(3-2*z);}
    float k=strength*fminf(1,d/60);v+=(e-v)*k;r[(y*W+x)*3+c]=v<0?0:v>255?255:v;}
  free(t);free(o);return r;}
int main(int n,char**a){int w=atoi(a[2]),h=atoi(a[3]);unsigned char*b=malloc(w*h*3);FILE*f=fopen(a[1],"rb");fread(b,3,w*h,f);fclose(f);
  float*p=malloc(sizeof(float)*w*h*3);for(int i=0;i<w*h*3;i++)p[i]=b[i];p=twice(p,w,h,.8f);p=twice(p,w*2,h*2,1);
  unsigned char*o=malloc(w*h*48);for(int i=0;i<w*h*48;i++)o[i]=p[i]+.5f;f=fopen(a[4],"wb");fwrite(o,3,w*h*16,f);fclose(f);}
