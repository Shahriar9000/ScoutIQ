"""Convert ASA xG/xPass game rows into a canonical event contract; fail on ambiguous keys."""
import argparse, json
from pathlib import Path
import pandas as pd

def col(df, *names):
    for n in names:
        if n in df.columns: return df[n]
    raise ValueError(f'Missing {names}; available: {list(df.columns)}')

def normalize(folder, season):
    x = pd.read_parquet(folder/'player_xg_by_game.parquet')
    p = pd.read_parquet(folder/'player_xpass_by_game.parquet')
    games = pd.read_parquet(folder/'games.parquet')
    players = pd.read_parquet(folder/'players.parquet')
    teams = pd.read_parquet(folder/'teams.parquet')
    keys=['player_id','team_id','game_id']
    a=x[keys].copy(); a['minutes']=col(x,'minutes_played','minutes'); a['xg']=col(x,'xgoals','xg'); a['shots']=col(x,'shots'); a['position']=col(x,'general_position','position')

    # Normalize passing statistics using the actual ASA API columns.
    b = p[keys].copy()

    b["passes"] = pd.to_numeric(
        p["attempted_passes"], errors="coerce"
    )

    pass_rate = pd.to_numeric(
        p["pass_completion_percentage"], errors="coerce"
    ).clip(lower=0, upper=1)

    expected_rate = pd.to_numeric(
        p["xpass_completion_percentage"], errors="coerce"
    ).clip(lower=0, upper=1)

    # Completion percentage is stored as a fraction (e.g., 0.8125 = 81.25%).
    # Estimated completed passes are rounded back to a whole number.
    b["completed"] = (b["passes"] * pass_rate).round()

    # Expected completions are continuous estimates.
    b["expected_completed"] = b["passes"] * expected_rate


    a=a.merge(b,on=keys,how='inner',validate='one_to_one')
    g=games[['game_id']].copy(); g['event_time']=pd.to_datetime(col(games,'date_time_utc'),utc=True)
    a=a.merge(g,on='game_id',validate='many_to_one')

    for df,key,aliases,out in [(players,'player_id',('player_name','name'),'player_name'),(teams,'team_id',('team_name','name'),'team_name')]:
        d=df[[key]].copy(); d[out]=col(df,*aliases); a=a.merge(d,on=key,validate='many_to_one')

    a['season']=int(season); a=a.dropna(); a=a[a.minutes>0]; a['source']='asa'; a['event_id']=a[keys].astype(str).agg(':'.join,axis=1)
    if a.empty: raise ValueError('No complete matched observations')
    print(f'Joined {len(a)} complete records from {len(x)} xG and {len(p)} xPass rows; unmatched/missing excluded.')
    return a.sort_values(['event_time','event_id'])

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--snapshot',type=Path,required=True); p.add_argument('--season',type=int,default=2025); p.add_argument('--out',type=Path,default=Path('data/events.jsonl')); a=p.parse_args(); df=normalize(a.snapshot,a.season); a.out.parent.mkdir(parents=True,exist_ok=True); df.to_json(a.out,orient='records',lines=True,date_format='iso'); print(a.out)
