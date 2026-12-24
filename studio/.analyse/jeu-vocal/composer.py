import hashlib,re

def seed(s):return int.from_bytes(hashlib.sha256(s.encode()).digest()[:4],'little')%2147483646

def phrase(text,style,k):
    # Seule la ponctuation de jeu change. Le texte publié reste immuable.
    if k==0:return text
    q=text.strip()
    if k==1:
        if style['ton'] in ('sourire','appel','surprise'):q=q.rstrip('.!…')+('' if q.endswith('?') else ' !')
        if style['rythme'] in ('vif','coulé'):
            q=re.sub(r'([^.!?])\.\s+(?=\w)',r'\1, ',q)
            q=re.sub(r'(\w),\s+(?=(?:toi|ça|Inès|là|Léo)\b)',r'\1 ',q)
    if k>=2:
        if style['rythme']=='vif':q=re.sub(r',\s+',' ',q).replace('…','')
        if style['ton'] in ('tendre','fragile','retenue') and q.endswith('.'):q=q[:-1]+'…'
        if k%2==0:q=re.sub(r'^((?:Attends?|Écoute|Oui|Non|Ah|Oh|Bon|Mais|Là))[,\.…!]\s+',r'\1 ',q)
        if style['ton'] in ('sourire','surprise') and k%2==1:q=q.rstrip(' .!?')+' !'
        if k%3==0:q=q.replace('…','.')
    return q
