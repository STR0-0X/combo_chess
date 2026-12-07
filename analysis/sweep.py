import copy, io, contextlib, random
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import simulate as S, engine as cc

def quiet_run(agent, n, cfg):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        r = S.run(agent, n, cfg)
    return r

def stat(agent, n, cfg):
    tot_kb = None; plies=[]; resp=[]; hist=S.Counter(); best=[]
    from collections import Counter
    agg=Counter(); opens=Counter(); mats=[]; ffs=[]
    for i in range(n):
        st = S.play(agent, i, cfg)
        plies.append(st['plies']); resp.append(st['respawn_total'])
        agg.update(st['kills_by']); opens.update(st['opens'])
        hist.update(st['turn_kill_hist'])
        mats.append(st['mat_w']+st['mat_b']); ffs.append(st['ff'])
        best.append(max(st['best_w'],st['best_b']))
    tot=sum(agg.values()) or 1
    th=sum(hist.values()) or 1
    return dict(plies=sum(plies)/n, resp=sum(resp)/n, agg=agg, opens=opens,
                share={k:agg[k]/tot for k in 'PNBRQK'},
                multi=(th-hist[1])/th, big=(hist[3]+hist[4]+hist[5]+hist[6])/th,
                mat=sum(mats)/n, ff=sum(ffs)/n, best=sum(best)/n)

N=250
base = copy.deepcopy(S.DEFAULT_CFG)

print("ROOK PENETRATION  (greedy)")
print(" pen  turns  rook%  rook k/atk  multi-kill turns  3+kill turns")
for pen in [0,1,2,3,4]:
    c=copy.deepcopy(base); c['rook_penetration']=pen
    s=stat('greedy',N,c)
    print(f"  {pen}   {s['plies']:5.1f}  {s['share']['R']:5.1%}   "
          f"{s['agg']['R']/max(s['opens']['R'],1):5.2f}      "
          f"{s['multi']:8.1%}        {s['big']:6.1%}")

print("\nPAWN MAX CAPTURES  (greedy)")
print(" cap  turns  pawn%  pawn k/atk  3+kill turns")
for pc in [1,2,3,4]:
    c=copy.deepcopy(base); c['pawn_chain']=pc
    s=stat('greedy',N,c)
    print(f"  {pc}   {s['plies']:5.1f}  {s['share']['P']:5.1%}   "
          f"{s['agg']['P']/max(s['opens']['P'],1):5.2f}      {s['big']:6.1%}")

print("\nBISHOP MIN RANGE  (greedy)")
print(" min  turns  bish%  bish k/atk  attacks/game")
for mr in [1,2,3,4,5]:
    c=copy.deepcopy(base); c['bishop_min_range']=mr
    s=stat('greedy',N,c)
    print(f"  {mr}   {s['plies']:5.1f}  {s['share']['B']:5.1%}   "
          f"{s['agg']['B']/max(s['opens']['B'],1):5.2f}      "
          f"{s['opens']['B']/N:5.2f}")

print("\nPAWN RESPAWN COST  (greedy)")
print(" cost  turns  respawns/game  material left")
for pc in [1,2,3,4]:
    c=copy.deepcopy(base); c['cost']['P']=pc
    s=stat('greedy',N,c)
    print(f"  {pc}   {s['plies']:5.1f}     {s['resp']:5.2f}        {s['mat']:5.1f}")

print("\nRESPAWNS PER TURN  (greedy)")
print(" n   turns  respawns/game  material left")
for rp in [0,1,2]:
    c=copy.deepcopy(base); c['respawns_per_turn']=rp
    s=stat('greedy',N,c)
    print(f"  {rp}   {s['plies']:5.1f}     {s['resp']:5.2f}        {s['mat']:5.1f}")
