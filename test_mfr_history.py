import subprocess, tempfile, unittest
from pathlib import Path
from mfr_history import label


class Summary(unittest.TestCase):
    def test_labels(self):
        for code, expected in (
            (0, None), (6, None), (0x62, None), (0x70, 'Acionamento interno'),
            (0x12, 'Destrancada · digital'), (3, 'Mecanismo anormal'),
            (256, 'Alerta de porta aberta'), (257, 'Diagnóstico RX24'),
            (258, 'Diagnóstico RX05 · campo 0x13'), (259, 'Diagnóstico RX05 · campo 0x09'),
            (512, 'Bateria · 0%'), (513, 'Bateria · 0.5%'), (712, 'Bateria · 100%'),
            (713, None), (768, 'RX05 · possível bateria de 0%'),
            (868, 'RX05 · possível bateria de 100%'), (869, None), (65535, None),
        ):
            with self.subTest(code=code):
                self.assertEqual(label(code), expected)

    def test_allowlist(self):
        source = r"""
#include "mfr_history.h"
#include <assert.h>
#define detail(p) mfr_history_detail(0,4000,0,0,p,sizeof p)
int main(void){
    uint8_t a[]={0,5,0,5,47,4,0,1,1};
    assert(detail(a)==1);
    a[8]=0;assert(detail(a)==2);
    a[4]=9;a[8]=11;assert(detail(a)==256);
    a[4]=19;assert(detail(a)==258);
    uint8_t b[]={0,35,0,18,0,0,0,0,0,1,2,0,4,0,0,0,3,8,1,0,1,1};
    assert(detail(b)==18);
    b[16]=55;assert(detail(b)==18);
    b[20]=2;assert(!detail(b));
    uint8_t c[]={24,2,1,33,0,0,32,170};
    assert(mfr_history_detail(260,1,1,1,c,8)==682);
    assert(!detail(c));
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            exe=tmp+'/projection'
            subprocess.run(['cc','-I',str(Path(__file__).parent),'-x','c','-','-o',exe],
                           input=source,text=True,check=True)
            subprocess.run([exe],check=True)
