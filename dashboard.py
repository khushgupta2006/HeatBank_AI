"""Local dashboard. Open http://127.0.0.1:8765/ and adjust inputs."""
from heatbank import *
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import parse_qs,urlsplit
z=data()[80*96:]
models=json.loads((root/'models.json').read_text())
fields={'mass':('PCM mass (kg)',1200,400,2400),'melt':('Melt midpoint (°C)',57,45,62),'latent':('Latent heat (kJ/kg)',180,120,230),'offset':('Hot inlet shift (°C)',0,-20,5),'flow':('Source flow multiplier',1,.2,2),'load':('Demand multiplier',1,.2,2),'air':('Ambient shift (°C)',0,-12,5),'ua':('Loss UA (kW/K)',.015,.005,.06),'size':('Capacity multiplier',1,.5,2),'days':('Days',1,1,19)}
def plot(t,labels):
    colors=['#006c79','#d56429','#5349a5'];ys=[[r[k]*factor for r in t] for k,name,factor in labels]
    low=min(0,min(map(min,ys)));hi=max(map(max,ys)) or 1
    s='<article>'+''.join(f'<b style="color:{c}">{name} </b>' for (_,name,_),c in zip(labels,colors))
    s+=f'<svg viewBox="0 0 530 182"><text x="2" y="19">{hi:.1f}</text><text x="2" y="155">{low:.1f}</text>'
    for i in range(5):
        x=55+i*115;s+=f'<path d="M{x},15V155" stroke="#dce5eb"/><text x="{x-10}" y="176">{i*len(t)/16:.0f}h</text>'
    for y,c in zip(ys,colors):
        points=' '.join(f'{55+460*i/(len(y)-1):.1f},{155-140*(v-low)/(hi-low):.1f}' for i,v in enumerate(y))
        s+=f'<polyline fill="none" stroke="{c}" stroke-width="2" points="{points}"/>'
    return s+'</svg></article>'
def page(query):
    kw={};s="""<!doctype html><meta charset=utf-8><title>HEATBANK AI</title>
    <style>body{font:16px system-ui;background:#eef4f6;color:#0c3047;margin:3% auto;width:94%;max-width:1360px}form,section{display:grid;grid-template-columns:repeat(auto-fit,minmax(215px,1fr));gap:12px}input,select,button{width:100%;box-sizing:border-box;padding:7px;color:inherit;font-size:16px}button{background:#006c79;color:white;border:none;cursor:pointer}main{display:grid;gap:16px;grid-template-columns:repeat(auto-fit,minmax(min(100%,490px),1fr))}article,table,form{background:white;padding:16px}table{width:100%;margin:18px 0;text-align:right}th,td{padding:4px;border-bottom:1px solid #e3edf1}td:first-child,th:first-child{text-align:left}svg{display:block;margin-top:12px;width:100%;font-size:12px}b{margin-right:14px}h1{margin-bottom:4px}</style>
    <h1>HEATBANK AI</h1><p>Textile wash preheating / Synthetic days 81–99. Adjust a parameter and run the model again. Forecasts use the original fitted coefficients.</p><form>"""
    for k,(name,default,a,b) in fields.items():
        v=float(query.get(k,[default])[0]);v=min(max(a,v),b);kw[k]=int(v) if k=='days' else v
        s+=f'<label>{name}<input type=number step=any min={a} max={b} name={k} value={kw[k]}></label>'
    h=min(23.75,max(0,float(query.get('time',[15.75])[0])))
    s+=f'<label>Day 81 hour<input type=number min=0 max=23.75 step=.25 name=time value={h}></label><button>Run comparison</button></form>'
    s+='<table><tr><th>Strategy</th><th>Useful heat (kWh)</th><th>Backup (kWh)</th><th>Pumps + controls (kWh)</th><th>Net saved (kWh)</th></tr>'
    for name in options[:5]:
        a,b=run(z,models,name,**kw)
        if name=='Predictive':t=b;cap=a['capacity']
        s+=f"<tr><td>{name}</td><td>{a['useful']:.1f}</td><td>{a['backup']:.1f}</td><td>{a['pump']+a['controls']:.2f}</td><td>{a['net']:.1f}</td></tr>"
    r=t[int(4*h)]
    s+=f"""</table><h2>Predictive operation at {int(h):02d}:{round(h%1*60):02d} on day 81</h2><p>{r['mode']} / {r['source_C']:.1f} °C inlet at {r['flow']:.2f} kg/s / Store {r['store_C']:.1f} °C, {r['soc']:.1f}% of {cap:.1f} kWh / Pump {4000*r['pump']:.0f} W / Backup {r['backup']:.2f} kWh this interval</p><main>"""
    for group in [[('source_C','Source °C (0 when off)',1)],[('flow','Source kg/s',1)],[('available','Available kW',4),('demand','Wash kW',4)],[('store_C','PCM °C',1),('preheat_C','Preheat °C (25 idle)',1)],[('soc','State of charge %',1)],[('inventory','Inventory above 35 °C (kWh)',1)],[('charge','Charge kW',4),('discharge','Release kW',4)],[('loss','Heat loss kW',4),('pump','Pump kW',4)],[('forecast_demand','Forecast wash kWh',1),('actual_demand','Actual next 6 h',1)],[('forecast_supply','Forecast supply kWh',1),('actual_supply','Actual next 6 h',1)],[('backup','Backup kW',4),('useful','Recovered kW',4)]]:
        s+=plot(t,group)
    return s+'</main><p>Time axis in hours from midnight. Negative inventory indicates cooling below the useful discharge limit. Net saving assumes resistive electric heating.</p>'
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        try:body=page(parse_qs(urlsplit(self.path).query)).encode()
        except (ValueError,OverflowError):return self.send_error(400)
        self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.end_headers();self.wfile.write(body)
if __name__=='__main__':
    print('Open http://127.0.0.1:8765/');HTTPServer(('127.0.0.1',8765),Handler).serve_forever()
