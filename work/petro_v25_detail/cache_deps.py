import zipfile,os
from pathlib import Path
root=Path.home()/'AppData/Local/pip/cache/http-v2'
wanted=('unitypy','lz4','brotli','astc_encoder','texture2ddecoder','pyfmodex','fmod_toolkit','etcpak','archspec','attrs','fsspec')
for d,_,files in os.walk(root):
 for f in files:
  if not f.endswith('.body'):continue
  p=Path(d)/f
  try:
   with p.open('rb') as h:
    if h.read(4)!=b'PK\x03\x04':continue
   with zipfile.ZipFile(p) as z:
    info=next((j for j in z.namelist() if j.endswith('.dist-info/WHEEL')),None)
    if info and info.lower().startswith(wanted):
     w=z.read(info).decode('utf8')
     print(p.name,info,w.split('Tag:')[-1].strip(),flush=True)
     if 'cp312' in w or 'cp38-abi3t' in w or 'py3-none-any' in w or ('abi3-win_amd64' in w):
      for n in z.namelist():
       np=Path(n)
       assert not np.is_absolute() and '..' not in np.parts
      z.extractall(Path('work/petro_v25_detail/cached_deps'))
  except (OSError,zipfile.BadZipFile):pass


