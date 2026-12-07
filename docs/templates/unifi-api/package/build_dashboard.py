"""Build deterministic Grafana artifact; no live export or credentials."""
import json
from pathlib import Path
from app import FIELDS, port_xy

ROOT=Path(__file__).resolve().parent
DS={'type':'yesoreyeram-infinity-datasource','uid':'${DS_INFINITY}'}
SHARED={'type':'dashboard','uid':'-- Dashboard --'}


def query(path,columns):
    return [{'refId':'A','type':'json','source':'url','format':'table','parser':'backend','url':'${BRIDGE_URL}'+path,'url_options':{'method':'GET','data':'','headers':[],'params':[]},'root_selector':'','columns':[{'selector':key,'text':key,'type':'timestamp_epoch' if typ=='timestamp' else typ} for key,typ in columns]}]


def canvas(ident,title,field,x,y,w,h,width=280,height=170):
    elements=[{'name':field,'type':'rectangle','placement':{'left':0,'top':0,'width':width,'height':height},'constraint':{'horizontal':'left','vertical':'top'},'background':{'color':{'fixed':'transparent'},'image':{'mode':'field','field':field},'size':'contain'},'border':{'width':0},'config':{'text':{'fixed':''}}}]
    return {'id':ident,'title':title,'type':'canvas','gridPos':{'x':x,'y':y,'w':w,'h':h},'datasource':SHARED,'targets':[{'refId':'shared','datasource':SHARED,'panelId':10,'withTransforms':False}],'options':{'inlineEditing':False,'panZoom':False,'zoomToContent':True,'tooltip':{'mode':'single'},'root':{'name':'IOP','type':'frame','placement':{'width':width,'height':height},'background':{'color':{'fixed':'transparent'}},'elements':elements}},'fieldConfig':{'defaults':{},'overrides':[]}}


def build():
    panels=[]
    labels=['Ligado há','Coleta','CPU','Memória','Download','Upload','Temperatura','PoE']
    descriptions=[
        'Tempo ligado reportado pela fonte; não é contador do navegador.',
        'Idade da amostra em segundos, não latência. Falha ou ausência não vira zero.',
        'Utilização do processador e histórico observado, sem preencher lacunas.',
        'Utilização de memória e histórico observado, sem preencher lacunas.',
        'Recebimento no uplink em bit/s. Escala automática com redução após 120 s.',
        'Envio no uplink em bit/s. Escala automática com redução após 120 s.',
        'Temperatura reportada por suplemento local explícito; sem suplemento: Sem dados.',
        'Potência entregue em watts via suplemento local explícito; habilitação não é consumo.'
    ]
    for i,(field,title) in enumerate(zip(FIELDS,labels)):
        p=canvas(10+i,title,field,(i%8)*3,2,3,6)
        p['description']=descriptions[i]
        if i==0:
            p['datasource']=DS
            p['targets']=query('/cockpit?port=${port}&device=${device}',[(f,'string') for f in (*FIELDS,'map','portDetail','status')])
        panels.append(p)
    # UDM remains the dominant full-width element, no pan/zoom/inner scrolling.
    m=canvas(30,'UDM · desenho original IOP · selecione a porta','map',0,8,24,7,1200,190)
    for i in range(1,12):
        x,y=port_xy(i)
        e={'name':'Porta '+str(i),'type':'rectangle','placement':{'left':x,'top':y,'width':44,'height':30},'constraint':{'horizontal':'left','vertical':'top'},'background':{'color':{'fixed':'transparent'}},'border':{'width':0},'config':{'text':{'fixed':''}},'links':[{'title':'Selecionar porta '+str(i),'url':'/d/${__dashboard.uid}?${__url_time_range}&var-port='+str(i)+'&var-device=${device}','targetBlank':False}]}
        m['options']['root']['elements'].append(e)
    panels.append(m)
    panels.append(canvas(31,'Conexão selecionada · apenas valores reportados','portDetail',0,15,24,4,1200,110))
    panels.insert(0,{'id':1,'type':'text','title':'IOP · Infrastructure Operations Platform','gridPos':{'x':0,'y':0,'w':24,'h':2},'options':{'mode':'markdown','content':'**UniFi · API independente** · [Projeto IOP](https://github.com/marcosantoniotic/infrastructure-operations-platform) · Fonte indicada em cada instrumento. Lacuna de coleta não comprova queda WAN.'}})
    panels.append({'id':40,'title':'Portas · dados reportados, sem inferir PoE fornecido','type':'table','gridPos':{'x':0,'y':15,'w':24,'h':6},'datasource':DS,'targets':query('/ports?device=${device}',[(k,t) for k,t in [('port','number'),('state','string'),('speedMbps','number'),('poeEnabled','boolean'),('poeState','string'),('poeWatts','number'),('rxBps','number'),('txBps','number')]]),'fieldConfig':{'defaults':{'custom':{'align':'auto'}},'overrides':[]},'options':{'showHeader':True}})
    panels.append({'id':50,'title':'Histórico observado · CPU e memória','type':'timeseries','gridPos':{'x':0,'y':21,'w':12,'h':7},'datasource':DS,'targets':query('/history?device=${device}',[('time','timestamp'),('cpuUtilizationPct','number'),('memoryUtilizationPct','number')]),'fieldConfig':{'defaults':{'unit':'percent','min':0,'max':100,'custom':{'spanNulls':False}},'overrides':[]},'options':{'legend':{'displayMode':'list','placement':'bottom'}}})
    panels.append({'id':51,'title':'Histórico observado · uplink RX/TX','type':'timeseries','gridPos':{'x':12,'y':21,'w':12,'h':7},'datasource':DS,'targets':query('/history?device=${device}',[('time','timestamp'),('rxRateBps','number'),('txRateBps','number')]),'fieldConfig':{'defaults':{'unit':'bps','custom':{'spanNulls':False}},'overrides':[]},'options':{'legend':{'displayMode':'list','placement':'bottom'}}})
    panels.append({'id':60,'type':'row','title':'Extras da API · inventário e associações','collapsed':True,'gridPos':{'x':0,'y':28,'w':24,'h':1},'panels':[{'id':61,'type':'table','title':'Inventário · sem IP ou MAC','gridPos':{'x':0,'y':29,'w':24,'h':6},'datasource':DS,'targets':query('/devices',[('id','string'),('name','string'),('model','string'),('state','string')])}]})
    return {'__inputs':[{'name':'DS_INFINITY','label':'Infinity','type':'datasource','pluginId':'yesoreyeram-infinity-datasource','pluginName':'Infinity'},{'name':'BRIDGE_URL','label':'URL interna da bridge, sem barra final','type':'constant','value':'http://bridge.example.invalid:8080'}],'uid':None,'title':'IOP · UniFi API · Mapa independente','tags':['IOP','UniFi','public-template'],'schemaVersion':39,'version':1,'refresh':'30s','timezone':'browser','time':{'from':'now-1h','to':'now'},'templating':{'list':[{'name':'port','label':'Porta','type':'custom','query':','.join(str(i) for i in range(1,12)),'current':{'text':'1','value':'1'},'options':[{'text':str(i),'value':str(i),'selected':i==1} for i in range(1,12)]},{'name':'device','label':'ID do equipamento (vazio = primeiro)','type':'textbox','query':'','current':{'text':'','value':''},'options':[]} ]},'panels':panels}


