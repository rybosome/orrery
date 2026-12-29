"""Independent column, MDIS profiles and integrated light checks. All lengths in km."""
from pathlib import Path
import csv,json,sys
import numpy as np
from scipy.integrate import quad
from scipy.ndimage import gaussian_filter1d

data,refs,out=map(Path,sys.argv[1:])
get=lambda name:json.loads((data/name/'web.json').read_text())
def rows(name):
    with (refs/name).open() as f:return list(csv.DictReader(f))

# Integrate arbitrary paths through the exponential column directly in km.
# The runtime uses a finite slant approximation on disk, a Chapman tangent above it.
R,H=6121.8,4.3
checks=[]
for mu in [1,.5,.2,.1,.05,.01,0]:
    def integrand(s):
        return np.exp(-(np.sqrt(R*R+s*s+2*R*s*mu)-R)/H)/H
    ref=quad(integrand,0,2300,epsabs=1e-10)[0]
    fast=1/np.sqrt(.0012+.9988*mu**2)
    checks.append(dict(mu=mu,integral=ref,approx=fast,deltaTransmission=np.exp(-.041*fast)-np.exp(-.041*ref)))
tangentRatio=np.sqrt(2*np.pi*R/H)/(2*ref)
assert abs(tangentRatio-1)<.001

samples=get('photometry')['samples']
uniform=get('uniform')['samples']
chords=rows('chords.csv')
targets=rows('phase_targets.csv')
reference={float(x['phase_deg']):float(x['relative_V_flux']) for x in targets}
flux=[dict(phase=s['phase'],relativeGreen=s['ratio'],referenceV=reference.get(s['phase']),peakGreen=s['maxGreen']) for s in samples if s['distance']==395]
profiles={}
for name,s in zip(['CW0089565671D','CW0089578826F','CW0089582426F','CW0089586026F'],uniform[-4:],strict=True):
    observed=np.array([(float(x['normalized_x_from_center']),float(x['median_if'])) for x in chords if x['product'].startswith(name)])
    x,m=observed.T
    use=(x>=(0 if s['phase']<90 else .68))&(x<=.995)
    x=x[use];m=m[use]
    model=np.interp(x,(np.arange(800)-399.5)/352,gaussian_filter1d(s['row'],.78))
    residual=model/model.max()-m/m.max()
    profiles[name]=dict(phase=s['phase'],distanceR=s['distance'],peakX=x[model.argmax()],observedX=x[m.argmax()],rms=np.sqrt(np.mean(residual**2)))
    assert profiles[name]['rms']<.1
# Match by edge gradient, as with the independently measured regional frames.
# Treat the unlabeled green pixel scale as unknown.
edge=gaussian_filter1d(get('edge')['edge']['row'],.78)
center=360+np.argmin(np.gradient(edge[360:441]))
regional={}
def rise(y):
    z=(y-y[0])/(y[-1]-y[0])
    return float(np.interp(.9,z,np.arange(len(y)))-np.interp(.1,z,np.arange(len(y))))
for name in ['CW0089570011D','CW0089570021F']:
    m=[float(x['median_if']) for x in rows('regional/edges.csv') if x['product'].startswith(name) and -5<=int(x['pixels_inward'])<=5]
    regional[name]=dict(rise10to90Px=rise(np.array(m)),off= float(m[0]),on=float(m[-1]))
regional['WebGL']=dict(rise10to90Px=rise(edge[center+5:center-6:-1]),center=int(center),assumedKmPx=4.15853686)
result=dict(columns=checks,tangentRatio=tangentRatio,profiles=profiles,edge=regional,phase=flux)
out.write_text(json.dumps(result,indent=2)+'\n')
print(profiles,regional)
print('column max absolute transmission error',max(abs(r['deltaTransmission']) for r in checks),'tangent ratio',tangentRatio)
print('largest matched phase discrepancy',max(abs(s['relativeGreen']-s['referenceV']) for s in flux if s['referenceV'] is not None))
