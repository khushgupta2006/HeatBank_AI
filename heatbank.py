"""Synthetic batch study. Power in kW, energy in kWh, flows in kg/s."""
import numpy as np, csv, json, math
from pathlib import Path
root=Path(__file__).resolve().parent
def save(name,rows):
    with (root/(name+'.csv')).open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def data():
    r=np.random.default_rng(431)
    rows=[]
    for day in range(100):
        plan=np.zeros((2,96)); actual=plan.copy()
        for t in [22,40,59,78]:
            t+=r.integers(-2,3)
            s=r.uniform(.55,1.05); d=r.uniform(.42,.82)
            for j,start,flow in [(0,t,s),(1,t+r.choice([0,2,5,9]),d)]:
                if j and (start>77 and r.random()<.55): continue
                length=r.integers(4,8)
                plan[j,start:start+length]=flow
                a=max(0,start+r.choice([-1,0,0,0,1]))
                actual[j,a:a+length]=flow*r.uniform(.9,1.1)
        for i,(f,g) in enumerate(actual.T):
            if r.random()<.075:f=0
            ts=0 if not f else 80+3*math.sin(i/6)+r.normal(0,1.5)
            amb=25+3*math.cos((i-55)*math.pi/48)
            rows.append([day+1,i/4,*plan[:,i],ts,f,g,amb,max(0,ts+r.normal(0,.2)),max(0,f+r.normal(0,.008)),max(0,g+r.normal(0,.008))])
    return np.array(rows)
cols='day hour source_plan wash_plan hot_C hot_flow wash_flow ambient_C sensor_C sensor_hot_flow sensor_wash_flow'.split()
def features(z,eff=.75):
    # At issue time use current readings and only the NEXT 24 planned slots.
    def future(x):
        s=np.r_[0,np.cumsum(x)]
        return (s[25:]-s[1:-24])/4
    def heat(t,f):return np.maximum(0,t-25)*4.18*f*eff
    h=z[:,1]*np.pi/12
    s=heat(z[:,8],z[:,9]);d=z[:,10]*4.18*35
    X=np.stack([np.sin(h),np.cos(h),z[:,8],z[:,9],z[:,10],s,d,z[:,2],z[:,3],np.roll(s,1),np.roll(d,1)],axis=1)[:-24]
    X[0,-2:]=0
    X=np.c_[X,future(z[:,2])*55*4.18*eff,future(z[:,3])*35*4.18]
    y=np.c_[future(heat(z[:,4],z[:,5])),future(z[:,6]*4.18*35)]
    return X,y
def tree(x,y,dep,r,k):
    if dep==0 or len(y)<35 or y.std()<1:return float(y.mean())
    best=0;split=None
    for j in r.choice(x.shape[1],k,replace=False):
        a=x[:,j].argsort();u=x[a,j];v=y[a];n=np.arange(1,len(v))
        gain=(v.cumsum()[:-1]-v.mean()*n)**2/(n*(len(v)-n))
        gain[(u[:-1]==u[1:])|(n<12)|(n>len(y)-12)]=0
        i=gain.argmax()
        if gain[i]>best:
            best=gain[i];split=(int(j),float(u[i]))
    if not split:return float(y.mean())
    j,t=split;b=x[:,j]<=t
    return [j,t]+[tree(x[m],y[m],dep-1,r,k) for m in [b,~b]]
def predict_tree(t,x):
    if type(t)==float:return np.full(len(x),t)
    j,v,l,r=t;m=x[:,j]<=v
    p=np.empty(len(x));p[m]=predict_tree(l,x[m]);p[~m]=predict_tree(r,x[~m]);return p
def predict(model,x):
    if model['name']=='Linear':p=np.c_[x,np.ones(len(x))]@model['coef']
    else:p=model['offset']+model['rate']*sum(predict_tree(t,x) for t in model['trees'])
    return np.maximum(p,0)
