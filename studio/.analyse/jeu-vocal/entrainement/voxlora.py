from __future__ import annotations

import gc
import json
import math
import os
import struct
from types import SimpleNamespace

import numpy as np
import soundfile as sf
import soxr
import torch
from safetensors import safe_open
from safetensors.torch import load_file, save_file
from transformers import LlamaTokenizerFast
from voxcpm.model.voxcpm2 import LoRAConfig, VoxCPM2Model, VoxCPMConfig
from voxcpm.modules.audiovae import AudioVAEV2
from voxcpm.modules.audiovae.audio_vae_v2 import CausalEncoder
from voxcpm.modules.layers.lora import LoRALinear
from voxcpm.modules.minicpm4.model import MiniCPMLongRoPE

from atelier_cpu import MODEL, poll, read_reference, require

DEV = "cuda:0"
DT = torch.bfloat16
CACHE_VERSION = "prev16-v1"

def release():
    gc.collect()
    torch.cuda.empty_cache()

def resources():
    return {k:round(fn(0)/2**20, 1) for k,fn in (
        ("alloc_mib",torch.cuda.memory_allocated),("reserved_mib",torch.cuda.memory_reserved),
        ("peak_alloc_mib",torch.cuda.max_memory_allocated),("peak_reserved_mib",torch.cuda.max_memory_reserved))}

class LightAudioVox(VoxCPM2Model):
    """Lecture des références sans charger les fonctions JIT de librosa."""
    def _encode_wav(self,wav_path,padding_mode="right",trim_silence_vad=False):
        if trim_silence_vad:
            return super()._encode_wav(wav_path,padding_mode,trim_silence_vad)
        x=read_reference(wav_path,self._encode_sample_rate,self.patch_size*self.chunk_size,padding_mode)
        audio=torch.from_numpy(x).unsqueeze(0).to(self.device)
        z=self.audio_vae.encode(audio,self._encode_sample_rate).cpu()
        return z.view(self.audio_vae.latent_dim,-1,self.patch_size).permute(1,2,0)

def skeleton(length,decode_audio=False,lean_audio=False):
    """Architecture sur méta, sauf petit cache KV. Pas d'initialisation aléatoire des 2,29 G de poids."""
    c=VoxCPMConfig.model_validate_json((MODEL/"config.json").read_text("utf-8"))
    require(c.dtype=="bfloat16" and c.patch_size==4 and c.feat_dim==64,"Architecture VoxCPM2 attendue.")
    require(c.lm_config.num_hidden_layers==28 and c.residual_lm_num_layers==8 and c.dit_config.num_layers==12,
            "Architecture non vérifiée pour cet entraînement.")
    require(c.audio_vae_config.sample_rate==16000 and c.audio_vae_config.out_sample_rate==48000,
            "Échantillonnage VAE incompatible.")
    c.max_length=length if decode_audio else 1
    tok=LlamaTokenizerFast.from_pretrained(str(MODEL),local_files_only=True)
    stub=SimpleNamespace(chunk_size=math.prod(c.audio_vae_config.encoder_rates),
                         decode_chunk_size=math.prod(c.audio_vae_config.decoder_rates),
                         latent_dim=c.feat_dim,sample_rate=16000,out_sample_rate=48000)
    model_cls=LightAudioVox if lean_audio else VoxCPM2Model
    with torch.device("meta"):
        model=model_cls(c,tok,stub,device=DEV)
    model.requires_grad_(False).eval()
    return model

def prefix_key(key, start):
    if key.startswith(("base_lm.embed_tokens.", "feat_encoder.", "enc_to_lm_proj.")):
        return True
    if key.startswith("base_lm.layers."):
        return int(key.split(".")[2])<start
    return False

