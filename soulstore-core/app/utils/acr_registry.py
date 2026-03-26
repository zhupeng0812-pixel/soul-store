from __future__ import annotations


def normalize_registry_host(host: str) -> str:
    return (host or "").strip().rstrip("/")


def extract_registry_host(image_ref: str) -> str | None:
    ref = (image_ref or "").strip()
    if not ref:
        return None
    first = ref.split("/", 1)[0]
    if "." in first or ":" in first or first == "localhost":
        return first
    return None


def preferred_public_registry_host(configured_host: str) -> str:
    host = normalize_registry_host(configured_host)
    if "-registry-vpc." in host:
        return host.replace("-registry-vpc.", "-registry.", 1)
    return host


def registry_host_aliases(configured_host: str) -> set[str]:
    host = normalize_registry_host(configured_host)
    if not host:
        return set()

    aliases = {host, preferred_public_registry_host(host)}
    if "-registry." in host and "-registry-vpc." not in host:
        aliases.add(host.replace("-registry.", "-registry-vpc.", 1))
    return {alias for alias in aliases if alias}


def rewrite_image_ref_to_public_host(image_ref: str, configured_host: str) -> str:
    ref = (image_ref or "").strip()
    registry_host = extract_registry_host(ref)
    if not registry_host:
        return ref

    aliases = registry_host_aliases(configured_host)
    if registry_host not in aliases:
        return ref

    preferred_host = preferred_public_registry_host(configured_host)
    if not preferred_host or registry_host == preferred_host:
        return ref

    return preferred_host + ref[len(registry_host):]
