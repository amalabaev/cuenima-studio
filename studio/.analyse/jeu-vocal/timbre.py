import sys
from garde import ROOT as X,env,checkpoint
env()
from regie import read
from aligner import audio,bounds
import numpy as np

class Voix:
    def __init__(self):
        qt=X.parent/'qwen-tts'
        sys.path.insert(0,str(qt/'lib'))
        from poids import reserve
        import torch
        from safetensors import safe_open
        from qwen_tts.core.models.modeling_qwen3_tts import Qwen3TTSSpeakerEncoder,mel_spectrogram
        from qwen_tts.core.models.configuration_qwen3_tts import Qwen3TTSSpeakerEncoderConfig
        reserve(1350)
        config=Qwen3TTSSpeakerEncoderConfig(**read(qt/'modele/config.json')['speaker_encoder_config'])
        self.mel=mel_spectrogram
        self.torch=torch
        with torch.device('cuda'):
            self.model=Qwen3TTSSpeakerEncoder(config).requires_grad_(False).eval()
        with safe_open(str(qt/'modele/model.safetensors'),framework='pt',device='cpu') as f:
            self.model.load_state_dict({k:f.get_tensor('speaker_encoder.'+k) for k in self.model.state_dict()},strict=True)
    def one(self,f):
        checkpoint()
        a=audio(f,24000)
        l,r,_,_=bounds(a,24000)
        a=a[max(0,round((l-.09)*24000)):round((r+.09)*24000)]
        if len(a)<7200:a=np.pad(a,((7200-len(a))//2+1,)*2)
        torch=self.torch
        with torch.inference_mode():
            x=torch.from_numpy(a).unsqueeze(0).to('cuda')
            x=x/max(float(x.abs().max()),1.)
            m=self.mel(x,n_fft=1024,num_mels=128,sampling_rate=24000,hop_size=256,win_size=1024,fmin=0,fmax=12000)
            e=self.model(m.transpose(1,2))[0].cpu().numpy()
        if not np.isfinite(e).all() or np.linalg.norm(e)<1e-8:raise ValueError(f)
        return e/np.linalg.norm(e),r-l
