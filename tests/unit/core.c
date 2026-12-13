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

static void tests(void) {
    sebeol_state s;
    sebeol_init(&s);
    for(int i=0;i<256;i++) for(int m=0;m<256;m++){
        sebeol_output a=event(&s,i,m,true,TYPE_KEY), b=event(&s,i,m,false,TYPE_KEY);
        assert(!a.consume && !b.consume && !a.count && !b.count);
    }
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
    assert(s.mode==NATIVE && event(&s,14,0,false,0).consume);
    sebeol_set_mode(&s,CONVERT_KO);
    assert(event(&s,57,0,true,CORRECT_LANGUAGE).count==0 && s.mode==CONVERT_EN);
    assert(event(&s,57,0,false,0).consume);
    assert(!event(&s,5,0,true,0).consume);
    srand(390);
    for(int i=0;i<100000;i++){
        int usage=rand()%256;
        sebeol_output o=event(&s,usage,rand()%4,rand()%2,(rand()%50)?0:rand()%4);
        assert(o.count<=B1_BATCH && !o.error);
        for(int j=0;j<o.count;j++) assert(o.taps[j].usage>0 && o.taps[j].usage<=57);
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
