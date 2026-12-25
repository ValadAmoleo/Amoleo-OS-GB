"""Exercise the production NOR writer's IRQ guard on both Omega backends."""
from pathlib import Path
import argparse, ctypes as C, json, re, tempfile
ROOT=Path(__file__).resolve().parents[1]

def function(source,name):
    start=source.index(name+'(')
    start=source.rfind('\n',0,start)+1
    brace=source.index('{',start);end=brace+1;depth=1
    while depth:
        depth+=(source[end]=='{')-(source[end]=='}');end+=1
    return source[start:end]

HARNESS=r'''
#include <stdint.h>
#include <string.h>
typedef uint16_t u16;typedef uint32_t u32;typedef volatile u16 vu16;
#define IWRAM_CODE
#define FlashBase_S71 0x10000000u
static volatile u16 REG_IME;
static u16 flash[16384];static unsigned unsafe,accesses,bad_address;
static volatile u16 *flash_word(unsigned address){
    accesses++;if(REG_IME)unsafe++;
    if(address<FlashBase_S71 || address>=FlashBase_S71+sizeof(flash) || (address&1)){bad_address++;return flash;}
    return flash+(address-FlashBase_S71)/2;
}
@FUNCTIONS@
__declspec(dllexport) unsigned run(unsigned chip,unsigned ime){
    u16 data[256],original[256];unsigned i;
    memset(flash,0,sizeof(flash));flash[14]=chip;
    for(i=0;i<256;i++)data[i]=original[i]=i*17;
    unsafe=accesses=bad_address=0;REG_IME=ime;
    Save_info(0x1800,data,sizeof(data));
    return (REG_IME!=ime?1:0)|(bad_address?2:0)|(memcmp(data,original,sizeof(data))?4:0)|
           (flash[0]!=0xf0?8:0)|(unsafe?16:0)|(accesses<300?32:0);
}
__declspec(dllexport) unsigned unsafe_count(void){return unsafe;}
__declspec(dllexport) unsigned access_count(void){return accesses;}
'''

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--tcc',type=Path,required=True);a=p.parse_args();base=a.tcc.resolve()
    cc=C.CDLL(str(base/'libtcc.dll'));cc.tcc_new.restype=C.c_void_p
    for name,args in [('tcc_set_lib_path',[C.c_void_p,C.c_char_p]),('tcc_add_include_path',[C.c_void_p,C.c_char_p]),('tcc_add_library_path',[C.c_void_p,C.c_char_p]),('tcc_set_output_type',[C.c_void_p,C.c_int]),('tcc_add_file',[C.c_void_p,C.c_char_p]),('tcc_output_file',[C.c_void_p,C.c_char_p]),('tcc_delete',[C.c_void_p])]:getattr(cc,name).argtypes=args
    results=[]
    with tempfile.TemporaryDirectory(dir=ROOT/'work') as directory:
        for target in ('omega','omega-de'):
            source=(ROOT/'kernels'/target/'source/Ezcard_OP.c').read_text(encoding='utf-8')
            functions='\n'.join(function(source,name) for name in ('Read_S71NOR_ID','Save_info'))
            # Replace only the NOR bus accesses. Control flow and all REG_IME
            # operations remain the production source, including ID entry/reset.
            functions,count=re.subn(r'\*\(\(\s*vu16\s*\*\s*\)\s*\(([^()]*)\)\s*\)',r'(*flash_word(\1))',functions)
            assert count>=15 and 'vu16 *' not in functions
            for control in (False,True):
                body=functions
                if control:
                    body=body.replace('REG_IME = 0;','').replace('REG_IME = saved_ime;','')
                code=Path(directory)/(target+('-control' if control else '')+'.c')
                dll=code.with_suffix('.dll');code.write_text(HARNESS.replace('@FUNCTIONS@',body),encoding='utf-8')
                state=cc.tcc_new()
                try:
                    cc.tcc_set_lib_path(state,str(base).encode())
                    for path in [base/'include',base/'include/winapi']:cc.tcc_add_include_path(state,str(path).encode())
                    cc.tcc_add_library_path(state,str(base/'lib').encode())
                    assert cc.tcc_set_output_type(state,3)==0
                    assert cc.tcc_add_file(state,str(code).encode())==0
                    assert cc.tcc_output_file(state,str(dll).encode())==0
                finally:cc.tcc_delete(state)
                lib=C.CDLL(str(dll));lib.run.argtypes=[C.c_uint,C.c_uint];lib.run.restype=C.c_uint
                for chip in (0x2202,0x227e):
                    for ime in (0,1):
                        flags=lib.run(chip,ime)
                        assert flags==(16 if control and ime else 0),(target,control,chip,ime,flags)
                        results.append({'target':target,'chip':hex(chip),'irq_initial':ime,'guard_removed_control':control,
                                        'nor_accesses':lib.access_count(),'unprotected_accesses':lib.unsafe_count()})
                handle=lib._handle;del lib
                C.windll.kernel32.FreeLibrary.argtypes=[C.c_void_p];C.windll.kernel32.FreeLibrary(handle)
    report={'status':'pass','cases':results,'irq_state_restored':True,'guard_removal_reproduces_failure':True,
            'scope':'Actual Save_info and NOR-ID code; bus accesses instrumented to reject access with IRQs enabled. Word and buffered programming branches, both initial IME states, intact source buffer and final read-array reset. NOR timing and physical hardware are not emulated.'}
    (ROOT/'validation/settings-flash-validation.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='cases'},indent=2))

if __name__=='__main__':main()
