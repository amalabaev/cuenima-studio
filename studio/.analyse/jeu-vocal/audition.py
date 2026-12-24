from aligner import audio,bounds
from master import master,SR
import numpy as np

def balancer(path):
    y=audio(path);a,b,_,_=bounds(y,SR)
    y=y[max(0,round((a-.084)*SR)):round((b+.184)*SR)]
    if len(y)<.4*SR:y=np.pad(y,(0,round(.4*SR)-len(y)))
    n=round(SR*.002)
    fade=np.linspace(0,1,n)
    y[:n]*=fade;y[-n:]*=fade[::-1]
    m,info=master(np.column_stack([y,y]),target=-20.)
    return m[:,0],info
