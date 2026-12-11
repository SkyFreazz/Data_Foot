"""
Prépare une copie du site prête à publier (dossier site_publie/), à glisser sur https://app.netlify.com/drop
Lancer depuis le dossier data_sofascore :  python3 preparer_publication.py
(lance d'abord python3 serveur.py une fois, pour que les données du site soient à jour)

La copie contient le site, ses données, et seulement les photos et logos utilisés.
Elle demande aux moteurs de recherche de ne pas l'indexer : le lien n'est trouvable que si on te le donne.
"""
import json
import os
import re
import shutil

ICI = os.path.dirname(os.path.abspath(__file__))
SORTIE = os.path.join(ICI, "site_publie")


def copier(rel):
    src, dst = os.path.join(ICI, rel.lstrip("/")), os.path.join(SORTIE, rel.lstrip("/"))
    if os.path.isfile(src):
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
        return True
    return False


def main():
    os.makedirs(SORTIE, exist_ok=True)
    # 1. le site lui-même et ses données
    for f in os.listdir(os.path.join(ICI, "site")):
        if f.endswith((".html", ".js", ".css")):
            shutil.copy2(os.path.join(ICI, "site", f), os.path.join(SORTIE, f))
    if os.path.isdir(os.path.join(ICI, "site", "lib")):          # bibliothèque des visuels PNG
        shutil.copytree(os.path.join(ICI, "site", "lib"), os.path.join(SORTIE, "lib"), dirs_exist_ok=True)
    os.makedirs(os.path.join(SORTIE, "data"), exist_ok=True)
    chemins = set()
    for f in os.listdir(os.path.join(ICI, "site", "data")):
        if f.endswith(".json"):
            shutil.copy2(os.path.join(ICI, "site", "data", f), os.path.join(SORTIE, "data", f))
            texte = open(os.path.join(ICI, "site", "data", f), encoding="utf-8").read()
            chemins |= set(re.findall(r'"(/(?:logos|photo_psg|photo_site)/[^"]+)"', texte))
    # 2. seulement les photos et logos utilisés, et les polices
    n = sum(copier(c) for c in sorted(chemins))
    for f in os.listdir(os.path.join(ICI, "polices")):
        copier("/polices/" + f)
    # chemins relatifs (le site marche alors à la racine d'un domaine comme dans un sous-dossier)
    for d, _, fs in os.walk(SORTIE):
        for f in fs:
            if f.endswith((".json", ".css", ".js", ".html")):
                p = os.path.join(d, f)
                t = open(p, encoding="utf-8").read()
                t2 = re.sub(r'(["\'(])/(logos|photo_psg|photo_site|polices)/', r"\1\2/", t)
                if t2 != t:
                    open(p, "w", encoding="utf-8").write(t2)
    # 3. pas d'indexation par les moteurs de recherche (comme une vidéo « non répertoriée »)
    with open(os.path.join(SORTIE, "robots.txt"), "w") as f:
        f.write("User-agent: *\nDisallow: /\n")
    with open(os.path.join(SORTIE, "_headers"), "w") as f:
        f.write("/*\n  X-Robots-Tag: noindex, nofollow\n")
    page = os.path.join(SORTIE, "index.html")
    html = open(page, encoding="utf-8").read()
    if 'name="robots"' not in html:
        html = html.replace("<head>", '<head>\n<meta name="robots" content="noindex, nofollow">', 1)
        open(page, "w", encoding="utf-8").write(html)
    taille = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(SORTIE) for f in fs)
    print(f"Dossier prêt : {SORTIE}  ({n} images, {taille / 1e6:.1f} Mo)")
    print("Étape suivante : glisse ce dossier sur https://app.netlify.com/drop")


if __name__ == "__main__":
    main()
