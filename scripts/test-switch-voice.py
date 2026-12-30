from pathlib import Path

code=Path('.local/plum.c').read_text(encoding='utf8')
part=code[code.index('static void handle_voice_recognition('):]
part=part[:part.index('\n}\n')+3]
mock=r'''
static int searches, pauses, cancels, deactivated;
#define use_yandex() 0
#define led_fx_clear(...) ((void)0)
#define led_fx_trigger(...) ((void)0)
#define run_controller(...) ((void)0)
#define run_search_and_play(q) (++searches)
#define run_soloist_cmd(cmd) (pauses+=str_equal(cmd,"pause"),deactivated+=str_equal(cmd,"deactivate"))
#define run_soloist_cmd2(...) ((void)0)
#define send_alice_tts(...) ((void)0)
#define set_led_visualizer(...) ((void)0)
#define sys_open(...) (-1)
#define sys_write(...) (-1)
#define sys_close(...) 0
#define sys_unlink(...) 0
#define trigger_alice_suppression(...) (++cancels)
'''
test=r'''
#define STATE "[sdk] [info] [alice_state_machine.cpp:426] onAliceStateChanged: "
void _start(void){
 voice_mode=VOICE_MODE_SPOTIFY;
 spotify_device_is_active=spotify_is_active=playback_status=1;
 const char *yes[]={"че сейчас играет","что я слушаю","что у нас тут за трек",
 "кто её поёт","как называется эта песня","что это за композиция",
 "название трека","чья песня","кто исполняет","что звучит","что за музыка",
 "подскажи исполнителя","кто на вокале","как песня называется","узнай трек",
 "название и исполнитель","какую песню мы слушаем","кто это исполняет",0};
 const char *no[]={"включи песню","кто играет в шахматы","что играет в кино",
 "следующий трек","что играло вчера","кто автор книги","какая музыка тебе нравится",
 "какой трек был до этого","поставь трек","как называется фильм","кто играет в команде",
 "добавь эту песню","что будет играть дальше","повтори песню","включи свет",0};
 for(int i=0;yes[i];i++)if(!track_question(yes[i]))sys_exit(30+i);
 for(int i=0;no[i];i++)if(track_question(no[i]))sys_exit(60+i);
 current_track_name[0]='A';current_artist_name[0]='B';
 plum_line(1,STATE "LISTENING");
 plum_line(1,STATE "BUSY, recognizedPhrase='Подскажи как называется эта песня'");
 if(spoken!=1 || searches || pauses || deactivated)sys_exit(80);
 playback_status=2;announce_track(1);
 if(spoken!=2)sys_exit(81);
 playback_status=1;yandex_music_active=1;announce_track(1);
 yandex_music_active=0;spotify_device_is_active=0;announce_track(1);
 if(spoken!=2)sys_exit(82);
 spotify_device_is_active=1;
 plum_line(1,STATE "LISTENING");
 plum_line(1,STATE "BUSY, recognizedPhrase='включи пример песни'");
 plum_line(1,STATE "BUSY, recognizedPhrase='включи пример песни'");
 if(searches!=1 || !replace_started || cancels!=1) sys_exit(11);
 plum_line(1,STATE "LISTENING");
 plum_line(1,STATE "BUSY, recognizedPhrase='включи свет'");
 if(searches!=1) sys_exit(12);
 plum_line(1,STATE "LISTENING");
 plum_line(1,STATE "BUSY, recognizedPhrase='включи яндекс музыку'");
 if(searches!=1 || !deactivated) sys_exit(13);
 sys_exit(0);
}
'''
code=code.replace('void _start(void)', 'void unused_entry(void)')
code=code.replace('#include "track-info.h"', '''static int spoken;
static int capture_info(const char *s){
 if(!str_equal(s,spoken?"На паузе A, исполнитель B":"Сейчас играет A, исполнитель B"))sys_exit(83);
 spoken++;return 0;
}
#define send_alice_tts(fd,s) capture_info(s)
#include "track-info.h"
#undef send_alice_tts''')
code=code.replace(part,mock+part+'\n'+'\n'.join('#undef '+line.split()[1].split('(')[0] for line in mock.splitlines() if line.startswith('#define'))+'\n')
code=code.replace('#include "plum.h"', '''#define set_ducking(...) ((void)0)
#define set_alsa_yield(...) ((void)0)
#define use_yandex() 0
#include "plum.h"
#undef set_ducking
#undef set_alsa_yield
#undef use_yandex''')
Path('.local/test-switch.c').write_text(code+test,encoding='utf8')
