"""Explicitly synthetic fixtures, not actual MLS statistics."""
import json, random
from pathlib import Path
from datetime import datetime, timedelta, timezone
r=random.Random(42); path=Path('data/demo.jsonl'); path.parent.mkdir(exist_ok=True)
with path.open('w') as f:
    for g in range(20):
        for t in range(3):
            for p in range(4):
                row=dict(event_id=f'demo:{g}:{t}:{p}',game_id=f'demo:{g}',player_id=f'demo:{t}:{p}',team_id=f'demo:{t}',player_name=f'Demo Player {t}-{p}',team_name=['Vancouver Whitecaps (synthetic)','Demo Club B','Demo Club C'][t],position='CM',season=2025,event_time=(datetime(2025,1,1,tzinfo=timezone.utc)+timedelta(days=g)).isoformat(),minutes=90.,xg=r.random()/2,shots=float(r.randint(0,4)),passes=50.,completed=float(r.randint(30,49)),expected_completed=40.,source='synthetic')
                f.write(json.dumps(row)+'\n')
print(path)
