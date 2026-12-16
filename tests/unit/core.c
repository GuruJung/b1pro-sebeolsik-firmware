#include "sebeol.h"
#include "b1_controls.h"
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

static void tests(void) {
    language_memory();
    for (int mode=NATIVE; mode<=CONVERT_EN; mode++) {
        sebeol_state t;
        sebeol_init(&t);
        sebeol_set_mode(&t,mode);
        for (int i=0;i<256;i++) {
            sebeol_output o=event(&t,B1_ESC,i,true,TYPE_KEY);
            assert(!o.count && !o.consume && (int)t.mode==mode);
            assert(!event(&t,B1_ESC,i,false,TYPE_KEY).consume);
        }
        if (mode==CONVERT_KO) {
            event(&t,14,0,true,TYPE_KEY);event(&t,14,0,false,TYPE_KEY);
            sebeol_output o=event(&t,B1_ESC,0,true,TYPE_KEY);
            assert(o.count==1 && o.taps[0].usage==21 && t.korean && !o.consume);
            event(&t,B1_ESC,0,false,TYPE_KEY);
            event(&t,14,0,true,TYPE_KEY);event(&t,14,0,false,TYPE_KEY);
        }
        sebeol_output o=sebeol_english(&t);
        assert(o.count==(mode==NATIVE?0:mode==CONVERT_KO?2:1));
        if (o.count) assert(o.taps[o.count-1].usage==B1_LANG2 && t.mode==CONVERT_EN);
    }
    const int delays[] = {
        [B1_HOLD_ESC]=1000, [B1_HOLD_L]=1000, [B1_WAIT_LANG]=1000,
        [B1_WAIT_CTRL_DOWN]=50, [B1_WAIT_CTRL_UP]=30, [B1_WAIT_ESC]=50
    };
    for (int phase=B1_HOLD_ESC;phase<=B1_WAIT_LANG;phase++) {
        int64_t start=phase==B1_WAIT_CTRL_UP ? 50 : phase==B1_WAIT_ESC ? 80 : 0;
        int64_t due=start+delays[phase];
        b1_alarm a={phase,11,2,b1_deadline(phase,start)};
        assert(!b1_due(a,11,2,due-1) && b1_due(a,11,2,due));
        assert(!b1_due(a,12,2,due) && !b1_due(a,11,3,due));
        assert(b1_blocking(phase)==(phase!=B1_HOLD_ESC && phase!=B1_HOLD_L));
        assert(b1_deadline(phase,start+87)==due+87);
    }
    for (int value=0;value<4;value++) {
        uint8_t r[3]; b1_encode(value,r);
        assert(b1_decode(r,3)==value && !b1_decode(r,2));
        r[2]^=1;assert(!b1_decode(r,3));
    }
    for (int c=B1_RED;c<=B1_BLUE;c++) {
        int count=0;
        for (int i=0;i<8;i++) {
            int frame=b1_frame(c,i);
            if (frame==B1_RESTORE) break;
            assert(frame==(i%2?c:B1_DARK));
            count+=frame!=B1_DARK;
        }
        assert(count==(c==B1_BLUE?3:2));
    }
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
            assert(o.taps[j].usage>0 && o.taps[j].usage<=57);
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
