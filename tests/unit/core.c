#include "sebeol.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static sebeol_output event(sebeol_state *s, int u, int mods, bool down, int action) {
    return sebeol_process(s,(sebeol_input){u,mods,down,action,0});
}
static void show(sebeol_output o) {
    assert(!o.error);
    for (int i=0;i<o.count;i++) putchar(sebeol_ascii(o.taps[i].usage,o.taps[i].shift));
}

static void mode_key(sebeol_state *s, enum sebeol_mode expected) {
    sebeol_output o=event(s,11,0,true,TOGGLE_MODE);
    assert(o.consume && !o.count && s->mode==expected);
    assert(event(s,11,0,false,TYPE_KEY).consume);
}

static void language_memory(void) {
    sebeol_state s;
    sebeol_init(&s);
    assert(s.mode==CONVERT_EN && !s.korean);
    assert(event(&s,B1_CAPS,0,true,TYPE_KEY).consume && s.mode==CONVERT_KO);
    sebeol_reset(&s); /* Transmission failure, not a new connection. */
    assert(s.mode==NATIVE && !s.korean);
    assert(event(&s,B1_CAPS,0,false,TYPE_KEY).consume);
    sebeol_init(&s);
    mode_key(&s,NATIVE);
    /* Native Caps passes through. Remember only the first press. */
    for (int repeat=0;repeat<2;repeat++) {
        sebeol_output o=event(&s,B1_CAPS,0,true,TYPE_KEY);
        assert(!o.consume && !o.count && s.mode==NATIVE);
    }
    mode_key(&s,CONVERT_KO);
    assert(!event(&s,B1_CAPS,0,false,TYPE_KEY).consume);
    mode_key(&s,NATIVE);
    assert(!event(&s,B1_CAPS,0,true,TYPE_KEY).consume);
    assert(!event(&s,B1_CAPS,0,false,TYPE_KEY).consume);
    mode_key(&s,CONVERT_EN);
    assert(!event(&s,14,0,true,TYPE_KEY).consume);
    assert(!event(&s,14,0,false,TYPE_KEY).consume);
    for(int i=0;i<3;i++) {
        mode_key(&s,NATIVE);
        assert(!event(&s,B1_CAPS,1,true,TYPE_KEY).consume);
        assert(!event(&s,B1_CAPS,0,false,TYPE_KEY).consume);
        mode_key(&s,CONVERT_EN);
    }
    mode_key(&s,NATIVE);
    assert(!event(&s,B1_CAPS,0,true,TYPE_KEY).consume);
    assert(!event(&s,B1_CAPS,0,false,TYPE_KEY).consume);
    mode_key(&s,CONVERT_KO);
    mode_key(&s,NATIVE);
    mode_key(&s,CONVERT_KO);
    assert(event(&s,57,0,true,CORRECT_LANGUAGE).consume);
    assert(event(&s,57,0,false,TYPE_KEY).consume);
    mode_key(&s,NATIVE);
    mode_key(&s,CONVERT_EN);
    assert(event(&s,B1_CAPS,0,true,TYPE_KEY).consume);
    assert(event(&s,B1_CAPS,0,false,TYPE_KEY).consume);
    assert(s.mode==CONVERT_KO);
    event(&s,0,0,true,CHANGE_HOST);
    assert(s.mode==CONVERT_EN && !s.korean);
    assert(event(&s,B1_CAPS,0,true,TYPE_KEY).consume);
    assert(event(&s,B1_CAPS,0,false,TYPE_KEY).consume);
    assert(s.mode==CONVERT_KO);
    event(&s,14,0,true,TYPE_KEY);
    event(&s,14,0,false,TYPE_KEY);
    sebeol_output out=event(&s,11,0,true,TOGGLE_MODE);
    assert(out.count==1 && out.taps[0].usage==21 && s.mode==NATIVE);
    assert(event(&s,11,0,false,TYPE_KEY).consume);
    mode_key(&s,CONVERT_KO);
}

