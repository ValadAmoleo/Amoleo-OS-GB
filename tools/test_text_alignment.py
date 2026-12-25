"""Check Chunky's actual ink centring, selection baselines and popup padding."""
from pathlib import Path
import argparse, ctypes as C, json, tempfile
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--tcc',type=Path,required=True);a=p.parse_args();base=a.tcc.resolve()
    with tempfile.TemporaryDirectory(dir=ROOT/'work') as folder:
        cc=C.CDLL(str(base/'libtcc.dll'));cc.tcc_new.restype=C.c_void_p
        for name,args in [('tcc_set_lib_path',[C.c_void_p,C.c_char_p]),('tcc_add_include_path',[C.c_void_p,C.c_char_p]),('tcc_add_library_path',[C.c_void_p,C.c_char_p]),('tcc_set_output_type',[C.c_void_p,C.c_int]),('tcc_add_file',[C.c_void_p,C.c_char_p]),('tcc_output_file',[C.c_void_p,C.c_char_p]),('tcc_delete',[C.c_void_p])]:
            getattr(cc,name).argtypes=args
        state=cc.tcc_new();dll=Path(folder)/'alignment.dll'
        try:
            cc.tcc_set_lib_path(state,str(base).encode())
            for path in [base/'include',base/'include/winapi',ROOT/'common']:
                cc.tcc_add_include_path(state,str(path).encode())
            cc.tcc_add_library_path(state,str(base/'lib').encode())
            assert cc.tcc_set_output_type(state,3)==0
            assert cc.tcc_add_file(state,str(ROOT/'tests/text_alignment.c').encode())==0
            assert cc.tcc_output_file(state,str(dll).encode())==0
        finally:cc.tcc_delete(state)
        lib=C.CDLL(str(dll));lib.run_tests.restype=lib.check_count.restype=C.c_uint
        failures=lib.run_tests();checks=lib.check_count()
        handle=lib._handle;del lib
        C.windll.kernel32.FreeLibrary.argtypes=[C.c_void_p];C.windll.kernel32.FreeLibrary(handle)
        assert failures==0,'Visible text alignment failed'
    report={'status':'pass','checks':checks,'centred_ink_error_pixels_max':1,
            'chunky_settings_padding_pixels_min':7,'chunky_popup_padding_pixels_min':9,
            'scope':'Production renderer, printable glyphs and representative headings; actual ink bounds, right alignment, settings/popup heading centres, equal row padding and vertical centring.'}
    (ROOT/'work/theme-tool/text-alignment-validation.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,indent=2))

if __name__=='__main__':main()
