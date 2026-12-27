import difflib
import os
import re
import sys
import requests
from bs4 import BeautifulSoup

URL = "https://www.elcaminohealth.org/community/volunteer/auxiliary/applications"
STATE_FILE = "last_content.txt"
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
    section_text = match.group(0)[:1200] if match else full_text[:1200]

    # Only capture application-related links and remove dynamic query parameters.
    links = sorted({
        a["href"].strip().split("?")[0]
        for a in main_area.find_all("a", href=True)
        if any(
            keyword in a["href"].lower()
            for keyword in (
                "junior",
                "seminar",
                "register",
                "apply",
                "eventbrite",
                "signup",
                "form",
                "aux",
            )
        )
    })
    return section_text + "\n\nLINKS:\n" + "\n".join(links)


def send_alert(title: str, message: str, priority: str = "high"):
    if not NTFY_TOPIC:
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
    current = fetch_junior_section()

    if not os.path.exists(STATE_FILE):
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            f.write(current)
        print("Baseline saved:\n", current)
        return

    with open(STATE_FILE, "r", encoding="utf-8") as f:
        previous = f.read()

    if current != previous:
        diff = "\n".join(
            difflib.unified_diff(
                previous.splitlines(), current.splitlines(), lineterm=""
            )
        )
        print("CHANGE DETECTED:\n", diff)
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            f.write(current)
        send_alert(
            "El Camino Junior Auxiliary Updated!",
            "The applications page just changed. Tap to open immediately.",
            priority="urgent",
        )
    else:
        print("No change detected.")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)