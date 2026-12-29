// Draws the F1 options (options_screen.c) without the game: stand-ins for the rest of the engine. Used by preview.py.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "mods.h"
#include "options.h"
#include "input.h"
#include "controllers.h"
#include "pad_map.h"
#include "bestiary.h"
#include "band_list.h"
#include "atmosphere.h"
#include "skill_tree.h"
#include "story_card.h"
// A stand-in of the game's memory for the skill trees: MEM2 from a dump (the records and scripts of the Bands), and the
// experience and the gil. Both members of Cross Slash get level 26, and each Band 12 points, or those of POINTS.
static uint32_t game[1<<20];static uint8_t*mem2;
uint32_t rd8(uint32_t a){if(a>=0x90000000u)return mem2[a-0x90000000u];return game[a/4]>>(24-8*(a&3))&255;}
void wr8(uint32_t a,uint8_t v){if(a>=0x90000000u){mem2[a-0x90000000u]=v;return;}int s=24-8*(a&3);game[a/4]=(game[a/4]&~(255u<<s))|(uint32_t)v<<s;}
uint32_t rd32(uint32_t a){if(a>=0x90000000u)return rd8(a)<<24|rd8(a+1)<<16|rd8(a+2)<<8|rd8(a+3);return a/4<sizeof game/sizeof*game?game[a/4]:0;}
void wr32(uint32_t a,uint32_t v){if(a>=0x90000000u){for(int i=0;i<4;i++)wr8(a+i,(uint8_t)(v>>(24-8*i)));return;}game[a/4]=v;}
static void stand_in(const char*dump){mem2=calloc(64,1<<20);FILE*f=fopen(dump,"rb");if(f){fread(mem2,1,64<<20,f);fclose(f);}static const int who[]={1,12};for(int i=0;i<2;i++){for(int r=0;r<99;r++)wr32(0x1000+who[i]*0x7bc+0x7928+r*0x14,(uint32_t)r*100);wr32(0x1000+0x1844+who[i]*0x26c+0x24,2500);}wr32(0x1000+0x1b2d0,5000);wr32(0x200000+0x2bc,83);wr32(0x200000+0x2c0,0x91c8b0c0u);wr32(0x200000+0x4854,0x91c97c80u);int points=getenv("POINTS")?atoi(getenv("POINTS")):12;for(int i=0;i<128;i++)wr8(0x30310c+i,(uint8_t)points);wr32(0x303108,0x534b5033);wr32(0x30318c,128*(uint32_t)points);skill_tree_load(0x300000);skill_tree_battle(0x200000);skill_tree_frame(0x1000);}
void crystals_return_save(uint32_t slot){(void)slot;} void crystals_return_new_game(void){}
static FILE*memory;static uint32_t byte_of(uint32_t a){fseek(memory,(long)(a-0x90000000u),SEEK_SET);return(uint32_t)fgetc(memory);}
static char ini[9000];
void options_keep_control(const char*a,const char*b,const char*c){char l[99];snprintf(l,99,"[%s]\n%s=%s\n",a,b,c);strcat(ini,l);printf("%s.%s=%s ",a,b,c);}
const char *pads_button_label(uint32_t b){static const char*n[]={"B","A","Y","X","LB","RB","LT","RT","Menu","View","Guide","Share","LS","RS","D-Pad Up","D-Pad Down","D-Pad Left","D-Pad Right"};for(int i=0;i<18;i++)if(b==1u<<i)return n[i];return "-";}
const char*input_attachment_name(Attachment a){(void)a;return "";} int input_attachment_named(const char*n,Attachment*o){(void)n;*o=ATTACHMENT_CLASSIC;return 1;}
void input_board_enable(int e){(void)e;} void input_connect(int p,int c){(void)p;(void)c;} void input_attach(int p,Attachment a){(void)p;(void)a;} void input_attach_motionplus(int p,int a){(void)p;(void)a;}
void mods_play(int e){printf("sound %d\n",e);}
static int track=3; void mods_music(int t){track=t==-2?3:t;printf("music %d\n",t);} int mods_music_playing(void){return track;}
int mods_hidden_bands(void){return 1;} const char*mods_translation(void){const char*w=getenv("TRANSLATION");return w&&strcmp(w,"french")?w:0;} int mods_words(void){const char*w=getenv("TRANSLATION");return !w?WORDS_ENGLISH:!strcmp(w,"french")?WORDS_FRENCH:!strcmp(w,"spanish")?WORDS_SPANISH:WORDS_PORTUGUESE;} static int often=1; int mods_encounters(void){return often;} void mods_choose_encounters(int h){often=h;}
void mods_set(const char*m,int o){printf("live %s %d\n",m,o);}
int gx_scale_numerator=3, gx_scale_denominator=1; static int f=5,s=120,v=50;
int gx_pixel_filter(void){return f;} void gx_choose_pixel_filter(int x){f=x;} int gx_saturation(void){return s;} void gx_choose_saturation(int x){s=x;}
static int dim=1; int atmosphere(void){return dim;} void atmosphere_choose(int h){dim=h;}
int audio_volume(void){return v;} void audio_set_volume(int x){v=x;} void input_block(int o){(void)o;} void options_keep(const char*a,const char*b){printf("%s=%s\n",a,b);}
static uint8_t*tga(const char*n,int w,int b){FILE*i=fopen(n,"rb");uint8_t*r=malloc(w*w*4),*q=malloc(w*w*b);fseek(i,18,0);fread(q,b,w*w,i);fclose(i);
 for(int k=0;k<w*w;k++){if(b==1)memset(r+k*4,q[k],4);else r[k*4]=q[k*4+2],r[k*4+1]=q[k*4+1],r[k*4+2]=q[k*4],r[k*4+3]=q[k*4+3];}return r;}
