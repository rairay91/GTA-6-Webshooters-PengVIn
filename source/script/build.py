"""data/*.json + the sounds -> the finished VISE script: build.py [folder]   (default: the scripts folder of your launcher)"""
import json,os,re,shutil,sys
H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,os.path.join(H,'..','converter')); import config
O=sys.argv[1] if len(sys.argv)>1 else config.SCRIPTS; A=os.path.join(O,'webswing'); os.makedirs(A,exist_ok=True); q=lambda s:'"'+s+'"'
P=json.load(open(config.data('patchlist.json'))); W=json.load(open(config.data('webmodels.json'))) if os.path.exists(config.data('webmodels.json')) else {'strands':[]}
rows=[f"    {{ dict = {q(v['dict'])}, clips = {{ "+', '.join(f'{k} = {q(c)}' for k,c in v['clips'].items())+' }, ms = { '+', '.join(f'{k} = {m}' for k,m in v['ms'].items())+' } }' for v in P.values()]
row=lambda m:f"{{ len = {m['len']}, name = {q(m['name'])}, axis = {q(m['axis'])}, from = {m['from']} }}"
t=open(os.path.join(H,'web_swing.template.luau'),encoding='utf-8').read().replace('--DICTS--',',\n'.join(rows)).replace('--CARRIER--','prop_am_orn_clown_01b')   # any small model will do, it is invisible
t=t.replace('--STRANDS--',',\n'.join('    '+row(m) for m in W['strands'])).replace('--FAN--',row(W['fan']) if W.get('fan') else 'nil')
open(os.path.join(O,'web_swing.luau'),'w',encoding='utf-8',newline='\n').write(t); n=0
for f in os.listdir(config.SRC):
    if f.endswith('.wav'): shutil.copy(os.path.join(config.SRC,f),os.path.join(A,re.sub('WestSausage_|Player_Grappling_','',f))); n+=1
print('script ->',O,len(P),'animation dictionaries,',n,'sounds,',len(W['strands']),'web models')
