import argparse
import json
import os
import re
import urllib.request
from pathlib import Path

OWNER = "mrdrvt99"
REPO = "Tiktok"
RAW_BASE = f"https://raw.githubusercontent.com/{OWNER}/{REPO}/main"
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "")

CLIENTS = {
    "tiktok": {
        "title": "TikTok Tweaks",
        "identifier": "com.mrdrvt99.tiktok",
        "bundle_id": "com.zhiliaoapp.musically",
        "subtitle": "Automated TikTok IPA builds",
        "description": "AltStore/Feather/SideStore/LiveContainer source for TikTok (GTok, Infinitok, ASJTok).",
        "icon": f"{RAW_BASE}/assets/TikTok.png",
        "tint": "FE2C55",
        "keywords": ["tiktok", "tt-ipa"],
        "exclude": [],
    },
}

TWEAKS = [
    {"key": "gtok",      "label": "GTok",      "dev": "GTok",      "bundle_suffix": "gtok"},
    {"key": "infinitok", "label": "Infinitok", "dev": "Infinitok", "bundle_suffix": "infinitok"},
    {"key": "asjtok",    "label": "ASJTok",    "dev": "ASJTok",    "bundle_suffix": "asjtok"},
]

COMMON_ENTITLEMENTS = [
    "aps-environment",
    "com.apple.developer.associated-domains",
    "com.apple.security.application-groups",
    "keychain-access-groups",
    "com.apple.developer.siri",
    "com.apple.developer.usernotifications.time-sensitive",
    "com.apple.developer.usernotifications.communication",
    "get-task-allow",
]


def fetch_releases():
    releases = []
    page = 1
    while True:
        url = f"https://api.github.com/repos/{OWNER}/{REPO}/releases?per_page=100&page={page}"
        req = urllib.request.Request(url)
        req.add_header("Accept", "application/vnd.github+json")
        if GITHUB_TOKEN:
            req.add_header("Authorization", f"Bearer {GITHUB_TOKEN}")
        with urllib.request.urlopen(req) as resp:
            batch = json.loads(resp.read().decode("utf-8"))
        releases.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    return releases


def extract_version(filename: str, tag_name: str, tweak_key: str) -> str:
    stem = Path(filename).stem
    pattern = rf"^[A-Za-z0-9._-]+?_(\d+\.\d+(?:\.\d+)*)_{re.escape(tweak_key)}_"
    m = re.search(pattern, stem, re.IGNORECASE)
    if m:
        return m.group(1)
    m_tag = re.search(r"(\d+\.\d+(?:\.\d+)*)", tag_name)
    if m_tag:
        return m_tag.group(1)
    m_any = re.search(r"(\d+\.\d+(?:\.\d+)*)", stem)
    return m_any.group(1) if m_any else "1.0.0"


def matches_client(text: str, cfg: dict) -> bool:
    low = text.lower()
    if any(ex in low for ex in cfg["exclude"]):
        return False
    return any(kw in low for kw in cfg["keywords"])


def tweak_bundle_id(base_bundle_id: str, suffix: str) -> str:
    return f"{base_bundle_id}.{suffix}"


def build_client_source(client_key: str, cfg: dict, releases: list[dict]) -> dict:
    client_apps = []

    for tweak in TWEAKS:
        versions = []
        for rel in releases:
            if rel.get("draft"):
                continue
            tag = rel.get("tag_name", "")
            rel_name = rel.get("name", "")

            for asset in rel.get("assets", []):
                asset_name = asset.get("name", "")
                if not asset_name.lower().endswith(".ipa"):
                    continue

                combined_context = f"{tag} {rel_name} {asset_name}"
                if not matches_client(combined_context, cfg):
                    continue
                if tweak["key"] not in asset_name.lower():
                    continue

                ver = extract_version(asset_name, tag, tweak["key"])
                date_str = asset.get("updated_at") or rel.get("published_at")
                versions.append({
                    "version": ver,
                    "date": date_str,
                    "localizedDescription": f"TikTok {ver} with {tweak['label']}",
                    "downloadURL": asset["browser_download_url"],
                    "size": asset["size"],
                    "minOSVersion": "15.0",
                })

        seen = set()
        unique_versions = []
        for v in sorted(versions, key=lambda x: x["date"], reverse=True):
            if v["version"] not in seen:
                seen.add(v["version"])
                unique_versions.append(v)

        if not unique_versions:
            continue

        latest = unique_versions[0]
        app_entry = {
            "name": f"TikTok ({tweak['label']})",
            "bundleIdentifier": tweak_bundle_id(cfg["bundle_id"], tweak["bundle_suffix"]),
            "developerName": tweak["dev"],
            "subtitle": f"TikTok + {tweak['label']}",
            "localizedDescription": f"TikTok pre-patched with {tweak['label']}.",
            "category": "social",
            "version": latest["version"],
            "versionDate": latest["date"],
            "versionDescription": latest["localizedDescription"],
            "downloadURL": latest["downloadURL"],
            "size": latest["size"],
            "iconURL": cfg["icon"],
            "tintColor": cfg["tint"],
            "screenshotURLs": [],
            "appPermissions": {
                "entitlements": COMMON_ENTITLEMENTS,
                "privacy": {},
            },
            "versions": unique_versions,
        }
        client_apps.append(app_entry)
        
        if not client_apps:
            raise SystemExit("No matching releases found, apps.json left unchanged")

    source_json = {
        "name": cfg["title"],
        "identifier": cfg["identifier"],
        "apiVersion": "v2",
        "subtitle": cfg["subtitle"],
        "description": cfg["description"],
        "iconURL": cfg["icon"],
        "website": f"https://github.com/{OWNER}/{REPO}",
        "sourceURL": f"{RAW_BASE}/apps.json",
        "apps": client_apps,
        "news": [],
    }
    Path("apps.json").write_text(json.dumps(source_json, indent=2) + "\n", encoding="utf-8")
    return source_json


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--client", choices=list(CLIENTS.keys()), default="tiktok")
    args = parser.parse_args()

    releases = fetch_releases()
    build_client_source(args.client, CLIENTS[args.client], releases)


if __name__ == "__main__":
    main()
