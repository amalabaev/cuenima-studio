"""Lecture locale de petits blocs BF16 depuis les fichiers safetensors vérifiés.
Aucun cache supplémentaire des poids. Ne modifie jamais les fichiers préentraînés.
"""
from pathlib import Path
from garde import checkpoint
import hashlib,sys,json,struct,math,time

def load_low(model,files,device='cuda',chunk=4*2**20):
    import torch
    pairs={'BF16':torch.bfloat16,'F32':torch.float32,'F16':torch.float16}
    wanted=model.state_dict(keep_vars=True)
    seen=set()
    mem=bytearray(chunk)
    with torch.no_grad():
        for path in files:
            checkpoint()
            with Path(path).open('rb',buffering=0) as f:
                (L,)=struct.unpack('<Q',f.read(8))
                if not 1<L<16000000:raise ValueError('en-tête inattendu')
                h=json.loads(f.read(L));h.pop('__metadata__',None)
                for name,v in sorted(h.items(),key=lambda item:item[1]['data_offsets'][0]):
                    if name in seen or name not in wanted:raise KeyError('clé inattendue '+name)
                    w=wanted[name].detach()
                    src=pairs[v['dtype']]
                    assert tuple(v['shape'])==tuple(w.shape) and w.is_contiguous() and w.device.type==device.split(':')[0],(name,w.device,w.shape)
                    start,end=v['data_offsets'];stride=2 if v['dtype'] in ('BF16','F16') else 4
                    assert end-start==math.prod(v['shape'])*stride and start>=0
                    if f.tell()!=8+L+start:f.seek(8+L+start)
                    flat=w.view(-1)
                    for offset in range(0,end-start,chunk):
                        k=min(chunk,end-start-offset)
                        assert f.readinto(memoryview(mem)[:k])==k
                        flat[offset//stride:(offset+k)//stride].copy_(torch.frombuffer(mem,dtype=src,count=k//stride))
                    seen.add(name)
    if seen!=set(wanted):raise ValueError('Poids manquants '+str(sorted(set(wanted)-seen)[:6]))
    torch.cuda.synchronize()
    model.eval().requires_grad_(False)
    print('Poids en mémoire',len(seen),'tensors,',round(torch.cuda.memory_allocated()/2**20),'Mio GPU',flush=True)
    return model

def regie(folder):
    import torch,transformers
    from transformers.modeling_utils import no_init_weights
    cfg=transformers.AutoConfig.from_pretrained(str(folder),local_files_only=True,trust_remote_code=False)
    with torch.device('cuda'), no_init_weights():
        model=transformers.AutoModelForCausalLM.from_config(cfg,dtype=torch.bfloat16,attn_implementation='sdpa')
    model=load_low(model,sorted(folder.glob('model-*.safetensors')))
    if cfg.tie_word_embeddings:
        model.tie_weights()
    return model


def qwen_voix(path,codec=None):
    import torch, transformers
    from qwen_tts import Qwen3TTSModel
    from qwen_tts.inference.qwen3_tts_tokenizer import Qwen3TTSTokenizer
    from qwen_tts.core.models import Qwen3TTSConfig, Qwen3TTSForConditionalGeneration, Qwen3TTSProcessor
    from transformers.modeling_utils import no_init_weights
    transformers.AutoConfig.register("qwen3_tts", Qwen3TTSConfig,exist_ok=True)
    transformers.AutoModel.register(Qwen3TTSConfig,Qwen3TTSForConditionalGeneration,exist_ok=True)
    transformers.AutoProcessor.register(Qwen3TTSConfig,Qwen3TTSProcessor,exist_ok=True)
    cfg=Qwen3TTSConfig.from_pretrained(str(path),local_files_only=True)
    with torch.device('cuda'), no_init_weights():
        model=transformers.AutoModel.from_config(cfg,dtype=torch.bfloat16,attn_implementation='sdpa')
    model=load_low(model,[path/'model.safetensors'])
    # Le petit codec est chargé suivant l'API officielle.
    st=Qwen3TTSTokenizer.from_pretrained(str(codec or path/'speech_tokenizer'),local_files_only=True,device_map='cuda:0',dtype=torch.bfloat16,attn_implementation='sdpa')
    model.load_speech_tokenizer(st)
    model.load_generate_config(json.loads((path/'generation_config.json').read_text('utf8')))
    proc=transformers.AutoProcessor.from_pretrained(str(path),fix_mistral_regex=True,local_files_only=True)
    return Qwen3TTSModel(model=model,processor=proc,generate_defaults=model.generate_config)
def reserve(mib=6200):
    import torch
    torch.set_num_threads(2)
    torch.cuda.set_per_process_memory_fraction(mib*2**20/torch.cuda.get_device_properties(0).total_memory)
    if torch.cuda.mem_get_info(0)[0]<mib*2**20:raise RuntimeError("Marge vidéo insuffisante")