def train(z):
    X,Y=features(z);metrics=[];models=[]
    fit=slice(0,60*96-24);val=slice(60*96,80*96-24);test=slice(80*96,None)
    for j,target in enumerate(['Supply','Demand']):
        x=X[fit];y=Y[fit,j];r=np.random.default_rng(145+j)
        lr=dict(name='Linear',coef=np.linalg.lstsq(np.c_[x,np.ones(len(y))],y,rcond=None)[0].tolist())
        rf=dict(name='Forest',offset=0,rate=1/24,trees=[])
        for _ in range(24):
            a=r.integers(len(y),size=len(y));rf['trees'].append(tree(x[a],y[a],7,r,9))
        gb=dict(name='Boost',offset=float(y.mean()),rate=.16,trees=[])
        pred=np.full(len(y),y.mean())
        for _ in range(30):
            t=tree(x,y-pred,3,r,x.shape[1]);gb['trees'].append(t);pred+=.16*predict_tree(t,x)
        scores=[]
        for m in [dict(name='Yesterday'),dict(name='Schedule'),lr,rf,gb]:
            p=np.roll(Y[:,j],96) if m['name']=='Yesterday' else X[:,-2+j]*(.925 if j==0 else 1) if m['name']=='Schedule' else predict(m,X)
            for subset,sl in [('validation',val),('test',test)]:
                a=Y[sl,j];e=p[sl]-a
                metrics.append(dict(target=target,model=m['name'],split=subset,MAE=np.abs(e).mean(),RMSE=np.sqrt((e**2).mean()),R2=1-(e**2).sum()/((a-a.mean())**2).sum()))
                if subset=='validation' and m in [lr,rf,gb]:scores.append((np.abs(e).mean(),m))
        models.append(min(scores,key=lambda item:item[0])[1])
    save('forecast_scores',metrics);(root/'models.json').write_text(json.dumps(models))
    return models
def temp(E,m,L,T):
    u=E*3600/m;a=(T-2-35)*2
    if u<a:return 35+u/2
    if u<=a+8+L:return T-2+(u-a)/(2+L/4)
    return 35+(u-L)/2
