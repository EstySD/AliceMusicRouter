// Match combinations of question, subject and present playback, in either order.
static int track_question(const char *s){
#define W(x) str_has_word(s,x)
#define P(x) str_has_word_prefix(s,x)
    if(is_explicit_search(s) || W("добавь") || W("переключи") || W("поставь") ||
       W("пропусти") || W("удали") || W("выключи") || W("останови") ||
       P("следующ") || P("предыдущ") || P("вчера") || W("играла") ||
       W("играл") || W("играло") || W("будет") || W("радио") ||
       P("фильм") || P("сериал") || P("театр") || P("футбол") ||
       P("погод") || P("гитар") || P("пианин") || P("телевиз") ||
       P("будильник") || P("таймер") || P("новост") || P("шахмат") ||
       P("книг") || P("кино") || W("был") || W("была") || W("было") ||
       W("нравится") || W("любишь") || W("сколько") || W("дальше") ||
       W("найди") || W("спой") || W("покажи") || W("громче") ||
       W("тише") || W("продолжи") || W("повтори"))return 0;
    int what=W("что")||W("че")||W("чё")||W("чо");
    int who=W("кто")||W("чья")||W("чей")||W("кого");
    int ask=what||who||P("како")||W("какая")||W("какую")||W("назови")||
        W("подскажи")||W("скажи")||W("определи")||W("распознай")||W("узнай");
    int song=P("трек")||P("трэк")||P("песн")||P("песен")||P("композици")||
        P("мелоди")||P("музык")||P("сингл");
    int artist=P("исполнител")||P("певец")||P("певиц")||P("артист")||
        P("автор")||P("групп");
    int playing=W("играет")||W("звучит")||W("слушаю")||W("слушаем")||
        W("включено")||W("включена")||W("включен")||W("включён");
    int sings=W("поёт")||W("поет")||W("поют")||W("исполняет")||
        W("исполняют")||W("читает")||W("спел")||W("спела");
    int naming=P("называ")||P("названи");
    int current=P("текущ")||W("сейчас")||W("это")||W("этот")||W("этой");
    if(playing && (ask||naming) && (!who||!W("в")||song))return 1;
    if(who && W("вокале"))return 1;
    if(who && sings && (!W("читает")||song||current))return 1;
    if(song && (ask||naming||P("текущ")||artist))return 1;
    if(artist && (ask||naming) && (current||P("исполнител")||P("артист")))return 1;
    return 0;
#undef P
#undef W
}
static void announce_track(int fd){
    if(!spotify_device_is_active || yandex_music_active ||
       playback_status==0 || !current_track_name[0]){
        log_msg("[info] native fallback\n");return;
    }
    char phrase[320]; int n=0;
    const char *parts[]={playback_status==2?"На паузе ":"Сейчас играет ",
        current_track_name,current_artist_name[0]?", исполнитель ":"",current_artist_name,0};
    for(int i=0;parts[i];i++){
        for(const char *p=parts[i];*p && n<319;p++)
            phrase[n++]=(*p=='<' || *p=='>' || *p=='&')?' ':*p;
    }
    phrase[n]=0;
    log_msg(playback_status==2?"[info] paused\n":"[info] playing\n");
    if(send_alice_tts(fd,phrase))log_msg("[info] speech write failed\n");
}