def artifact():
    d=build()
    for p in d['panels']:
        if p['id']==30:
            for e in p['options']['root']['elements'][1:]:
                e['links'][0]['url']+='&refresh=30s'
        if p['id']>=40:
            p['gridPos']['y']+=4
            for child in p.get('panels',[]):
                child['gridPos']['y']+=4
    return d


def layout_artifact(compact=False):
    """Portable classic-grid variants; no hidden JS/CSS or extra data requests."""
    d=artifact()
    columns=2 if compact else 4
    rows=(len(FIELDS)+columns-1)//columns
    card_height=6
    map_y=3+rows*card_height
    for p in d['panels']:
        ident=p['id']
        if ident==1:
            p['title']='IOP · UniFi API'
            p['description']='Infrastructure Operations Platform. Fonte indicada nos instrumentos; lacuna não comprova queda WAN.'
            p['options']['content']='**API independente** · [Projeto IOP](https://github.com/marcosantoniotic/infrastructure-operations-platform)'
            p['gridPos']={'x':0,'y':0,'w':24,'h':3}
        elif 10<=ident<=17:
            i=ident-10
            p['gridPos']={'x':(i%columns)*(24//columns),'y':3+(i//columns)*card_height,'w':24//columns,'h':card_height}
        elif ident==30:
            p['title']='UDM · mapa IOP'
            p['description']='Desenho original IOP. Clique na porta e no link do popup para selecionar; geometria de referência UDM-SE.'
            p['gridPos']['y']=map_y
        elif ident==31:
            p['title']='Porta selecionada'
            p['description']='Somente valores reportados; Sem dados é diferente de zero.'
            p['gridPos']['y']=map_y+7
        elif ident>=40:
            # Keep every panel and collapsed child at its original relative offset.
            delta=map_y-8
            p['gridPos']['y']+=delta
            for child in p.get('panels',[]):child['gridPos']['y']+=delta
            titles={40:'Portas',50:'CPU e memória',51:'Uplink · RX/TX',60:'Extras · inventário'}
            if ident in titles:
                p['description']=p['title'];p['title']=titles[ident]
            for child in p.get('panels',[]):
                if child['id']==61:
                    child['description']=child['title'];child['title']='Inventário'
    if compact:d['title']+=' · compacto'
    return d


if __name__=='__main__':
    (ROOT/'dashboard.json').write_text(json.dumps(layout_artifact(),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (ROOT/'dashboard.compact.json').write_text(json.dumps(layout_artifact(compact=True),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