options=['Direct','Water','PCM','Predictive','Schedule','No reserve']
def run(raw,models,kind='Predictive',scenario='Base',mass=1200,latent=180,melt=57,ua=0.015,eff=.75,offset=0,flow=1,load=1,air=0,size=1,days=19,steps=15):
    z=raw.copy()
    if scenario=='Steady':
        z[:,2:7]=[.8,.55,80,.8,.55];z[:,8:]=[80,.8,.55]
    if scenario=='Interrupted':z[::2,[4,5,8,9]]=0
    if scenario=='Shutdown':z[(z[:,1]>=10)&(z[:,1]<19),4:6]=0;z[(z[:,1]>=10)&(z[:,1]<19),8:10]=0
    if scenario=='Delayed':
        for j in [3,6,10]:z[:,j]=np.roll(z[:,j],10)
    z[:,[4,8]]+=offset;z[:,[2,5,9]]*=flow;z[:,[3,6,10]]*=load;z[:,7]+=air
    X,Y=features(z,eff)
    forecasts=np.array([predict(m,X) for m in models]).T
    if kind=='Schedule':forecasts=X[:,-2:]*[.925,1]
    m=mass*size;cap=m*(60+latent)/3600
    water=kind=='Water';enabled=kind!='Direct'
    if water or not enabled:latent=0;m=cap*3600/60
    # E measured from 35 C. Allow negative sensible inventory after cooling.
    E=0.;out=[];dt=.25/steps
    for i,(day,h,_,_,ts,f,g,amb,*_) in enumerate(z[:days*96].tolist()):
        ps,pd=forecasts[i].tolist();A=f*4.18;B=g*4.18
        source=eff*A*max(ts-25,0);demand=B*35
        direct=min(demand,eff*min(A,B)*max(ts-25,0))
        pre=25+direct/B if B else 25
        ch=dis=loss=pump=0.;start=E
        for _ in range(steps):
            T=temp(E,m,latent,melt)
            ql=ua*max(T-amb,0) if enabled else 0
            qc=qd=0.
            if enabled and demand-direct>1e-8 and E>0:
                qd=min(demand-direct,(1-math.exp(-4/B))*B*max(T-pre,0),max(0,E/dt-ql))
            elif enabled and source>0 and not g and T<65:
                qc=min(source,eff*A*max(0,ts-T),4*max(0,ts-T),(cap-E)/dt)
                if kind in ['Predictive','Schedule','No reserve'] and math.isfinite(ps+pd):
                    # Avoid pumping for an idle shift if expected need is small.
                    reserve=max(0,pd-.08*ps)+6*ql
                    if ((E>=.75*cap or kind=='No reserve') and (pd<5 or (E>reserve and ps>cap))) or qc<.55:qc=0.
            qc=max(qc,0)
            pp=(.38 if direct>0 or qc>0 else 0)+(.18 if qd>0 else 0)
            E+=(qc-qd-ql)*dt
            assert E<=cap+1e-7 and qc*qd==0 and direct+qc<=source+1e-7
            assert 0<=direct+qd<=demand+1e-7 and T<=65.00001
            ch+=qc*dt;dis+=qd*dt;loss+=ql*dt;pump+=pp*dt
        useful=direct/4+dis;aux=demand/4-useful
        tw=25+useful*4/B if B else 25
        assert abs(E-start-ch+dis+loss)<1e-7 and tw<=60.00001 and aux>=-1e-7
        mode='Direct + release' if direct and dis else 'Direct' if direct else 'Charge' if ch else 'Release' if dis else 'Backup' if demand else 'Hold'
        out.append(dict(day=day,hour=h,source_C=ts,flow=f,available=source/4,demand=demand/4,direct=direct/4,charge=ch,discharge=dis,loss=loss,inventory=E,soc=100*max(E,0)/cap,store_C=temp(E,m,latent,melt),preheat_C=tw,backup=max(aux,0),pump=pump,controls=.005 if enabled else .0025,useful=useful,mode=mode,forecast_supply=ps,forecast_demand=pd,actual_supply=Y[i,0],actual_demand=Y[i,1]))
    def total(key):return sum(a[key] for a in out)
    v={k:total(k) for k in 'available demand direct charge discharge loss backup pump controls useful'.split()}
    net=v['useful']-v['pump']-v['controls']
    assert abs(v['charge']-v['discharge']-v['loss']-E)<1e-6 and abs(v['useful']+v['backup']-v['demand'])<1e-6
    return dict(case=scenario,strategy=kind,**v,captured=v['direct']+v['charge'],end=E,net=net,CO2=net*.727,capacity=cap if enabled else 0,preheat_sd=np.std([a['preheat_C'] for a in out if a['demand']]),unmet=0),out
cases={'Base':{},'Steady':{},'Interrupted':{},'Delayed':{},'Shutdown':{},'High load':{'load':1.6},'Small store':{'size':.25},'Cold / leaky':{'air':-10,'ua':.05},'600 kg':{'mass':600},'1800 kg':{'mass':1800},'52 C':{'melt':52},'61 C':{'melt':61},'Weak HX':{'eff':.55},'Strong HX':{'eff':.88},'Lower latent':{'latent':145},'Insulated':{'ua':.007},'Low flow':{'flow':.6},'Cool drain':{'offset':-15},'Half step':{'steps':30}}
if __name__=='__main__':
    z=data();save('synthetic',[dict(zip(cols,x)) for x in z]);models=train(z);res=[]
    for case,params in cases.items():
        for kind in options:
            v,t=run(z[80*96:],models,kind,case,**params);res.append(v)
            if case=='Base':
                save(kind,t);print(kind,v)
    save('results',res);(root/'summary.json').write_text(json.dumps(res,indent=2))

