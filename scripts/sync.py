import datetime
import os
import requests

NOTION_TOKEN = os.environ["NOTION_TOKEN"]
MOVIES_DB_ID = os.environ["NOTION_MOVIES_DB_ID"]
TMDB_API_KEY = os.environ["TMDB_API_KEY"]

NOTION_HEADERS = {
    "Authorization": f"Bearer {NOTION_TOKEN}",
    "Notion-Version": "2022-06-28",
    "Content-Type": "application/json",
}


def current_week_rank(total: int = 250) -> int:
    week_num = int(datetime.datetime.now(datetime.timezone.utc).timestamp() // 604800)
    return (week_num % total) + 1


def find_movie_page_by_rank(rank: int):
    url = f"https://api.notion.com/v1/databases/{MOVIES_DB_ID}/query"
    payload = {
        "filter": {
            "property": "Rang",
            "number": {"equals": rank},
        }
    }
    res = requests.post(url, headers=NOTION_HEADERS, json=payload, timeout=20)
    if not res.ok:
        print("Notion error:", res.status_code, res.text)
    res.raise_for_status()
    results = res.json().get("results", [])
    return results[0] if results else None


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
    rank = current_week_rank(250)
    print(f"Film de la semaine : rang #{rank}")
    page = find_movie_page_by_rank(rank)
    if not page:
        print(f"Aucune fiche trouvée pour le rang #{rank}")
        return

    props = page.get("properties", {})
    title_list = props.get("Titre", {}).get("title", [])
    title = "".join(t.get("plain_text", "") for t in title_list).strip()
    year = props.get("Année", {}).get("number")

    print(f"Recherche VOD FR pour : {title} ({year})")
    vod_text = get_fr_vod_providers(title, year)
    print(f"Résultat : {vod_text}")

    update_notion_vod(page["id"], vod_text)
    print("Notion mis à jour avec succès !")


if __name__ == "__main__":
    main()
