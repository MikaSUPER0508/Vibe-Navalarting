from pathlib import Path
import json,xml.etree.ElementTree as E,numpy as np,sys
D=Path('work/petro_20261114');p=json.loads((D/'parts.json').read_text('utf8'));r=json.loads((D/'build_report.json').read_text('utf8'));print('levels',r['horizontal_levels']);print('mast',[(q['a'],q['b']) for q in p if q['label']=='Primary mast']);print('sha',__import__('hashlib').sha256((D/'candidate.na').read_bytes()).hexdigest());print('shaft',[(s['source_component'],len(s['rings'])) for s in r['shaft_reference']])
