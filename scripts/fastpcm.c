/* ALSA PCM for the 64-bit player. The native 32-bit aplay owns the dmix connection. */
typedef void snd_pcm_t, snd_pcm_hw_params_t, snd_pcm_sw_params_t, snd_output_t,
             snd_pcm_chmap_t, snd_pcm_chmap_query_t;
typedef int snd_pcm_stream_t, snd_pcm_state_t, snd_pcm_access_t, snd_pcm_format_t;
typedef long snd_pcm_sframes_t;
typedef unsigned long snd_pcm_uframes_t;
typedef struct {void *addr; unsigned first,step;} snd_pcm_channel_area_t;
struct pollfd;
#include "pcm_ioplug.h"
extern void *calloc(unsigned long,unsigned long), *popen(const char*,const char*);
extern int pclose(void*),fileno(void*),fcntl(int,int,...);
extern void free(void*);
extern long write(int,const void*,unsigned long);
typedef snd_pcm_ioplug_t IO;
static int noop(IO *io){return 0;}
static long pos(IO *io){return io->appl_ptr % io->buffer_size;}
static long push(IO *io,const snd_pcm_channel_area_t *a,unsigned long off,unsigned long frames){
    if(a->step!=32 || a->first) return -22;
    const char *p=(const char*)a->addr+off*4;
    unsigned long left=frames*4;
    while(left){
        long n=write(io->poll_fd,p,left);
        if(n<=0) return -5;
        p+=n; left-=n;
    }
    return frames;
}
static int finish(IO *io){pclose(io->private_data); free(io);return 0;}
static const snd_pcm_ioplug_callback_t callbacks={
    .start=noop,.stop=noop,.pointer=pos,.transfer=push,.close=finish
};
char __snd_pcm_fastpcm_open_dlsym_pcm_001;
int _snd_pcm_fastpcm_open(void **pcm,const char *name,void *root,void *conf,int stream,int mode){
    if(stream) return -22;
    IO *io=calloc(1,sizeof(*io));
    if(!io) return -12;
    io->private_data=popen("exec /usr/bin/env -i PATH=/usr/bin:/bin /usr/bin/aplay -q -t raw -D speakers -f S16_LE -c 2 -r 48000 --buffer-time=80000","we");
    if(!io->private_data){free(io);return -5;}
    io->version=SND_PCM_IOPLUG_VERSION;
    io->name="Soloist native PCM";
    io->callback=&callbacks;
    io->poll_fd=fileno(io->private_data);
    io->poll_events=4;
    fcntl(io->poll_fd,1031,8192);
    int rc=snd_pcm_ioplug_create(io,name,stream,mode);
    if(rc<0){finish(io);return rc;}
    unsigned access[]={0,3},values[]={3,2,2,48000};
    io->mmap_rw=1;
    if((rc=snd_pcm_ioplug_set_param_list(io,0,2,access))<0) goto fail;
    for(int k=1;k<4;k++)
        if((rc=snd_pcm_ioplug_set_param_list(io,k,1,&values[k]))<0) goto fail;
    if((rc=snd_pcm_ioplug_set_param_minmax(io,4,64,32768))<0 ||
       (rc=snd_pcm_ioplug_set_param_minmax(io,5,256,131072))<0) goto fail;
    *pcm=io->pcm;
    return 0;
fail:
    snd_pcm_ioplug_delete(io);
    return rc;
}
