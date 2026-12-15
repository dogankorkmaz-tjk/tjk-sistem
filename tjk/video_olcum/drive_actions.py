import json,subprocess,os,sys,glob
sys.path.insert(0,os.path.dirname(__file__)); import run as R
shard,N=int(sys.argv[1]),int(sys.argv[2])
S=json.load(open('data/analiz/t251_ornek300.json'))
done=set()
for f in glob.glob('data/analiz/t251_sonuc*.jsonl')+glob.glob('data/analiz/t251/*.jsonl'):
    done|={json.loads(l)['video'] for l in open(f)}
os.makedirs('data/analiz/t251',exist_ok=True)
out=f'data/analiz/t251/shard{shard}.jsonl'
def push():
    subprocess.run('git config user.name github-actions; git config user.email actions@users.noreply.github.com; git add data/analiz/t251; git commit -qm "T251 kısmi sonuç shard%d"; for i in 1 2 3 4 5; do git pull --rebase -q && git push -q && break; sleep 8; done'%shard,shell=True)
n=0
for i,r in enumerate(S):
    if i%N!=shard or r['video'] in done: continue
    f=f'/tmp/c{shard}.mp4'
    if subprocess.run(['curl','-s','-m','90','-o',f,r['video']]).returncode: continue
    try: o=R.run(f)
    except Exception as e: o={'hata':str(e)[:80]}
    o.update(video=r['video'],at=r['at'],at_id=r['at_id'],hip=r['hip'],pist=r['pist'],durum=r['durum'],p400=r['p400'],tur=r['tur'],pdur=r['pdur'])
    open(out,'a').write(json.dumps(o,ensure_ascii=False)+'\n'); n+=1
    if n%15==0: push()
push()
