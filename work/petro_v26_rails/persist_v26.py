import io,json,runpy,sys
from pathlib import Path
here=Path(__file__).resolve().parent
target=here.parents[1]/'outputs'/'Petropavlovsk_V26_Marked_Platform_Rails.na'
assert target.is_file(), str(target)
sys.stdin=io.StringIO(json.dumps({"uploads":[{"local_path":str(target),"purpose":"create_library_file","directory_id":"6af593f209c0819198ab4ff251ec66c7","library_artifact_type":"other"}]}))
runpy.run_path(str(here/'library_upload.py'),run_name='__main__')
