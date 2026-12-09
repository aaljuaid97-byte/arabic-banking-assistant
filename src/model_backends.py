"""
طرق تشغيل النموذج. كل وحدة ترجع model_fn(prompt: str) -> str بنفس الشكل، فالوكيل والتقييم ما يتغيرون.

  hf_backend      transformers على Colab (خط الأساس A والنموذج المضبوط B)
  ollama_backend  ملف GGUF عبر Ollama بالوضع الخام raw (النظام C والعرض على الجهاز)

في الحالتين: فك تشفير جشع (greedy)، والتوقف عند <|im_end|>، والـ prompt يُبنى بـ src/prompting.to_chatml.
"""
import json
import urllib.request


def hf_backend(model, tokenizer, max_new_tokens: int = 96):
    import torch
    stop_id = tokenizer.convert_tokens_to_ids("<|im_end|>")

    @torch.inference_mode()
    def model_fn(prompt: str) -> str:
        ids = tokenizer(prompt, return_tensors="pt", add_special_tokens=False).to(model.device)
        out = model.generate(**ids, max_new_tokens=max_new_tokens, do_sample=False,
                             eos_token_id=stop_id, pad_token_id=tokenizer.pad_token_id or stop_id)
        return tokenizer.decode(out[0, ids["input_ids"].shape[1]:], skip_special_tokens=True)
    return model_fn


def ollama_backend(model: str = "bank-assistant", host: str = "http://localhost:11434",
                   max_new_tokens: int = 96, timeout: int = 120):
    def model_fn(prompt: str) -> str:
        body = {"model": model, "prompt": prompt, "raw": True, "stream": False, "keep_alive": "2h",
                "options": {"temperature": 0, "num_predict": max_new_tokens, "stop": ["<|im_end|>"]}}
        req = urllib.request.Request(f"{host}/api/generate", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())["response"]
    return model_fn
