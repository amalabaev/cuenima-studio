"""Perspective d'un haut-parleur de téléphone. Filtre artistique sans échantillons ni latence ajoutée."""
import numpy as np
from scipy import signal,ndimage

def haut_parleur(x,sr=48000):
    if np.ndim(x)!=1 or len(x)<3 or sr<16000:raise ValueError('voix mono haute résolution attendue')
    source=np.asarray(x,dtype='float32')
    # Petites réflexions du côté de l'appelant avant le passage dans le haut-parleur.
    y=source.copy()
    for ms,m in [(5.1,.112),(8.7,-.064),(12.2,.051),(17.9,.042)]:
        u=round(sr*ms*.001)
        if u<len(y):y[u:]+=m*source[:-u]
    # Deux résonances du boîtier, puis bande passante d'un petit appareil.
    def eq(hz,gain,q):
        a=10**(gain/40)
        w=2*np.pi*hz/sr
        t=np.sin(w)/(2*q)
        c=-2*np.cos(w)
        return signal.lfilter([1+t*a,c,1-t*a],[1+t/a,c,1-t/a],y)
    model=signal.butter(3,[270.,5450.],btype='bandpass',fs=sr,output='sos')
    y=signal.sosfilt(model,y)
    y=eq(945.,2.85,1.14)
    y=eq(2360.,2.25,1.71)
    # Très légère compression sur les crêtes de parole, aucune normalisation par syllabe.
    rms=np.sqrt(np.maximum(ndimage.uniform_filter1d(y*y,round(.061*sr),mode='nearest'),0.))
    gain=(1+(rms/.105)**2)**(-.15)
    y=np.tanh(y*gain*1.76)/1.76
    ratio=float(np.sqrt(np.dot(source,source)/max(1.e-9,np.dot(y,y))))
    return (y*min(2.4,max(.48,ratio))*.956).astype('float32')
def appliquer(events,lines):
    items=[]
    if len(events)!=len(lines):raise ValueError('listes de prises incohérentes')
    for e,line in zip(events,lines):
        if line.get('canal')=='telephone':
            items.append({**e,'audio':haut_parleur(e['audio'])})
        else:items.append(e)
    return items


# Bruitages originaux synthétisés localement. Les mêmes réflexions de la salle s'appliquent à tous les objets.
def bruitage(cue,sr=48000,seed=73):
    if cue in ('bol','cavalcade','papier','cles','couvert','chaise'):
        from atelier2.accessoires import bruitage as accessoire
        return accessoire(cue,sr,seed)
    dur={'decroche':.16,'fin':.29,'vibre':.68,'tasse':.79,'porte':.75,'pas':.87,'clavier':.91,'virement':.92}[cue]
    n=round(dur*sr)
    t=np.arange(n)/sr
    rng=np.random.default_rng(seed)
    y=np.zeros(n,dtype=float)
    def env(at,decay,attack=.003):
        s=t-at;u=np.maximum(0,s)
        return (1.-np.exp(-u/attack))*np.exp(-u/decay)
    def note(at,hz,level,decay,attack=.002,slide=0.):
        s=t-at
        y[:]+=level*env(at,decay,attack)*np.sin(2.*np.pi*(hz*s+.5*slide*s*s))
    def fibre(at,flo,fhi,level,decay,attack=.001):
        w=signal.sosfilt(signal.butter(2,(flo,fhi),fs=sr,btype='bandpass',output='sos'),rng.standard_normal(n))
        y[:]+=level*env(at,decay,attack)*w/max(1e-8,np.std(w))
    if cue=='decroche':
        fibre(0.,410,3150,.19,.008);note(.006,656,.17,.012)
        fibre(.048,90,2150,.33,.017);note(.045,195,.41,.019)
        note(.072,443,.11,.033)
        peak=.045
    elif cue=='fin':
        fibre(.016,360,1960,.18,.012)
        for k,hz in enumerate((792.,592.)):
            at=.012+k*.097
            note(at,hz,.54,.044,.004,-125.);note(at,2*hz,.085,.03)
        peak=.033
    elif cue=='vibre':
        for j,(at,length) in enumerate(((.008,.207),(.321,.237))):
            s=np.maximum(0,t-at)
            window=np.minimum(1,s/.055)*np.maximum(0,np.minimum(1,(length-s)/.028))
            f=154.+j*3.5
            phase=2*np.pi*(f*s-1.53*(1-np.exp(-s/.038))-.16*np.sin(46.*s))
            tone=np.sin(phase)+.45*np.sin(phase*2.03)+.24*np.sin(phase*3.02)
            y+=window*(tone+.145*rng.standard_normal(n)*np.abs(np.sin(.49*phase))**9)
            fibre(at+.014,1540,5500,.055,.08);note(at+.028,119,.52,.06)
            fibre(at+length-.01,112,824,.18,.02)
        peak=.071
    elif cue in ('clavier','virement'):
        # Pulpe d'un doigt, petit clic de membrane et vibration amortie du boîtier.
        for at in (.02,.138,.224,.361,.525 if cue=='virement' else .608):
            at+=rng.uniform(-.017,.017)
            v=rng.uniform(.5,1.)
            fibre(at,130,1970,.51*v,.0065,.0006)
            note(at,145+rng.uniform(-12,12),.8*v,.019,.001,-970.)
            note(at+.006,551+rng.uniform(-41,41),.32*v,.011,.0005,-1060.)
            fibre(at+.014,1840,4830,.15*v,.0065)
        peak=.066
        if cue=='virement':
            # Confirmation originale, deux notes mates très brèves.
            for i,hz in enumerate((618.1,927.2)):
                at=.675+i*.071
                note(at,hz,.33,.052,.004,51.)
                note(at,hz*2.001,.066,.032,.004)
            peak=.073
    elif cue=='tasse':
        fibre(.015,76,1680,.46,.024);note(.013,270,.9,.027)
        for h,v,d in ((925,.24,.062),(1750,.3,.097),(2960,.19,.083),(4172,.12,.13)):
            note(.019,h,v,d,.0007);note(.073,h*1.001,.6*v,d*.79)
        fibre(.075,580,3800,.28,.012)
        fibre(.26,365,2043,.04,.072,.032);note(.27,282,.11,.074,.02,-145)
        peak=.098
    elif cue=='porte':
        for j,v in enumerate((1.,.81)):
            at=.041+j*.202
            note(at,136+j*5,v,.055);note(at+.001,332,.57*v,.042)
            note(at+.003,603,.3*v,.034);fibre(at,230,2120,v*.47,.022)
        peak=.11
    else:
        for j,v in enumerate((1.,.83)):
            at=.025+j*.373
            fibre(at,68,345,.64*v,.073,.007);note(at,95,.64*v,.038)
            fibre(at+.052,325,2760,.16*v,.067,.014);fibre(at+.126,1150,4350,.09*v,.035)
        peak=.096
    y=signal.sosfilt(signal.butter(2,[57,7350],btype='bandpass',fs=sr,output='sos'),y)
    y[-round(.025*sr):]*=np.linspace(1,0,round(.025*sr))
    return (peak*y/max(float(np.max(np.abs(y))),1e-8)).astype('float32')

