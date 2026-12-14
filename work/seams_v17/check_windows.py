from pathlib import Path
source=Path(__file__).resolve().parents[2]/'work/group8_v15/check_windows.py'
code=source.read_text('utf-8').replace("(D/'previous_parts.json')","(D/'input_parts.json')")
code=code.replace("['bridge_window','lower_bridge_window']","['bridge_window','lower_bridge_window','bridge_porthole','bridge_side_porthole']")
exec(compile(code,str(source),'exec'))
