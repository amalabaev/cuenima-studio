"""Contrôle facultatif du signal déjà rendu. Aucune écriture, aucun ajustement du mixage."""
from __future__ import annotations
from pathlib import Path
import json,math,re
from .alignement import scene,timing_key
from .placement import step_nearest
def dB(mean_square):
    return round(10*math.log10(max(float(mean_square),1e-12)),3)
class Energy:
    """Mesures RMS relatives au niveau typique de la voix dans la prise."""
    def __init__(self,samples,sr,origin_s):
        import numpy as np
        x=np.asarray(samples)
        if x.ndim not in (1,2) or len(x)<int(sr*.020) or len(x)>3000000 or (x.ndim==2 and x.shape[1] not in (1,2)):
            raise ValueError('Une prise mono ou stéréo, dans la limite de trois millions de trames, est requise.')
        if not isinstance(sr,int) or not 8000<=sr<=384000:
            raise ValueError("Fréquence d'échantillonnage invalide.")
        if x.dtype.kind!='f' or not np.all(np.isfinite(x)):
            raise ValueError('Le signal doit être converti en flottants finis, pleine échelle à 1.')
        if not math.isfinite(origin_s) or origin_s<0:raise ValueError('Origine de la prise invalide.')
        self.sr=sr;self.origin=step_nearest(origin_s,sr)
        power=np.square(x,dtype=np.float64)
        if power.ndim==2:power=power.mean(axis=1)
        self.integral=np.empty(len(power)+1,dtype=float)
        self.integral[0]=0.;np.cumsum(power,out=self.integral[1:])
        n=int(round(sr*.010))
        blocks=power[:len(power)//n*n].reshape((-1,n)).mean(axis=1)
        self.typical=dB(np.percentile(blocks,75))
    def check(self,index,end):
        import numpy as np
        a=index-self.origin;b=end-self.origin
        if not (0<=a<b<len(self.integral)):
            raise ValueError('Fenêtre hors de la prise sèche.')
        n=min(b-a,int(round(.005*self.sr)))
        vals=(self.integral[a+n:b+1]-self.integral[a:b-n+1])/n
        peak=dB(np.max(vals))
        avg=dB((self.integral[b]-self.integral[a])/(b-a))
        # Seuils de prudence purement techniques. Une écoute reste nécessaire.
        status='faible' if self.typical>-65 and avg<=self.typical-20 and peak<=self.typical-12 else 'a_verifier'
        return dict(rms_dbfs=avg,loudest_5ms_dbfs=peak,line_p75_10ms_dbfs=self.typical,
                    rms_relative_db=round(avg-self.typical,3),peak5_relative_db=round(peak-self.typical,3),status=status)
    def quietest(self,low,high,n):
        """Début d'énergie minimale sur les débuts autorisés [low,high], en échantillons."""
        import numpy as np
        a=max(0,low-self.origin)
        b=min(len(self.integral)-n-1,high-self.origin)
        if b<a or n<=0:return None
        values=self.integral[a+n:b+n+1]-self.integral[a:b+1]
        return self.origin+a+int(np.argmin(values))
def _path(raw,folder):
    base=Path(folder).resolve(strict=True)
    if not base.is_dir():raise ValueError('Un dossier dry explicite est requis.')
    # Ignorer le dossier d'origine inscrit dans le JSON. N'ouvrir qu'un fichier local dans dry.
    name=str(raw.get('dry','')).replace('\\','/').split('/')[-1]
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_. -]{0,95}\.[Ww][Aa][Vv]',name):
        raise ValueError('Nom de prise invalide.')
    f=(base/name).resolve(strict=True)
    if f.parent!=base or not f.is_file():raise ValueError('La prise doit se trouver dans le dossier dry.')
    return f
def read_line(raw,sr,dry_dir):
    import soundfile as sf
    f=_path(raw,dry_dir)
    with sf.SoundFile(str(f),mode='r') as track:
        if track.samplerate!=sr or track.channels not in (1,2) or track.frames>3000000:
            raise ValueError('Format de prise sèche incompatible.')
        if 'dry_duration' in raw and abs(track.frames/sr-raw['dry_duration'])>.020:
            raise ValueError('Durée différente de la prise attendue.')
        samples=track.read(dtype='float32')
    return Energy(samples,sr,float(raw['dry_start']))
def verifier(timeline,resultat,*,dry_dir):
    """Valider l'énergie des candidats vocaux du résultat, sans les altérer.

    La sortie ne contient aucun extrait sonore. Les bornes début et fin sont
    des numéros absolus d'échantillons, avec la fin exclue.
    """
    if isinstance(timeline,(str,Path)):
        timeline=json.loads(Path(timeline).read_text('utf-8-sig'))
    roles,sr,total=scene(timeline,{})
    if sr!=resultat['sr'] or resultat.get('mode') not in ('prudent','leger') or resultat.get('timing_sha256')!=timing_key(roles,sr,total):
        raise ValueError("Le contrôle d'énergie nécessite des propositions vocales de la même scène.")
    lines={l.get('i',j):l for j,l in enumerate(timeline['lines'],1)}
    checks=[]
    for q in resultat['candidates']:
        raw=lines[q['line']]
        if raw.get('p',raw.get('speaker'))!=q['speaker']:
            raise ValueError('Personnage différent de celui de la proposition.')
        energy=read_line(raw,sr,dry_dir)
        a=q['start_sample'];b=q['end_sample_exclusive']
        if not raw['start']<=a/sr<b/sr<=raw['end']:raise ValueError('Position hors de la réplique.')
        lo,hi=q['onset_range_s']
        i,j=step_nearest(lo,sr),step_nearest(hi,sr)
        low=energy.quietest(i,j,b-a)
        rec=dict(line=q['line'],speaker=q['speaker'],listener=q['listener'],start_sample=a,end_sample_exclusive=b,
                 measured=energy.check(a,b))
        if low is not None and rec['measured']['status']!='faible':
            rec['lowest_energy_inside_range']=dict(start_sample=low,measured=energy.check(low,low+b-a))
        checks.append(rec)
        del energy
    return checks
