/* No fresh health signal means Quasar retains the original request. */
static int session_within(const char *s, long n, int64_t seconds, int ttl) {
    if (n<2 || n>12 || s[n-1]!='\n') return 0;
    int64_t stamp=0;
    for (long i=0;i<n-1;i++) {
        if (s[i]<'0' || s[i]>'9') return 0;
        stamp=stamp*10+s[i]-'0';
    }
    return stamp<=seconds && seconds-stamp<ttl;
}
static int fresh_session(const char *s, long n, int64_t seconds) {
    return session_within(s,n,seconds,15);
}
#ifndef FALLBACK_TEST
static int use_yandex(void) {
    if (voice_mode == VOICE_MODE_YANDEX) return 1;
    int fd=sys_open("/tmp/alicespotify-plum/ready",0,0);
    if (fd<0) return 1;
    char buf[16];
    long n=sys_read(fd,buf,sizeof(buf));
    sys_close(fd);
    struct timespec ts;
    if (sys_clock_gettime(7, &ts)!=0) return 1; /* CLOCK_BOOTTIME */
    return !fresh_session(buf,n,ts.tv_sec);
}
#endif
