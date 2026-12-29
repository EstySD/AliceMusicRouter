extern int snd_pcm_open(void **,const char *,int,int);
extern int snd_pcm_set_params(void *,int,int,unsigned,unsigned,int,unsigned);
extern int snd_pcm_close(void *);
extern long snd_pcm_writei(void *,const void *,unsigned long);
extern int snd_pcm_drain(void *);
extern const char *snd_strerror(int);
extern int printf(const char *,...);
extern void exit(int);
void _start(void){
 const char *devices[]={"soloist48",0};
 static short silence[882];
 for(int i=0;devices[i];i++){
  void *pcm=0;
  int r=snd_pcm_open(&pcm,devices[i],0,0);
  if(!r){r=snd_pcm_set_params(pcm,2,3,2,48000,1,100000);
   for(int j=0;!r && j<100;j++){long n=snd_pcm_writei(pcm,silence,441);if(n!=441)r=-1;}
   if(!r)r=snd_pcm_drain(pcm);
   snd_pcm_close(pcm);}
  printf("%s %d %s\n",devices[i],r,snd_strerror(r));
 }
 exit(0);
}