@torch.no_grad()
def load_part(model,phase,start,length,run):
    """Seuls les tenseurs de la phase active sont transférés vers la carte."""
    require(phase in ("prefix","fit","render"),"Phase de chargement invalide.")
    # Un seul tampon de 4 Mio, réutilisé après chaque copie synchrone.
    # Ne pas mapper l'intégralité des 4,58 Go en RAM sur les machines de 16 Go.
    buf=bytearray(4*2**20)
    raw=memoryview(buf)
    with (MODEL/"model.safetensors").open("rb",buffering=0) as f:
        params=dict(model.named_parameters())
        n=struct.unpack("<Q",f.read(8))[0]
        require(1<n<8*2**20,"En-tête de poids non reconnu.")
        h=json.loads(f.read(n))
        h.pop("__metadata__",None)
        require(set(params)==set(h),"Le fichier et la définition de VoxCPM2 divergent.")
        for j,(name,info) in enumerate(sorted(h.items(),key=lambda kv:kv[1]["data_offsets"][0])):
            if phase!="render" and (prefix_key(name,start)!=(phase=="prefix")):
                continue
            if j%8==0:
                poll(run)
            p=params[name]
            a,z=info["data_offsets"]
            require(info["dtype"]=="BF16" and tuple(info["shape"])==tuple(p.shape)
                    and a>=0 and z-a==2*p.numel(),f"Tenseur non conforme, {name}.")
            if f.tell()!=8+n+a:
                f.seek(8+n+a)
            x=torch.empty(p.shape,device=DEV,dtype=DT)
            flat=x.view(-1)
            for offset in range(0,z-a,len(buf)):
                size=min(len(buf),z-a-offset)
                require(f.readinto(raw[:size])==size,f"Lecture incomplète de {name}.")
                source=torch.frombuffer(buf,dtype=DT,count=size//2)
                flat[offset//2:(offset+size)//2].copy_(source,non_blocking=False)
                if offset and offset%(32*2**20)==0:
                    poll(run)
            owner,leaf=name.rsplit(".",1)
            setattr(model.get_submodule(owner),leaf,torch.nn.Parameter(x,requires_grad=False))
            del source,x,flat
    del raw,buf
    # Les tables RoPE ne sont pas stockées dans le safetensors. Garder l'échelle d'origine.
    for name,old in list(model.named_modules()):
        if not isinstance(old,MiniCPMLongRoPE):
            continue
        if phase=="fit" and name.startswith("feat_encoder."):
            continue
        if phase=="prefix" and name.startswith(("feat_decoder.","residual_lm.")):
            continue
        with torch.device(DEV):
            fresh=MiniCPMLongRoPE(old.config)
        fresh.cos_cached=fresh.cos_cached[:length].to(DEV,dtype=DT)
        fresh.sin_cached=fresh.sin_cached[:length].to(DEV,dtype=DT)
        fresh.inv_freq=fresh.inv_freq.to(DEV,dtype=DT)
        fresh.max_seq_len_cached=length
        owner,leaf=name.rsplit(".",1)
        setattr(model.get_submodule(owner),leaf,fresh)
    poll(run)

@torch.no_grad()
def vae(model,full):
    """Encodeur seul à l’apprentissage. L’AudioVAE complet n’est nécessaire qu’à l’inférence."""
    c=model.config.audio_vae_config
    # Les stockages du petit VAE sont transférés un par un, sans mmap hôte.
    checkpoint=torch.load(str(MODEL/"audiovae.pth"),map_location=DEV,weights_only=True,mmap=False)
    state=checkpoint.get("state_dict",checkpoint)
    with torch.device(DEV):
        if full:
            obj=AudioVAEV2(c)
        else:
            obj=CausalEncoder(c.encoder_dim,c.latent_dim,c.encoder_rates,depthwise=c.depthwise)
            state={k[len("encoder."):]:w for k,w in state.items() if k.startswith("encoder.")}
    obj.requires_grad_(False).eval()
    obj.load_state_dict(state,strict=True)
    del checkpoint,state
    return obj

def inject(model,architecture):
    """Adapte uniquement les derniers blocs complets demandés, sans déplacer les poids appris."""
    c=LoRAConfig.model_validate(architecture["native"])
    model.lora_config=c
    names=[]
    for path,depth in architecture["tails"].items():
        layers=model.get_submodule(path).layers
        fields=c.target_modules_lm if path!="feat_decoder.estimator.decoder" else c.target_modules_dit
        for j in range(len(layers)-depth,len(layers)):
            parent=layers[j].self_attn
            for field in fields:
                layer=getattr(parent,field)
                require(layer.weight.device.type=="cuda",f"Couche gelée non chargée, {path}.{j}.{field}.")
                lora=LoRALinear(base=layer,r=c.r,alpha=c.alpha,dropout=0.)
                lora=lora.to(DEV)
                setattr(parent,field,lora)
                names.extend(f"{path}.layers.{j}.self_attn.{field}.lora_{side}" for side in "AB")
    params={k:p for k,p in model.named_parameters() if p.requires_grad}
    require(set(params)==set(names) and all(p.dtype==torch.float32 for p in params.values()),
            "Les variables de l’optimiseur doivent être exactement les deux matrices LoRA en FP32.")
    return params

def inference_model(architecture,weights,run,length=512,lean_audio=False):
    m=skeleton(length,True,lean_audio)
    load_part(m,"render",0,length,run)
    m.audio_vae=vae(m,True)
    trainable=inject(m,architecture)
    lora=load_file(str(weights),device="cpu")
    require(set(lora)==set(trainable),"L’adaptateur n’a pas les mêmes clés que le modèle attendu.")
    with torch.no_grad():
        for k,p in trainable.items():
            require(p.shape==lora[k].shape and torch.isfinite(lora[k]).all().item(),f"Poids inadéquats, {k}.")
            p.copy_(lora[k])
            p.requires_grad_(False)
            p.data=p.data.to(DT)
    require(not any(x.is_meta for x in [*m.parameters(),*m.buffers()]),"Un tenseur d’inférence manque.")
    m.stop_head.register_forward_pre_hook(lambda _m,_x:poll(run))
    print("Inférence VoxCPM2 prête",resources())
    return m.eval()

def scale(model,strength):
    require(0<=strength<=1.5,"Intensité hors intervalle.")
    for layer in model._iter_lora_modules():
        layer.scaling.fill_(strength*layer.alpha/layer.r)
