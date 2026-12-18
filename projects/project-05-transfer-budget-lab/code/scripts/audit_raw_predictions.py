"""Run from project root or paper directory with Python 3.11. No external packages."""
import json,csv,random,collections,statistics
from pathlib import Path
root=Path(__file__).resolve().parents[1]
ex=root/'experiments'
out=root.parent/'experiment'/'runs'/'raw_audit'
out.mkdir(exist_ok=True)
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def rows(p):return csv.DictReader(p.open(encoding='utf-8-sig'))
def write(n,r):
 with (out/n).open('w',newline='') as f:
  w=csv.writer(f);w.writerows(r)
items=read(root/'selections/imagenet_val_1000_v1.json')['items']
y=[i['label'] for i in items]
assert len(set(i['rel_path'] for i in items))==1000
assert all((root/'data/imagenette2-320/val'/i['rel_path']).is_file() for i in items)
assert sorted(collections.Counter(y).values())==[100]*10
def pack(a):return sum(int(v)<<(10*k) for k,v in enumerate(a))
def get(n,k):return (n>>(10*k))&1023
stats=[['source','G','targets','contrast','delta_pp','lo95_pp','hi95_pp']]
audit=[['experiment','rows','metrics_checked','max_abs_error']]
common=['densenet121','convnext_tiny','vit_b_16','swin_t']
runs={}
for p in sorted(ex.glob('imagenet*preds')):
 clean=read(p/'clean_predictions.json')
 summary={(r['method'],int(r['gradient_budget'])):r for r in rows(root.parent/'experiment'/'runs'/p.name.removesuffix('_preds')/'imagenet_summary.csv')}
 pred={};err=[]
 for f in sorted(p.glob('*__*.json')):
  v=read(f);s=v['source'];key=(v['label'],int(v['budget']))
  assert key not in pred and v['seed'] in (None,42)
  pred[key]=v['predictions']
  r=summary[key];assert s==r['source_model']
  for t,a in pred[key].items():
   assert len(a)==len(clean[t])==1000
   vals=[x!=l for x,l,c in zip(a,y,clean[t]) if l==c]
   err.append(abs(statistics.mean(vals)-float(r['source_asr' if t==s else 'asr_'+t])))
 assert pred.keys()==summary.keys() and max(err)<1e-12
 audit.append([p.name,len(pred),len(err),max(err)])
 targets=common+['resnet50' if s=='vgg16_bn' else 'vgg16_bn']
 keys=[(m,g) for g in (20,40,80) for m in ['AdaBudget-V2-M1M2','BSR-M2-scaled','BSR-M2-fixed']]
 packed=[]
 for j,l in enumerate(y):
  ok=[clean[t][j]==l for t in targets]
  packed.append(pack(ok+[ok[k] and pred[key][t][j]!=l for key in keys for k,t in enumerate(targets)]))
 def calc(n):
  den=[get(n,k) for k in range(5)]
  for nt in (4,5):
   rates=[sum(get(n,5+5*i+k)/den[k] for k in range(nt))*100/nt for i in range(9)]
   for a in range(0,9,3):
    for b in (1,2):yield rates[a]-rates[a+b]
 rng=random.Random(20261214)
 point=list(calc(sum(packed)))
 boot=[[] for _ in point]
 for _ in range(10000):
  for x,v in zip(boot,calc(sum(rng.choices(packed,k=1000)))):x.append(v)
 runs[s]=(point,boot)
 for j,x in enumerate(boot):
  x=sorted(x)
  def quant(q):
   u=q*9999;k=int(u);return x[k]+(u-k)*(x[k+1]-x[k])
  stats.append([s,(20,40,80)[j%6//2],4+j//6,'V2 minus '+('scaled','fixed')[j%2],*[round(z,5) for z in [point[j],quant(.025),quant(.975)]]])
p1,b1=runs['resnet50'];p2,b2=runs['vgg16_bn']
for j in range(6):
 x=sorted(u-v for u,v in zip(b1[j],b2[j]))
 stats.append(['RN50 minus VGG16',(20,40,80)[j//2],4,'V2 minus '+('scaled','fixed')[j%2],*[round(z,5) for z in [p1[j]-p2[j],quant(.025),quant(.975)]]])
write('paired_macro_ci.csv',stats)
for p in sorted(ex.glob('*/predictions.csv')):
 counts=collections.defaultdict(lambda:[0,0]);n=0
 for r in rows(p):
  n+=1
  a=counts[r['target'],r['method']]
  if r['label']==r['clean_prediction']:
   a[0]+=r['label']!=r['adversarial_prediction'];a[1]+=1
 err=[]
 for r in rows(p.parent/'summary.csv'):
  if r['subset']=='full1000':
   a,b=counts[r['target'],r['method']]
   err.append(abs(a/b-float(r['asr'])))
 assert err and max(err)<1e-12,(p,max(err))
 audit.append([p.parent.name,n,len(err),max(err)])
write('raw_audit.csv',audit)
print(audit)
