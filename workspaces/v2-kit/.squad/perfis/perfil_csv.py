import csv,sys,re,collections
from decimal import Decimal
rows=list(csv.DictReader(open(sys.argv[1],newline='',encoding='utf-8')))
print("linhas",len(rows),"cols",list(rows[0].keys()))
for c in rows[0]:
    v=[r[c] for r in rows]
    print(c,"vazios",sum(1 for x in v if x.strip()==''),"distintos",len(set(v)),"espaco_borda",sum(1 for x in v if x!=x.strip()))
print("status",collections.Counter(r['status'] for r in rows))
print("valor formatos",collections.Counter(re.sub(r'\d','9',r['valor']) for r in rows))
print("cpf formatos",collections.Counter(re.sub(r'\d','9',r['cliente_cpf']) for r in rows))
print("cpf digitos len",collections.Counter(len(re.sub(r'\D','',r['cliente_cpf'])) for r in rows))
for c in ('criado_em_utc','atualizado_em_utc'):
    print(c,collections.Counter(re.sub(r'\d','9',r[c]) for r in rows),min(r[c] for r in rows),max(r[c] for r in rows))
g=collections.defaultdict(list)
for r in rows:g[r['pedido_id']].append(r)
print("pedidos distintos",len(g))
for k,l in g.items():
    if len(l)>1:
        ident=len({tuple(x.values()) for x in l})==1
        mx=max(x['atualizado_em_utc'] for x in l)
        top=[x for x in l if x['atualizado_em_utc']==mx]
        conf=len({tuple(x.values()) for x in top})>1
        print("dup",k,"n",len(l),"identicas",ident,"empate_conteudo_diferente",conf,"status",[x['status'] for x in l])
print("perto meia-noite BRT (criado UTC 00:00-03:00):",[r['pedido_id'] for r in rows if r['criado_em_utc'][11:13] in('00','01','02')])
print("sem cpf",[r['pedido_id'] for r in rows if not re.sub(r'\D','',r['cliente_cpf'])])
print("atualizado<criado",[r['pedido_id'] for r in rows if r['atualizado_em_utc']<r['criado_em_utc']])
