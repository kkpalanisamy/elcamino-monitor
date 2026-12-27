import hashlib
import os
import re
import sys
import requests
from bs4 import BeautifulSoup

URL = "https://www.elcaminohealth.org/community/volunteer/auxiliary/applications"
HASH_FILE = "last_hash.txt"
NTFY_TOPIC = os.environ.get("NTFY_TOPIC")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}


def fetch_junior_section() -> str:
    resp = requests.get(URL, headers=HEADERS, timeout=20)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    for tag in soup(["script", "style", "noscript", "header", "footer", "nav"]):
        tag.decompose()

    # Focus on the main content area if present
    main_area = soup.find("main") or soup

    full_text = re.sub(r"\s+", " ", main_area.get_text(" ", strip=True))
    match = re.search(r"Junior Auxiliary Volunteers.*", full_text, re.IGNORECASE)
    section_text = match.group(0)[:2000] if match else full_text

    # Only capture links inside the main content, stripping dynamic query params
    links = sorted({
        a["href"].strip().split("?")[0]
        for a in main_area.find_all("a", href=True)
    })
    return section_text + "\n" + "\n".join(links)


def send_alert(title: str, message: str, priority: str = "high"):
    if not NTFY_TOPIC:
        print("NTFY_TOPIC not set; skipping notification.")
        return
    requests.post(
        f"https://ntfy.sh/{NTFY_TOPIC}",
        data=message.encode("utf-8"),
        headers={
            "Title": title,
            "Priority": priority,
            "Click": URL,
            "Tags": "rotating_light",
        },
        timeout=15,
    )


def main():
    content = fetch_junior_section()
    current_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()

    if not os.path.exists(HASH_FILE):
        with open(HASH_FILE, "w") as f:
            f.write(current_hash)
        send_alert(
            "El Camino Monitor Active",
            "Baseline saved. You will be alerted as soon as the Junior Auxiliary section changes.",
            priority="default",
        )
        print("Baseline hash created.")
        return

    with open(HASH_FILE, "r") as f:
        previous_hash = f.read().strip()

    if current_hash != previous_hash:
        with open(HASH_FILE, "w") as f:
            f.write(current_hash)
        send_alert(
            "El Camino Junior Auxiliary Updated!",
            "The applications page just changed. Tap to open immediately.",
            priority="urgent",
        )
        print("Change detected! Alert sent.")
    else:
        print("No change detected.")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)