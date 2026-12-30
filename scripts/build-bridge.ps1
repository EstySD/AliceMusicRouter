$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot
$src="$root/.local/solo/src"
$llvm=$env:LLVM_BIN
if ((git -C "$root/.local/solo" rev-parse HEAD) -ne 'd9e4e46554aa07dab7aeb3e995e7a9252479bd54') {throw 'Unexpected upstream'}
$code=[IO.File]::ReadAllText("$src/soloist-bridge.c")
$ipc=[IO.File]::ReadAllText("$src/quasar-ipc.h")
$begin=$ipc.IndexOf('    int alsa_released = 0;')
$end=$ipc.IndexOf('    unsigned long text_len = str_len(text);',$begin)
if ($begin -lt 0 -or $end -lt $begin) {throw 'Missing TTS wait'}
# Plum shares dmix with the native voice. Duck and yield the player, not the whole mixer.
$ipc=$ipc.Substring(0,$begin)+"    sys_msleep(200);`n"+$ipc.Substring($end)
$ipc=$ipc.Replace('log_msg(text);','log_msg("[redacted]");')
[IO.File]::WriteAllText("$root/.local/plum-ipc.h",$ipc)
$code=$code.Replace('#include "quasar-ipc.h"','#include "plum-ipc.h"')
$info=$code.IndexOf('    // Check "что играет"')
$after=$code.IndexOf('    if (is_unlike_current_request(',$info)
if ($info -lt 0 -or $after -lt $info) {throw 'Missing track question'}
$code=$code.Remove($info,$after-$info)
$code=$code.Replace('static void handle_voice_recognition(', "#include `"track-info.h`"`nstatic void handle_voice_recognition(")
$code=$code.Replace('    int mode_cmd = parse_voice_mode_command(lower_buf);', "    if (track_question(lower_buf)) { announce_track(quasar_fd); return; }`n    int mode_cmd = parse_voice_mode_command(lower_buf);")
$code=$code.Replace('    if (!code[0]) return;', '    if (!code[0]) return; if (str_equal(code,"now-playing")) { const char *q="че сейчас играет"; handle_voice_recognition(quasar_fd,q,str_len(q)); return; }')
$feedback=@'
    if (str_len(code)>=8 && (mem_equal(code,"missing:",8) || mem_equal(code,"failed:",7))) {
        int missing=code[0]=='m';
        const char *id=code+(missing?8:7);
        char gen[32];
        int gf=sys_open(g_gen_path,0,0);
        if(gf<0)return;
        long len=sys_read(gf,gen,sizeof(gen));
        sys_close(gf);
        if(len<2 || len!=(long)str_len(id)+1 || gen[len-1]!='\n' || !mem_equal(gen,id,len-1))return;
        phrase=missing?"Не нашла такой трек":"Не удалось выполнить запрос. Попробуй ещё раз";
        log_msg(missing?"[router] speech: no match\n":"[router] speech: request failed\n");
        skip_cooldown=1;
    }
'@
if (!$code.Contains('    if (!phrase) return;')) {throw 'Missing speech handler'}
$code=$code.Replace('    if (!phrase) return;', $feedback+"`n    if (!phrase) return;")
$code=$code.Replace('static void check_tts_request(', "#include `"plum.h`"`nstatic void check_tts_request(")
$code=$code.Replace('check_tts_request(quasar_fd);','plum_poll(quasar_fd); check_tts_request(quasar_fd);')
$code=$code.Replace('handle_voice_recognition(quasar_fd, (const char *)text_bytes, text_len);','native_voice_ms=now_ms(); handle_voice_recognition(quasar_fd, (const char *)text_bytes, text_len);')
$code=$code.Replace('log_msg(lower_buf);','log_msg("[redacted]");')
$code=$code.Replace('static int voice_mode = VOICE_MODE_SPOTIFY;', "static int voice_mode = VOICE_MODE_SPOTIFY;`n#include `"fallback.h`"")
$code=$code -replace 'if \(voice_mode == VOICE_MODE_YANDEX\) \{(?=\s+log_msg)', 'if (use_yandex()) {'
$code=$code.Replace('if (voice_mode == VOICE_MODE_YANDEX && !spotify_device_is_active)', 'if (use_yandex())')
$code=$code.Replace('const char *phrase = (voice_mode == VOICE_MODE_YANDEX)', 'const char *phrase = use_yandex()')
$code=$code.Replace('const char *phrase = (mode_cmd == VOICE_MODE_YANDEX)', 'const char *phrase = use_yandex()')
if (!$code.Contains('if (use_yandex()) {')) {throw 'Voice fallback missing'}
$begin=$code.IndexOf('int has_explicit_media =')
$end=$code.IndexOf('log_msg("[bridge] Household smart command', $begin)
if ($begin -lt 0 -or $end -lt $begin) {throw 'Missing household exclusions'}
$helper='static int yt_household(const char *lower_buf) {'+$code.Substring($begin,$end-$begin)+'return 1;} return 0;}'
$code=$code.Replace('static void handle_voice_recognition(', $helper + "`n#include `"router.h`"`nstatic void handle_voice_recognition(")
$code=$code -replace 'if \(use_yandex\(\)\) \{(?=\s+log_msg)', 'if (yt_transport(lower_buf)) return; if (use_yandex()) { yt_route(lower_buf);'
if (!$code.Contains('yt_route(lower_buf);')) {throw 'Routing hook missing'}
$hook='else run_search_and_play(lower_buf);'
if (!$code.Contains($hook)) {throw 'Missing local search hook'}
$code=$code.Replace($hook,'else { replace_music(); run_search_and_play(lower_buf); }')
$code=$code.Replace('plum_poll(quasar_fd);','plum_poll(quasar_fd); yt_confirm(quasar_fd);')
[IO.File]::WriteAllText("$root/.local/plum.c",$code)
& "$llvm/clang" --target=aarch64-linux-gnu -fuse-ld=lld -ffreestanding -O2 -nostdlib -static -fno-stack-protector -fno-builtin "-Wl,-s" "-I$src" "-I$PSScriptRoot" -o "$root/.local/soloist-bridge" "$root/.local/plum.c"
if ($LASTEXITCODE) {throw 'Bridge build failed'}
