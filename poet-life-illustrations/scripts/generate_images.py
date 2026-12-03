from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import yaml
from PIL import Image

from scripts.lib import ensure_dir


class ProviderError(RuntimeError):
    pass


def normalize_image(src: str | Path, dst: str | Path) -> None:
    src, dst = Path(src), Path(dst)
    image = Image.open(src).convert("RGB")
    if image.size == (1080, 1440):
        dst.parent.mkdir(parents=True, exist_ok=True)
        image.save(dst)
        return
    width, height = image.size
    if width * 3 != height * 2:
        raise ValueError(
            f"图片比例不支持：{src} 实际 {width}×{height}；只接受 1080×1440 或 2:3（1024×1536）"
        )
    # 内置 ImageGen 在右下角加“Qoder AI生成”水印，取 2:3 顶部 3:4 既保住整幅宽度，
    # 又把底部 11% 连同水印一起裁掉，所以构图要求主体落在上部 88%。
    image = image.crop((0, 0, width, int(width * 4 / 3))).resize(
        (1080, 1440), Image.LANCZOS
    )
    dst.parent.mkdir(parents=True, exist_ok=True)
    image.save(dst)


def build_request(prompt: str, refs: list[Path], model: str) -> dict[str, Any]:
    encoded = []
    for ref in refs:
        ref = Path(ref)
        if not ref.exists():
            raise FileNotFoundError(f"参考图不存在：{ref}")
        encoded.append({"name": ref.name, "b64": base64.b64encode(ref.read_bytes()).decode("ascii")})
    return {"model": model, "prompt": prompt, "size": "1080x1440", "reference_images": encoded}


def post_external(payload: dict[str, Any]) -> dict[str, Any]:
    base = os.environ.get("IMAGE_API_BASE")
    key = os.environ.get("IMAGE_API_KEY")
    if not base or not key:
        raise ProviderError("缺少 IMAGE_API_BASE 或 IMAGE_API_KEY；请先设置环境变量")
    url = base.rstrip("/") + "/images"
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        raise ProviderError(f"图片 API 失败：HTTP {exc.code}") from exc
    except urllib.error.URLError as exc:
        raise ProviderError(f"图片 API 连接失败：{exc.reason}") from exc


def extract_image(response: dict[str, Any], dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if "image_b64" in response:
        dst.write_bytes(base64.b64decode(response["image_b64"]))
        return
    if "image_url" in response:
        with urllib.request.urlopen(response["image_url"], timeout=180) as src:
            dst.write_bytes(src.read())
        return
    raise ProviderError("图片 API 响应缺少 image_b64 或 image_url")


def mock_image(dst: Path, seed: str) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    value = sum(seed.encode("utf-8")) % 40
    Image.new("RGB", (1080, 1440), (215 - value, 220 - value, 210 - value)).save(dst)


def _read_prompt(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    parts = text.split("\n\n")
    if len(parts) >= 3 and parts[0].startswith("# "):
        return "\n\n".join(parts[2:]).strip()
    return text.strip()


def generate_from_manifest(
    manifest_path: str | Path,
    out_dir: str | Path,
    *,
    provider: str,
    cover_variants: int = 2,
) -> list[Path]:
    manifest_path = Path(manifest_path)
    root = manifest_path.parent.parent
    out = ensure_dir(out_dir)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    paths: list[Path] = []

    if provider == "imagegen":
        resolved = {"provider": "imagegen", "scenes": [], "cover": []}
        for item in manifest["scenes"]:
            resolved["scenes"].append(
                {
                    **item,
                    "prompt": str((root / item["prompt"]).resolve()),
                    "references": [str((root / ref).resolve()) for ref in item.get("references", [])],
                    "output": str((out / item["output"]).resolve()),
                }
            )
        for index in range(1, cover_variants + 1):
            cover = manifest["cover"]
            resolved["cover"].append(
                {
                    **cover,
                    "prompt": str((root / cover["prompt"]).resolve()),
                    "references": [str((root / ref).resolve()) for ref in cover.get("references", [])],
                    "output": str((out / "images/candidates" / f"cover_{chr(96 + index)}.png").resolve()),
                }
            )
        path = out / "imagegen-manifest.json"
        path.write_text(json.dumps(resolved, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (out / "run.yaml").write_text(
            yaml.safe_dump({"provider": "imagegen", "scenes": len(resolved["scenes"]), "covers": cover_variants}, allow_unicode=True),
            encoding="utf-8",
        )
        return [path]

    for item in manifest["scenes"]:
        dst = out / item["output"]
        if provider == "mock":
            mock_image(dst, item["id"])
            paths.append(dst)
            continue
        prompt = _read_prompt(root / item["prompt"])
        refs = [root / ref for ref in item.get("references", [])]
        response = post_external(build_request(prompt, refs, os.environ.get("IMAGE_API_MODEL", "default")))
        tmp = dst.with_suffix(".raw")
        extract_image(response, tmp)
        normalize_image(tmp, dst)
        tmp.unlink(missing_ok=True)
        paths.append(dst)

    cover = manifest["cover"]
    for index in range(1, cover_variants + 1):
        dst = out / "images/candidates" / f"cover_{chr(96 + index)}.png"
        if provider == "mock":
            mock_image(dst, f"cover-{index}")
        else:
            prompt = _read_prompt(root / cover["prompt"])
            refs = [root / ref for ref in cover.get("references", [])]
            response = post_external(build_request(prompt, refs, os.environ.get("IMAGE_API_MODEL", "default")))
            tmp = dst.with_suffix(".raw")
            extract_image(response, tmp)
            normalize_image(tmp, dst)
        paths.append(dst)

    (out / "run.yaml").write_text(
        yaml.safe_dump(
            {"provider": provider, "scenes": len(manifest["scenes"]), "covers": cover_variants},
            allow_unicode=True,
        ),
        encoding="utf-8",
    )
    return paths


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="按 manifest 生成或模拟图片")
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--provider", choices=["mock", "imagegen", "external"], default="mock")
    parser.add_argument("--cover-variants", type=int, default=2)
    args = parser.parse_args(argv)

    try:
        paths = generate_from_manifest(
            args.manifest, args.out, provider=args.provider, cover_variants=args.cover_variants
        )
    except (ProviderError, FileNotFoundError, ValueError, OSError) as exc:
        print(f"ERROR: {exc}")
        return 1
    for path in paths:
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
