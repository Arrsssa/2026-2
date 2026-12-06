"""Prepare official model weights and optional public demo photos before local use."""

import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from urllib.request import Request, urlopen

from PIL import Image

from backend.vision import ASSETS, WEIGHTS, VisionError, verified_weights


SAMPLES = {
    'cat.png': 'https://raw.githubusercontent.com/scikit-image/scikit-image/v0.22.0/skimage/data/chelsea.png',
    'dog.jpg': 'https://raw.githubusercontent.com/pytorch/hub/master/images/dog.jpg',
    'coffee.png': 'https://raw.githubusercontent.com/scikit-image/scikit-image/v0.22.0/skimage/data/coffee.png',
    'grass.png': 'https://raw.githubusercontent.com/scikit-image/scikit-image/v0.22.0/skimage/data/grass.png',
    'multiple.png': 'https://raw.githubusercontent.com/huggingface/transformers/v4.50.0/tests/fixtures/tests_samples/COCO/000000039769.png',
}


def download(url: str, limit: int) -> bytes:
    request = Request(url, headers={'User-Agent': 'Campus-AI-Studio/local-vision-demo'})
    with urlopen(request, timeout=40) as response:
        result = response.read(limit + 1)
    if len(result) > limit:
        raise ValueError(f'Asset exceeds the download limit: {url}')
    return result


def save(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.part')
    temporary.write_bytes(content)
    temporary.replace(path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--samples', action='store_true')
    args = parser.parse_args()
    for filename, (url, digest) in WEIGHTS.items():
        try:
            verified_weights(filename)
        except VisionError:
            content = download(url, 55 * 1024 * 1024)
            if sha256(content).hexdigest() != digest:
                raise ValueError(f'Unexpected SHA-256 for {filename}')
            save(ASSETS / 'weights' / filename, content)
        print(f'{filename}: SHA-256 verified')

    if args.samples:
        for filename, url in SAMPLES.items():
            destination = ASSETS / 'samples' / filename
            if destination.is_file():
                continue
            content = download(url, 8 * 1024 * 1024)
            with Image.open(BytesIO(content)) as image:
                if image.format not in {'JPEG', 'PNG'}:
                    raise ValueError(f'Unexpected image format: {filename}')
                image.verify()
            save(destination, content)
        save(ASSETS / 'samples' / 'broken.jpg', b'Term Project intentionally corrupt JPEG fixture.')
        print('Public sample photos and the intentionally broken fixture are ready.')


if __name__ == '__main__':
    main()
