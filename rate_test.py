"""Constant inlet charge and discharge timing benchmark, 60-second steps."""
from heatbank import *
z=data()[80*96:];m=json.loads((root/'models.json').read_text())
z[:,:]=0;z[:,7]=25;z[:12,4:6]=[80,.8];z[12:,6]=.6
v,r=run(z,m,'PCM',days=1,steps=15)
for typ,lo,hi in [('charge',0,12),('release',12,48)]:
    print(typ,[(i,round(x['soc'],2)) for i,x in enumerate(r[lo:hi])][:12])
save('constant_cycle',r)