def objets(lines,sr=48000,niveau=0.):
    out=[]
    if niveau<=-120:return out
    gain=10.**(niveau/20.)
    for l in lines:
        cue=l.get('geste')
        if not cue:continue
        y=bruitage(cue,sr,l['i']*109+11)
        if niveau:y=y*np.float32(gain)
        if cue in ('bol','cavalcade','papier','cles','couvert','chaise'):
            a=l['start']
            if cue=='bol':
                t=l['end']+.014;pos=dict(pan=-.13,distance=.87,height=.84)
            elif cue=='cavalcade':
                t=a-.635;pos=dict(pan=-.13,end_pan=.68,distance=.87,end_distance=1.22,height=.84)
            elif cue=='papier':
                mots=l.get('words')
                t=mots[0][2]-.04 if mots else a+.24
                pos=dict(pan=.19,end_pan=-.12,distance=.90,height=1.23)
            elif cue=='cles':
                t=a-.42;pos=dict(pan=.22,distance=.85,height=.84)
            elif cue=='couvert':
                t=a-.37;pos=dict(pan=-.28,distance=1.04,height=.85)
            else:
                t=a-.62;pos=dict(pan=.15,end_pan=.33,distance=1.2,end_distance=1.48,height=.15)
            out.append(dict(audio=y,speaker='Objet',start=max(0.,t),angle=0.,**pos))
            continue
        delta={'decroche':-.182,'vibre':-.396,'tasse':-.21,'porte':-.535,'pas':-.581,'virement':-.97,'clavier':-.83,'fin':.083}[cue]
        # Le téléphone vibre, puis le destinataire a le temps de regarder l’écran.
        if cue=='vibre' and (l.get('gap') or 0.)>=.71:delta=-min(.855,l['gap']-.13)
        start=max(0.,(l['end'] if cue=='fin' else l['start'])+delta)
        pos=l.get('espace',{})
        pan=.04 if cue in ('fin','vibre','decroche') else .37 if cue=='porte' else pos.get('pan',0.)
        distance=2.55 if cue=='porte' else .87 if cue in ('vibre','fin','decroche') else pos.get('distance',1.1)
        out.append(dict(audio=y,speaker='Objet',start=start,pan=pan,distance=distance,angle=0.))
    return out
