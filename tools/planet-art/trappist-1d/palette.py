"""Lit display checks in C4b's original boxes. No pixels are used to author the surface."""
import sys
import numpy as np
from PIL import Image

for path in sys.argv[1:]:
    with Image.open(path) as file:
        im=np.asarray(file.convert("RGB"),dtype=int)
        n=im.shape[0]
        assert im.shape[1]==n
        k=.91*n/1185.49
        cx=cy=n/2
        if 'C4b' in path:
            cx,cy,k=604.17,625.57,1
    print(path)
    for name,(x,y,w,h) in {
        'basin':(655,240,107,50), 'old west':(535,437,153,103), 'old east':(921,477,58,73),
        'light wedge':(815,553,12,16), 'southwest':(385,768,110,94), 'southeast':(975,824,50,66),
        'brown flecks':(590,163,163,122)
    }.items():
        l,t=round(cx+(x-604.17)*k),round(cy+(y-625.57)*k)
        region=im[t:t+round(h*k),l:l+round(w*k)].reshape((-1,3))
        if name=='brown flecks':
            r,g,bv=region.T
            region=region[(r-bv>10)&(r>g)]
            print("Bronze at C4b scale in square pixels",round(len(region)/k**2))
            if not len(region): continue
        rgb=tuple(int(i) for i in np.median(region,axis=0))
        print(f'{name:15s}',rgb, '#%02x%02x%02x'%rgb, len(region),'samples')