static void escape_sync(void) {
    sebeol_state s;
    sebeol_init(&s);
    for (int mode=NATIVE;mode<=CONVERT_EN;mode++) {
        for (int mods=0;mods<=255;mods++) {
            sebeol_set_mode(&s,mode);
            bool sync=mode!=NATIVE && !mods;
            sebeol_output down=event(&s,B1_ESC,mods,true,TYPE_KEY);
            sebeol_output held=event(&s,B1_ESC,0,true,TYPE_KEY);
            sebeol_output up=event(&s,B1_ESC,0,false,TYPE_KEY);
            assert(!down.consume && !held.consume && !up.consume);
            assert(down.count==sync && !held.count && !up.count);
            if (sync) assert(down.taps[0].usage==0x91 && !down.taps[0].shift);
            assert(!event(&s,B1_ESC,0,false,TYPE_KEY).count);
            assert((int)s.mode==(sync?CONVERT_EN:mode));
        }
    }
    sebeol_set_mode(&s,CONVERT_KO);
    event(&s,14,0,true,TYPE_KEY);
    event(&s,14,0,false,TYPE_KEY);
    sebeol_output o=event(&s,B1_ESC,0,true,TYPE_KEY);
    assert(!o.consume && o.count==2 && o.taps[0].usage==21 && o.taps[1].usage==B1_LANG2);
    assert(!s.pending && !s.korean && s.mode==CONVERT_EN && s.guard_on_esc_up);
    o=event(&s,B1_ESC,0,false,TYPE_KEY);
    assert(!o.consume && !o.count);
    assert(!s.korean && s.mode==CONVERT_EN);
    mode_key(&s,NATIVE);
    mode_key(&s,CONVERT_EN);
    /* Even an alpha key consumed by conversion makes Esc a chord. */
    sebeol_set_mode(&s,CONVERT_KO);
    assert(event(&s,9,0,true,TYPE_KEY).consume);
    assert(!event(&s,B1_ESC,0,true,TYPE_KEY).count && s.mode==CONVERT_KO);
    o=event(&s,B1_ESC,0,false,TYPE_KEY);
    assert(!o.consume && !o.count && s.mode==CONVERT_KO);
    assert(event(&s,9,0,false,TYPE_KEY).consume);
    event(&s,B1_ESC,0,true,TYPE_KEY);
    event(&s,225,0,true,TYPE_KEY);
    event(&s,225,0,false,TYPE_KEY);
    assert(!event(&s,B1_ESC,0,false,TYPE_KEY).count && s.mode==CONVERT_EN);
    assert(!s.esc_repeat_until);
    event(&s,B1_ESC,0,true,TYPE_KEY);
    event(&s,0,0,true,CHANGE_HOST);
    sebeol_set_mode(&s,CONVERT_KO);
    assert(!event(&s,B1_ESC,0,false,TYPE_KEY).count && s.mode==CONVERT_KO);
}

static void timed_esc(sebeol_state *s, int64_t down, int64_t up, bool suppressed) {
    sebeol_output a=sebeol_process(s,(sebeol_input){B1_ESC,0,true,TYPE_KEY,down});
    sebeol_output b=sebeol_process(s,(sebeol_input){B1_ESC,0,false,TYPE_KEY,up});
    assert(a.consume==suppressed && b.consume==suppressed);
    assert(!b.count && a.count==!suppressed);
    if (!suppressed) assert(a.taps[0].usage==B1_LANG2);
    assert(s->mode==CONVERT_EN && !s->esc_down);
}

static void escape_repeat(void) {
    sebeol_state s;
    sebeol_init(&s);
    sebeol_set_mode(&s,CONVERT_KO);
    timed_esc(&s,1,50,false);
    timed_esc(&s,100,125,true);
    timed_esc(&s,1049,1050,true);
    timed_esc(&s,1050,1070,true); /* 1000 ms from release previously leaked */
    timed_esc(&s,1071,1090,true);
    timed_esc(&s,1549,1550,true);
    timed_esc(&s,1550,1570,false); /* never extend the first window */
    timed_esc(&s,1571,1572,false); /* started in English */
    for (int delta=1499;delta<=1501;delta++) {
        sebeol_set_mode(&s,CONVERT_KO);
        timed_esc(&s,2000,6000,false); /* long hold */
        timed_esc(&s,6000+delta,8000,delta<1500);
    }
    sebeol_init(&s);
    sebeol_set_mode(&s,CONVERT_KO);
    timed_esc(&s,1100,1150,false);
    assert(!event(&s,14,0,true,TYPE_KEY).consume);
    assert(!event(&s,14,0,false,TYPE_KEY).consume);
    timed_esc(&s,1200,1220,false);
    sebeol_set_mode(&s,CONVERT_KO);
    timed_esc(&s,1250,1300,false);
    mode_key(&s,NATIVE);
    mode_key(&s,CONVERT_EN);
    timed_esc(&s,1350,1370,false);
    sebeol_set_mode(&s,CONVERT_KO);
    timed_esc(&s,1400,1450,false);
    assert(sebeol_process(&s,(sebeol_input){B1_ESC,0,true,TYPE_KEY,1500}).consume);
    event(&s,0,0,true,CHANGE_HOST);
    assert(event(&s,B1_ESC,0,false,TYPE_KEY).consume);
    assert(s.mode==CONVERT_EN);
    timed_esc(&s,1550,1570,false);
}

