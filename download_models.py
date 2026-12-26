"""Download the public models once, when building the image."""

from pathlib import Path
from urllib.request import urlretrieve


def download(repo, version, folder, files):
    target = Path("models") / folder
    target.mkdir(parents=True, exist_ok=True)
    for name in files:
        path = target / Path(name).name
        if not path.exists():
            print(f"Downloading {name}", flush=True)
            url = f"https://huggingface.co/{repo}/resolve/{version}/{name}"
            temp = path.with_suffix(".part")
            urlretrieve(url, temp)
            temp.rename(path)


if __name__ == "__main__":
    download("Xenova/all-MiniLM-L6-v2", "751bff37182d3f1213fa05d7196b954e230abad9",
             "minilm", ["tokenizer.json", "onnx/model_quantized.onnx"])
    download("Systran/faster-whisper-tiny.en", "0d3d19a32d3338f10357c0889762bd8d64bbdeba",
             "whisper", ["config.json", "tokenizer.json", "vocabulary.txt", "model.bin"])
    download("jncraton/flan-t5-small-ct2-int8", "256db4b819053ebc37f25fb9ae99e9e4fd6a0a0d",
             "flan", ["config.json", "tokenizer.json", "shared_vocabulary.json", "model.bin"])
