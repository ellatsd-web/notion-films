import os
import time
import requests

NOTION_TOKEN = os.environ["NOTION_TOKEN"]
MOVIES_DB_ID = os.environ["NOTION_MOVIES_DB_ID"]
TMDB_API_KEY = os.environ["TMDB_API_KEY"]

NOTION_HEADERS = {
    "Authorization": f"Bearer {NOTION_TOKEN}",
    "Notion-Version": "2022-06-28",
    "Content-Type": "application/json",
}


def fetch_all_movie_pages():
    url = f"https://api.notion.com/v1/databases/{MOVIES_DB_ID}/query"
    pages = []
    start_cursor = None

    while True:
        payload = {"page_size": 100}
        if start_cursor:
            payload["start_cursor"] = start_cursor

        res = requests.post(url, headers=NOTION_HEADERS, json=payload, timeout=20)
        if not res.ok:
            print("Notion query error:", res.status_code, res.text)
        res.raise_for_status()

        data = res.json()
        pages.extend(data.get("results", []))
        if not data.get("has_more"):
            break
        start_cursor = data.get("next_cursor")

    return pages


def get_fr_vod_providers(title: str, year: int | None) -> str:
    params = {
        "api_key": TMDB_API_KEY,
        "query": title,
        "language": "fr-FR",
    }
    if year:
        params["year"] = year

    r = requests.get("https://api.themoviedb.org/3/search/movie", params=params, timeout=20)
    r.raise_for_status()
    results = r.json().get("results", [])
    if not results:
        return "Introuvable sur TMDB"

    movie_id = results[0]["id"]
    rp = requests.get(
        f"https://api.themoviedb.org/3/movie/{movie_id}/watch/providers",
        params={"api_key": TMDB_API_KEY},
        timeout=20,
    )
    rp.raise_for_status()
    fr_data = rp.json().get("results", {}).get("FR", {})

    flatrate = [p["provider_name"] for p in fr_data.get("flatrate", [])]
    if flatrate:
        return ", ".join(dict.fromkeys(flatrate))

    rent = [p["provider_name"] for p in fr_data.get("rent", [])]
    if rent:
        return "Location : " + ", ".join(dict.fromkeys(rent[:3]))

    return "Non dispo en SVOD/location FR"


def update_notion_vod(page_id: str, vod_text: str):
    url = f"https://api.notion.com/v1/pages/{page_id}"
    payload = {
        "properties": {
            "Plateforme VOD": {
                "rich_text": [{"text": {"content": vod_text}}],
            }
        }
    }
    res = requests.patch(url, headers=NOTION_HEADERS, json=payload, timeout=20)
    if not res.ok:
        print("Notion update error:", res.status_code, res.text)
    res.raise_for_status()


def main():
    pages = fetch_all_movie_pages()
    print(f"Fiches récupérées : {len(pages)}")

    updated = 0
    for idx, page in enumerate(pages, start=1):
        props = page.get("properties", {})
        rank = props.get("Rang", {}).get("number")
        title_list = props.get("Titre", {}).get("title", [])
        title = "".join(t.get("plain_text", "") for t in title_list).strip()
        year = props.get("Année", {}).get("number")

        if not title:
            print(f"[{idx}/{len(pages)}] Rang #{rank} : titre vide, ignoré.")
            continue

        vod_text = get_fr_vod_providers(title, year)
        update_notion_vod(page["id"], vod_text)
        updated += 1
        print(f"[{idx}/{len(pages)}] #{rank} {title} ({year}) -> {vod_text}")
        time.sleep(0.25)

    print(f"Terminé : {updated} fiches mises à jour.")


if __name__ == "__main__":
    main()
