"""
metadata.py - Deterministic ERC-721 metadata (tokenURI target) generator.

An ERC-721 tokenURI points to a JSON document that describes the token. The de
facto schema (popularized by OpenSea) looks like:

    {
      "name": "...",
      "description": "...",
      "image": "ipfs://.../3.png",
      "attributes": [ {"trait_type": "Background", "value": "Cobalt"}, ... ]
    }

Here we synthesize that JSON *deterministically* from the tokenId, so the same
tokenId always yields the same traits. We derive traits from a SHA-256 hash of
the tokenId -- this is only a reproducible "art generator" analog, NOT a source
of secure randomness (traits are public and predictable by design).

EDUCATIONAL / REFERENCE ONLY.
"""

import hashlib
import json
import os

# Trait pools. Each is chosen by slicing bytes out of the tokenId hash.
_TRAITS = {
    "Background": ["Cobalt", "Sunset", "Void", "Mint", "Ember", "Slate", "Gold", "Rose"],
    "Body":       ["Onyx", "Ivory", "Bronze", "Jade", "Amethyst", "Copper"],
    "Eyes":       ["Calm", "Laser", "Sleepy", "Wide", "Cyber", "Kind"],
    "Aura":       ["None", "Faint", "Radiant", "Storm", "Halo"],
}

# A rank derived from the top byte, purely cosmetic flavor.
_RARITY = ["Common", "Common", "Uncommon", "Uncommon", "Rare", "Epic", "Legendary"]


def _pick(pool, byte_val):
    return pool[byte_val % len(pool)]


def build_metadata(token_id: int, base_image_uri: str = "ipfs://images/") -> dict:
    """Return the metadata dict for a tokenId (deterministic in tokenId)."""
    digest = hashlib.sha256(str(token_id).encode("utf-8")).digest()

    attributes = []
    for i, (trait_type, pool) in enumerate(_TRAITS.items()):
        attributes.append({
            "trait_type": trait_type,
            "value": _pick(pool, digest[i]),
        })

    rarity = _RARITY[digest[4] % len(_RARITY)]
    # A numeric power stat in [1, 100], shown as a display attribute.
    power = digest[5] % 100 + 1
    attributes.append({"trait_type": "Rarity", "value": rarity})
    attributes.append({"display_type": "number", "trait_type": "Power", "value": power})

    return {
        "name": "Glyph #%d" % token_id,
        "description": (
            "Glyph #%d is a procedurally generated collectible from the "
            "erc721-nft-engine reference collection." % token_id
        ),
        "image": "%s%d.png" % (base_image_uri, token_id),
        "attributes": attributes,
    }


def write_metadata_file(token_id: int, out_dir: str, base_image_uri: str = "ipfs://images/") -> str:
    """Write <out_dir>/<tokenId>.json to disk and return its path."""
    os.makedirs(out_dir, exist_ok=True)
    meta = build_metadata(token_id, base_image_uri)
    path = os.path.join(out_dir, "%d.json" % token_id)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2)
    return path