int main(int c,char**a){(void)c;uint8_t*o=tga(a[1],512,4),*h=tga(a[2],2048,1),*m=tga(a[3],36,4);
 options_screen_see(o,0,512,512,h,2048,2048);options_screen_see(m,9,36,36,0,0,0);
 OptionsPicture p;int W=1440,H=1080;options_screen_picture(W,H,&p);printf("ready %d\n",options_screen_ready());
 if((memory=fopen(a[6],"rb"))){bestiary_load(0,0x91afcc40u,577,0x91a57d40u,byte_of);int some[]={0,0,0,2,3,4,40,40,35,120,85,147,190,191,200,202,421,450};for(int i=0;i<18;i++)bestiary_beaten((uint32_t)some[i]);bestiary_load(6,0x91afcc40u,577,0x91a57d40u,byte_of);bestiary_beaten(404);bestiary_beaten(0);
  band_list_load(0x91c8b0c0u,83,0x91a1b4a0u,56,byte_of);uint8_t learned[83]={0};int those[]={0,1,2,5,18,20,23,39,57,58,82};for(int i=0;i<11;i++)learned[those[i]]=1;if(getenv("ALL"))memset(learned,1,83);band_list_learned(learned,83);{FILE*i=fopen(a[8],"r");char l[500],n[99]="",e[600]="";while(i&&fgets(l,500,i)){l[strcspn(l,"\r\n")]=0;if(*l=='['){l[strlen(l)-1]=0;snprintf(n,99,"%s",l+1);*e=0;}else if(*l&&*l!='#'){if(*e)strcat(e,"\n");strcat(e,l);char m[99];snprintf(m,99,"%s",n);char*h=strstr(m," #");int k=-1;if(h)k=atoi(h+2),*h=0;band_list_effect(m,k,e);}}if(i)fclose(i);}}
 stand_in(a[6]);
 {const char*w=getenv("COLOR");if(w&&strlen(w)==3){int l[3]={w[0]-48,w[1]-48,w[2]-48};options_screen_colors(l,0);}}
 if(*a[4]=='T')printf("catalogs %d\n",options_screen_open_catalogs());else if(*a[4]=='G')options_screen_full(1),printf("game %d\n",options_screen_open_from_game());else if(*a[4]=='E')printf("erase %d\n",options_screen_open_erase(22));else if(*a[4]=='K')printf("tree %d\n",options_screen_open_tree(getenv("BAND")?atoi(getenv("BAND")):2));else options_screen_open(0);
 for(const char*k=a[4];*k;k++)if(*k=='T'||*k=='G'||*k=='K'||*k=='E')continue;else if(*k=='W')options_screen_key('W');else if(*k=='1')options_screen_key(290);else if(*k=='S')options_screen_pad(PAD_R);else options_screen_press(*k=='u'?BUTTON_UP:*k=='d'?BUTTON_DOWN:*k=='l'?BUTTON_LEFT:*k=='r'?BUTTON_RIGHT:*k=='L'?BUTTON_PREVIOUS:*k=='R'?BUTTON_NEXT:*k=='a'?BUTTON_A:BUTTON_B,0);
 skill_tree_frame(0x1000);printf("gil %u\n",(unsigned)rd32(0x1000+0x1b2d0));
 printf("erase answer %d\n",options_screen_erase_answer());printf("shown %d restart %d\n",options_screen_shown(),options_screen_restart_wanted()*10+options_screen_exit_wanted());
 printf("waits %d\n",options_screen_waits_for());
 if(*ini){char e[200];int l=controllers_load_text(ini,e,200);printf("reload %d %s  W->",l,l?e:"ok");KeyControl q[8];int n=controllers_controls_for('W',q,8);for(int i=0;i<n;i++)printf("%s ",controllers_control_name(q[i]));printf(" R->%x A->%x\n",controllers_pad_buttons(PAD_R),controllers_pad_buttons(PAD_A));}
 {char e[200];printf("default %d\n",*ini?0:controllers_load_text(controllers_default_text(),e,200));}
 if(*a[4]=='C'){int t=getenv("TALE")?atoi(getenv("TALE")):1,wide=!getenv("NARROW");StoryCard k;memset(&k,0,sizeof k);k.shown=1,k.tale=t,k.x=wide?498:416,k.y=10,k.width=wide?300:208,k.height=460;k.screen_width=wide?854:640;snprintf(k.text,STORY_TEXT,"%s",getenv("TEXT")?getenv("TEXT"):"");W=wide?1920:1440;story_card_set(&k);options_screen_card(0,0,W,H,&p);char n[64],q[600];int g=story_card_picture_wanted(n,64);for(char*z=n;*z;z++)if(*z=='/')*z='_';snprintf(q,600,"%s/%s",a[7],n);FILE*i=fopen(q,"rb");static uint8_t d[1<<20];size_t l=i?fread(d,1,sizeof d,i):0;if(i)fclose(i);printf("card %d %s %d\n",g,n,(int)l);story_card_picture_give(g,l?d:0,l);if(!options_screen_card(0,0,W,H,&p))return 1;}
 else if(!options_screen_picture(W,H,&p))return 1;
 {char n[32],q[600];int k;while((k=bestiary_picture_wanted(n,32))>=0){for(char*z=n;*z;z++)if(*z=='/')*z='_';snprintf(q,600,"%s/%s",a[7],n);FILE*i=fopen(q,"rb");static uint8_t d[1<<20];size_t l=i?fread(d,1,sizeof d,i):0;if(i)fclose(i);printf("picture %s %d\n",n,(int)l);bestiary_picture_give(k,l?d:0,l);options_screen_picture(W,H,&p);}}
 uint32_t*s=calloc(W*H,4);for(int i=0;i<W*H;i++)s[i]=0xff304030;
 printf("pieces %d\n",p.piece_count);for(int r=0;r<p.piece_count;r++){const short*q=p.pieces[r];for(int y=q[1];y<q[3];y++)memcpy(s+(p.y+y)*W+p.x+q[0],p.pixels+y*p.width+q[0],(q[2]-q[0])*4);}
 FILE*f=fopen(a[5],"wb");fprintf(f,"P6\n%d %d\n255\n",W,H);for(int i=0;i<W*H;i++)fwrite(s+i,1,3,f);fclose(f);return 0;}