static void tests(void) {
    language_memory();
    escape_sync();
    escape_repeat();
    sebeol_state s;
    sebeol_init(&s);
    mode_key(&s,NATIVE);
    for(int i=0;i<256;i++) for(int m=0;m<256;m++){
        sebeol_output a=event(&s,i,m,true,TYPE_KEY), b=event(&s,i,m,false,TYPE_KEY);
        assert(!a.consume && !b.consume && !a.count && !b.count);
    }
    sebeol_init(&s);
    mode_key(&s,NATIVE);
    assert(!event(&s,B1_CAPS,0,true,TYPE_KEY).consume);
    assert(!event(&s,B1_CAPS,0,false,TYPE_KEY).consume);
    assert(event(&s,11,0,true,TOGGLE_MODE).consume && s.mode==CONVERT_KO);
    assert(event(&s,11,0,false,TYPE_KEY).consume);
    for(int i=33;i<127;i++){
        sebeol_tap t=sebeol_key(i);
        assert(t.usage && sebeol_ascii(t.usage,t.shift)==i);
    }
    for(int i=0;i<2;i++){
        int u=i?B1_CAPS:B1_SPACE;
        int mods=i?0:32;
        sebeol_output o=event(&s,u,mods,true,0);
        assert(o.count==1 && o.consume && o.taps[0].usage==B1_CAPS && !o.taps[0].shift);
        assert(event(&s,u,mods,true,0).count==0);
        assert(event(&s,u,0,false,0).consume);
        assert(s.mode==(i?CONVERT_KO:CONVERT_EN));
    }
    assert(!event(&s,6,8,true,0).consume);
    assert(!event(&s,6,0,false,0).consume);
    assert(event(&s,14,0,true,0).count==0 && s.pending=='r');
    assert(event(&s,42,0,true,0).consume && !s.pending);
    assert(event(&s,42,0,false,0).consume);
    assert(event(&s,14,0,false,0).consume);
    event(&s,14,0,true,0);
    assert(event(&s,40,0,true,0).count==1 && !s.pending);
    event(&s,0,0,true,CHANGE_HOST);
    assert(s.mode==CONVERT_EN && event(&s,14,0,false,0).consume);
    sebeol_set_mode(&s,CONVERT_KO);
    assert(event(&s,57,0,true,CORRECT_LANGUAGE).count==0 && s.mode==CONVERT_EN);
    assert(event(&s,57,0,false,0).consume);
    assert(!event(&s,5,0,true,0).consume);
    srand(390);
    for(int i=0;i<100000;i++){
        int usage=rand()%256;
        sebeol_output o=event(&s,usage,rand()%4,rand()%2,(rand()%50)?0:rand()%4);
        assert(o.count<=B1_BATCH && !o.error);
        for(int j=0;j<o.count;j++) {
            if (o.taps[j].usage==B1_LANG2)
                assert(usage==B1_ESC && !o.consume && !o.taps[j].shift && s.mode==CONVERT_EN);
            else assert(o.taps[j].usage>0 && o.taps[j].usage<=57);
        }
    }
    puts("core OK");
}

int main(int argc, char **argv) {
    if (argc==1) { tests(); return 0; }
    if (strcmp(argv[1],"--stream")) return 2;
    char buf[2048];
    while(fgets(buf,sizeof buf,stdin)){
        sebeol_state s;
        sebeol_init(&s);
        sebeol_set_mode(&s,CONVERT_KO);
        for(char *p=buf; *p && *p!='\n'; p++){
            sebeol_tap k=sebeol_key(*p);
            assert(k.usage);
            sebeol_output o=event(&s,k.usage,k.shift?2:0,true,0);
            show(o);
            if(!o.consume) putchar(*p);
            assert(event(&s,k.usage,0,false,0).consume==o.consume);
        }
        show(sebeol_flush(&s));
        putchar('\n');
    }
    return 0;
}
