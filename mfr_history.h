#pragma once
#include <stdint.h>
#define LOCAL_HISTORY_DETAIL mfr_history_detail

// Allowlisted summaries only. Never retain a credential, user index or raw TLV.
static uint16_t mfr_history_detail(unsigned profile,unsigned cluster,unsigned src,
                                   unsigned dst,const uint8_t *p,unsigned n){
    if(profile==260 && cluster==1 && src==1 && dst==1 && n>=7 &&
       (p[0]&~0x10u)==8 && p[3]==0x21 && p[4]==0){
        if(((n==8 && p[2]==1 && p[5]==0) || (n==7 && p[2]==10)) &&
           p[n-2]==0x20 && p[n-1]<=200)return 0x200+p[n-1];
    }
    if(profile || cluster!=4000 || src || dst || n<4 || 256u*p[2]+p[3]!=n-4)return 0;
    if(p[1]==36 && n==4)return 0x101;
    if(p[1]==5 && n==9 && p[5]==4 && !p[6] && p[7]==1){
        if(p[4]==47 && p[8]<=2)return (uint16_t[]){2,1,3}[p[8]];
        if(p[4]==9)return p[8]==11?0x100:0x103;
        if(p[4]==19)return 0x102;
    }
    if(p[1]==5 && n==12 && !p[6] && p[7]==4){
        if(p[4]==10 && p[5]==2 && !p[8] && !p[9] && !p[10] && p[11]<=100)
            return 0x300+p[11];
    }
    if(p[1]!=35 || n<9)return 0;
    unsigned state=0,method=0;
    for(unsigned i=9;i<n;){
        if(n-i<4)return 0;
        unsigned f=p[i],kind=p[i+1],size=256u*p[i+2]+p[i+3];
        i+=4;
        if(size>n-i)return 0;
        if(f==8){
            if(kind!=1 || size!=1 || state || p[i]>1)return 0;
            state=1+p[i];
        }else if((f>=1 && f<=5) || f==7){
            if(method || size!=4 || (f!=2 && f!=5 && kind!=2))return 0;
            if((f==3 || f==4) && (p[i] || p[i+1] || p[i+2] || p[i+3]!=1))return 0;
            method=f;
        }
        i+=size;
    }
    return state|(method<<4);
}
