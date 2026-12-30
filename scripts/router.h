#define YT_DIR "/tmp/alicespotify-plum/youtube/"
static char yt_request[24];
static int64_t yt_deadline;
static int64_t replace_started;
static int replace_step;

static void replace_music(void) {
    replace_started=now_ms();
    replace_step=0;
}

static int yt_active(void) {
    int f=sys_open(YT_DIR "active",0,0);
    if(f<0)return 0;
    sys_close(f);
    return 1;
}
static int yt_ready(void) {
    if (voice_mode != VOICE_MODE_SPOTIFY || (!use_yandex() && !yt_active())) return 0;
    int fd=sys_open(YT_DIR "available",0,0);
    if(fd<0) return 0;
    char buf[16];
    long n=sys_read(fd,buf,sizeof(buf));
    sys_close(fd);
    struct timespec ts;
    if(sys_clock_gettime(7,&ts)!=0) return 0;
    return session_within(buf,n,ts.tv_sec,55);
}

static void yt_control(const char *action,const char *query) {
    int64_t now=now_ms();
    unsigned long long id=(unsigned long long)now;
    int i=0;
    do { yt_request[i++]=(char)('0'+id%10); id/=10; } while(id);
    yt_request[i]=0;
    yt_deadline=now+12000;
    long pid=sys_clone(17,0);
    if(pid==0) {
        for(int fd=3;fd<64;fd++) sys_close(fd);
        sys_signal_default(1); sys_signal_default(2); sys_signal_default(15);
        const char *args[]={"/bin/sh","/data/alicespotify-plum/router/router.sh","action",action,query,yt_request,0};
        const char *env[]={"PATH=/bin:/usr/bin:/sbin:/usr/sbin",0};
        sys_execve("/bin/sh",args,env);
        sys_exit(1);
    }
}

static void yt_confirm(int fd) {
    if(replace_started && fd>=0){
        int64_t now=now_ms();
        int64_t age=now-replace_started;
        if(now>=cancel_alice_until_ms || age>2000 || yandex_music_active)
            replace_started=0;
        else if(age>=(replace_step ? 1200 : 400)){
            send_cancel_alice(fd);
            if(++replace_step==2) replace_started=0;
        }
    }
    static int spotify_started;
    int playing=spotify_device_is_active && playback_status==1 && !yandex_music_active;
    if(!playing) spotify_started=0;
    if(playing && !spotify_started && fd>=0){
        spotify_started=1;
        yt_deadline=0;
        int f=sys_open(YT_DIR "active",0,0);
        if(f>=0){sys_close(f); yt_control("stop","");}
        send_cancel_alice(fd);
    }
    if(!yt_deadline) return;
    if(now_ms()>yt_deadline){ yt_deadline=0; return; }
    int gate=sys_open(YT_DIR "pending",0,0);
    if(gate>=0){
        char token[32];
        long count=sys_read(gate,token,sizeof(token));
        sys_close(gate);
        if(fd>=0 && count==(long)str_len(yt_request)+1 &&
           mem_equal(token,yt_request,count-1) && yt_ready()){
            if(spotify_device_is_active && playback_status==1) run_soloist_cmd("pause");
            trigger_alice_suppression(fd,1500);
            replace_music();
            sys_unlink(YT_DIR "pending");
        }
    }
    int f=sys_open(YT_DIR "confirmed",0,0);
    if(f<0) return;
    char data[32];
    long n=sys_read(f,data,sizeof(data));
    sys_close(f);
    sys_unlink(YT_DIR "confirmed");
    if(n==(long)str_len(yt_request)+1 && mem_equal(data,yt_request,n-1) && yt_ready()){
        yt_deadline=0;
        trigger_alice_suppression(fd,1500);
        log_msg("[router] YouTube Music: playing\n");
    }
}

static int yt_transport(const char *s) {
    if(!yt_active())return 0;
    const char *action=0;
    if(str_equal(s,"стоп"))action="stop";
    else if(str_equal(s,"пауза")||str_equal(s,"поставь на паузу"))action="pause";
    else if(str_equal(s,"дальше")||str_equal(s,"следующий трек")||str_equal(s,"следующая песня"))action="next";
    else if(str_equal(s,"назад")||str_equal(s,"предыдущий трек"))action="previous";
    else if(str_equal(s,"продолжи")||str_equal(s,"играй")||str_equal(s,"продолжай"))action="resume";
    if(!action)return 0;
    yt_control(action,"");
    return 1;
}
static void yt_route(const char *lower_buf) {
    if(is_yandex_music_preference(lower_buf) || str_contains(lower_buf,"волну")){
        yt_control("stop","");
        if(spotify_device_is_active && playback_status==1) run_soloist_cmd("pause");
        return;
    }
    if(!yt_ready() || is_yandex_music_preference(lower_buf) ||
       is_web_or_culinary_intent(lower_buf) || str_contains(lower_buf,"ютуб") ||
       str_contains(lower_buf,"youtube") || str_contains(lower_buf,"спотифай") ||
       str_contains(lower_buf,"spotify") || str_contains(lower_buf,"любим") ||
       str_contains(lower_buf,"избранн") || str_contains(lower_buf,"лайки")) return;
    if(str_equal(lower_buf,"пауза")) { yt_control("pause",""); return; }
    if(str_equal(lower_buf,"стоп")) { yt_control("stop",""); return; }
    if(str_equal(lower_buf,"дальше") || str_equal(lower_buf,"следующий трек")) { yt_control("next",""); return; }
    if(str_equal(lower_buf,"назад") || str_equal(lower_buf,"предыдущий трек")) { yt_control("previous",""); return; }
    if(str_equal(lower_buf,"играй") || str_equal(lower_buf,"продолжи") ||
       str_equal(lower_buf,"включи музыку") || str_equal(lower_buf,"поставь музыку")) {
        yt_control("resume",""); return;
    }
    const char *verbs[]={"включи ","поставь ","сыграй ","вруби ","запусти ",0};
    for(int i=0;verbs[i];i++){
        unsigned long n=str_len(verbs[i]);
        if(str_len(lower_buf)<=n || !mem_equal(lower_buf,verbs[i],n)) continue;
        const char *q=lower_buf+n;
        if(str_contains(q,"таймер") || str_contains(q,"будильник") ||
           str_contains(q,"напоминан") || str_contains(q,"режим") ||
           str_contains(q,"погод") || str_contains(q,"новости") ||
           str_contains(q,"громкост") || str_contains(q,"подкаст") ||
           str_contains(q,"сказк") || str_contains(q,"волну") || str_contains(q,"блютуз")) return;
        if (yt_household(lower_buf)) return;
        if(str_len(q)>str_len("песню ") && mem_equal(q,"песню ",str_len("песню "))) q+=str_len("песню ");
        if(str_len(q)>str_len("трек ") && mem_equal(q,"трек ",str_len("трек "))) q+=str_len("трек ");
        yt_control("play",q);
        return;
    }
}
