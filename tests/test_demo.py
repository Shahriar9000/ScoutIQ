import json, subprocess, sys
from pathlib import Path

def test_demo(tmp_path):
    script=Path(__file__).resolve().parents[1]/'scripts/demo_data.py'
    subprocess.run([sys.executable,str(script)],cwd=tmp_path,check=True)
    rows=[json.loads(x) for x in (tmp_path/'data/demo.jsonl').read_text().splitlines()]
    assert len(rows)==240
    assert len({x['event_id'] for x in rows})==240
    assert all(x['source']=='synthetic' and x['completed']<=x['passes'] for x in rows)
