"""Only setup needs network access. Fetch fixed revisions without sending evidence."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import hashlib, os, time
import requests
from datetime import datetime,timezone
from email.utils import parsedate_to_datetime

WEIGHTS={
 "text/model.safetensors":"53aa51172d142c89d9012cce15ae4d6cc0ca6895895114379cacb4fab128d9db",
 "clip/onnx/text_model_quantized.onnx":"73baab855d406190da9faa498cfedf65f15cf309f4cc7385b7b032e6d08e5c3a",
 "clip/onnx/vision_model_quantized.onnx":"583fd1110a514667812fee7d684952aaf82a99b959760c8d7dca7e0ab9839299"
}

def pause(error,attempt):
    response=getattr(error,"response",None)
    delay=2**attempt
    if response is not None:
        if 400<=response.status_code<500 and response.status_code not in (408,429):
            raise RuntimeError("Non-retryable model download failure") from None
        hint=response.headers.get("Retry-After")
        if hint:
            try:
                seconds=int(hint) if hint.isdigit() else (parsedate_to_datetime(hint)-datetime.now(timezone.utc)).total_seconds()
            except (ValueError,TypeError,OverflowError):
                raise RuntimeError("Invalid retry interval") from None
            delay=max(delay,seconds)
    if delay>60:raise RuntimeError("Model service requested a longer wait. Retry setup later.")
    time.sleep(delay)

BASE = Path(os.environ.get("CAMPAIGN_MODELS", ".work/models"))
MODELS = {
    "text": ("sentence-transformers/all-MiniLM-L6-v2", "1110a243fdf4706b3f48f1d95db1a4f5529b4d41",
             "config.json tokenizer.json tokenizer_config.json special_tokens_map.json vocab.txt model.safetensors"),
    "clip": ("Xenova/clip-vit-base-patch32", "6b7c523703ae26e39be4b03774966f8571c7f523",
             "config.json preprocessor_config.json tokenizer.json tokenizer_config.json special_tokens_map.json vocab.json merges.txt onnx/text_model_quantized.onnx onnx/vision_model_quantized.onnx")
}

def ranged(url, target):
    """Bound response sizes on connections with slow large-file transfers."""
    def block(start):
        end = min(size, start+step)-1
        file = target.with_suffix(f".{start}.chunk")
        if file.exists() and file.stat().st_size == end-start+1:
            return file
        for i in range(5):
            try:
                r = requests.get(url,headers={"Range": f"bytes={start}-{end}"},timeout=(20,45))
                r.raise_for_status()
                if r.status_code == 206 and len(r.content)==end-start+1 and r.headers["Content-Range"].startswith(f"bytes {start}-"):
                    file.write_bytes(r.content)
                    return file
            except requests.RequestException as e:
                if i<4:pause(e,i)
            else:
                if i<4:time.sleep(2**i)
        raise RuntimeError(f"Transfer failed at {start}")
    for i in range(4):
        try:
            meta=requests.head(url,timeout=35,allow_redirects=False)
            meta.raise_for_status()
            break
        except requests.RequestException as e:
            if i==3:raise RuntimeError("Model metadata unavailable") from None
            pause(e,i)
    size=int(meta.headers["X-Linked-Size"])
    expected=meta.headers["X-Linked-Etag"].strip('"')
    step=2**20
    with ThreadPoolExecutor(5) as pool:
        files=list(pool.map(block, range(0,size,step)))
    data=b"".join(f.read_bytes() for f in files)
    checksum=hashlib.sha256(data).hexdigest()
    if checksum!=expected or WEIGHTS.get("clip/onnx/"+target.name,checksum)!=checksum:
        raise ValueError("Incorrect model checksum")
    target.write_bytes(data)
    print(target.name, len(data), expected, flush=True)
    for f in files:
        f.unlink()

def download(key):
    repo, rev, files = MODELS[key]
    folder = BASE / key
    folder.mkdir(parents=True, exist_ok=True)
    for name in reversed(files.split()):
        target = folder / name
        target.parent.mkdir(exist_ok=True)
        if target.exists():
            expected=WEIGHTS.get(key+"/"+name)
            if expected and hashlib.sha256(target.read_bytes()).hexdigest()!=expected:
                raise ValueError("Existing weight checksum mismatch "+target.name)
            continue
        if name.endswith(".onnx"):
            ranged(f"https://huggingface.co/{repo}/resolve/{rev}/{name}",target)
            continue
        part = target.with_suffix(".part")
        for i in range(4):
            try:
                url = f"https://huggingface.co/{repo}/resolve/{rev}/{name}"
                start = part.stat().st_size if part.exists() else 0
                with requests.get(url, headers={"Range": f"bytes={start}-"} if start or name.endswith('onnx') else {},
                                  stream=True, timeout=(25, 90)) as r:
                    r.raise_for_status()
                    checksum = next((h.headers["X-Linked-Etag"].strip('"') for h in r.history
                                     if "X-Linked-Etag" in h.headers), None)
                    with part.open("ab" if r.status_code == 206 and start else "wb") as out:
                        for block in r.iter_content(1024*512):
                            out.write(block)
                with part.open("rb") as src:
                    digest = hashlib.file_digest(src, "sha256").hexdigest()
                if (checksum and len(checksum) == 64 and digest != checksum) or digest!=WEIGHTS.get(key+"/"+name,digest):
                    part.unlink()
                    raise ValueError("model checksum")
                print(key, name, part.stat().st_size, digest, flush=True)
                part.replace(target)
                break
            except (requests.RequestException, ValueError) as err:
                print(name, type(err).__name__, flush=True)
                if i == 3:
                    raise RuntimeError(f"Could not download {repo}/{name}") from None
                pause(err,i)

if __name__ == "__main__":
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(download, MODELS))
