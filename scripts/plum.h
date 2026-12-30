/* Plum 0.380.1.18: consume only new, finalized SDK state transitions. */
static int64_t native_voice_ms;
static int64_t plum_listening;

static void plum_line(int fd, char *line) {
    const char prefix[] = "] onAliceStateChanged: ";
    if (!str_contains(line, "[sdk] [info] [alice_state_machine.cpp:")) return;
    char *s = line;
    while (*s && !(*s == ']' && str_len(s) >= sizeof(prefix)-1 &&
                    mem_equal(s,prefix,sizeof(prefix)-1))) ++s;
    if (!*s) return;
    s += sizeof(prefix)-1;
    int64_t t = now_ms();
    if (str_equal(s, "LISTENING")) {
        plum_listening = t;
        cancel_alice_until_ms = 0;
        if (!use_yandex()) set_ducking(1,t);
    } else if (str_equal(s, "IDLE")) {
        plum_listening = 0;
        if(g_tts_hold_until_ms>t && !g_tts_speaking_seen)return;
        g_tts_hold_until_ms=0;
        g_tts_speaking_seen=0;
        set_alsa_yield(0,t);
        set_ducking(0,t);
    } else if (str_len(s) >= 8 && mem_equal(s,"SPEAKING",8)) {
        if(g_tts_hold_until_ms>t)g_tts_speaking_seen=1;
        if (t < cancel_alice_until_ms) send_cancel_alice(fd);
        else if (!use_yandex()) {
            set_ducking(1,t);
            set_alsa_yield(1,t);
        }
    } else {
        const char busy[] = "BUSY, recognizedPhrase='";
        unsigned long n = str_len(s);
        if (n <= sizeof(busy) || n > sizeof(busy)+507 ||
            !mem_equal(s,busy,sizeof(busy)-1) || s[n-1] != '\'') return;
        if (!plum_listening || t-plum_listening > 30000) return;
        plum_listening = 0;
        if (t-native_voice_ms > 1500 && fd >= 0) {
            log_msg("[plum] final request\n");
            handle_voice_recognition(fd,s+sizeof(busy)-1,n-sizeof(busy));
        }
        if (t < cancel_alice_until_ms) set_ducking(0,t);
    }
}

#ifndef PLUM_TEST
static long plum_sys(long number, long fd, long arg, long mode) {
    register long x8 __asm__("x8") = number;
    register long x0 __asm__("x0") = fd;
    register long x1 __asm__("x1") = arg;
    register long x2 __asm__("x2") = mode;
    __asm__ volatile("svc #0" : "+r"(x0) : "r"(x8),"r"(x1),"r"(x2) : "memory");
    return x0;
}

static void plum_poll(int socket) {
    static int64_t last;
    static long inode, offset;
    static char line[1024];
    static unsigned used;
    int64_t t = now_ms();
    if (t-last < 40) return;
    if (plum_listening && t-plum_listening > 30000) {
        plum_listening=0;
        set_ducking(0,t);
    }
    int fd = sys_open("/data/quasar/daemons_logs/maind.log", 0xA0000, 0);
    if (fd < 0) return;
    long st[20];
    if (plum_sys(80,fd,(long)st,0) < 0) { sys_close(fd); return; }
    /* AArch64 Linux struct stat: inode at 8, size at 48. */
    if (!last || t-last > 2000) { offset=st[6]; used=0; }
    else if (inode!=st[1] || offset>st[6]) { offset=0; used=0; }
    last=t;
    inode=st[1];
    if (offset<st[6] && plum_sys(62,fd,offset,0)==offset) {
        char buf[4096];
        long n;
        while ((n=sys_read(fd,buf,sizeof(buf)))>0) {
            offset+=n;
            for (long i=0;i<n;++i) {
                if (buf[i]=='\n') {
                    if (used<sizeof(line)) { line[used]=0; plum_line(socket,line); }
                    used=0;
                } else if (used<sizeof(line)) line[used++]=buf[i];
            }
        }
    }
    sys_close(fd);
}
#endif
