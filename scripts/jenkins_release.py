"""Render the test release and optionally push its locally built images."""
import argparse
import re
import subprocess
from pathlib import Path

import yaml


def prepare(registry, tag, build, output):
    if not re.fullmatch(r"[a-z0-9][a-z0-9./:-]*", registry) or "://" in registry:
        raise ValueError("Set IMAGE_REGISTRY to a registry host and optional project path")
    if not re.fullmatch(r"[0-9a-f]{7,64}", tag) or not build.isdecimal():
        raise ValueError("Expected a commit SHA and numeric build number")
    rendered = subprocess.check_output(["kubectl", "kustomize", "k8s/base"], text=True)
    images = {}
    platform = []
    evaluation = None
    for resource in yaml.safe_load_all(rendered):
        kind = resource["kind"]
        if kind in {"Deployment", "Job", "CronJob"}:
            spec = resource["spec"]
            if kind == "CronJob":
                spec = spec["jobTemplate"]["spec"]
            for container in spec["template"]["spec"]["containers"]:
                match = re.fullmatch(r"idea-validator/([a-z-]+):dev", container["image"])
                if not match:
                    raise ValueError(f"Unexpected project image {container['image']}")
                name = match[1]
                target = f"{registry.rstrip('/')}/{name}:{tag}"
                images[f"idea-validator/{name}:{tag}"] = target
                container["image"] = target
        if kind == "Job" and resource["metadata"]["name"] == "platform-evaluation":
            resource["metadata"]["name"] = f"platform-evaluation-{build}"
            resource["spec"]["ttlSecondsAfterFinished"] = 86400
            evaluation = resource
        else:
            platform.append(resource)
    if evaluation is None:
        raise ValueError("Missing evaluation Job")
    output.mkdir(parents=True, exist_ok=True)
    (output / "platform.yaml").write_text(yaml.safe_dump_all(platform), encoding="utf-8")
    (output / "evaluation.yaml").write_text(yaml.safe_dump(evaluation), encoding="utf-8")
    return images


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("registry", "tag", "build"):
        parser.add_argument(name)
    parser.add_argument("--directory", type=Path, default=Path("artifacts/jenkins"))
    parser.add_argument("--push", action="store_true")
    args = parser.parse_args()
    images = prepare(args.registry, args.tag, args.build, args.directory)
    if args.push:
        for source, target in sorted(images.items()):
            subprocess.run(["docker", "tag", source, target], check=True)
            subprocess.run(["docker", "push", target], check=True)
    print(f"Prepared {len(images)} commit-tagged images")
