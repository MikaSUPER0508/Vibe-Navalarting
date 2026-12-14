from pathlib import Path
import sys

BASE=Path(__file__).resolve().parent
sys.path.insert(0,str(BASE/'_deps'))
import PyInstaller.__main__

OUT=BASE.parents[1]/'outputs'/'NavalArt_Native_Toolkit_v1_1'
OUT.mkdir(parents=True,exist_ok=True)
PyInstaller.__main__.run([
    str(BASE/'main.py'),'--onefile','--windowed','--noconfirm','--clean',
    '--name','NavalArt_Native_Toolkit',
    '--distpath',str(OUT),'--workpath',str(BASE/'build'),'--specpath',str(BASE),
    '--paths',str(BASE/'_deps'),'--paths',str(BASE),
    '--hidden-import','PIL.Image','--exclude-module','numpy',
    '--exclude-module','PyInstaller','--exclude-module','matplotlib',
])
