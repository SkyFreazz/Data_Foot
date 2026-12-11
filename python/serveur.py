"""
Lance le nouveau site en local : python3 serveur.py
Avec mise à jour des données avant (nouveaux matchs, calendrier, blessures, communiqués) : python3 serveur.py --maj
Puis ouvre http://localhost:8000/site/ (le navigateur s'ouvre tout seul). Ctrl+C (ou stop du notebook) pour arrêter.
Pour l'instant : fichiers seulement. Le bouton « Mettre à jour » et les PNG viendront ensuite.
"""
import functools
import http.server
import os
import sys
import webbrowser

PORT = 8000
DOSSIER = os.path.dirname(os.path.abspath(__file__))

def mettre_a_jour_tout():
    """Les 4 mises à jour, dans l'ordre. Si l'une échoue, les autres continuent (le site garde les anciennes données)."""
    import time
    import outils_rapport as r
    import outils_transfermarkt as tm
    import outils_psg as psg
    etapes = [("Matchs et données physiques (Sofascore)", r.mettre_a_jour),
              ("Calendrier (Sofascore)", r.maj_calendrier),
              ("Blessures (Transfermarkt, 2 à 3 min)", tm.maj_blessures),
              ("Communiqués médicaux du PSG", lambda: psg.maj_points_medicaux(historique=True))]
    for nom, f in etapes:
        print(f"\n=== {nom} ===")
        t = time.time()
        try:
            f()
            print(f"OK ({time.time() - t:.0f} s)")
        except Exception as e:
            print(f"ÉCHEC : {e}  -> on continue avec les données déjà enregistrées")
    print("\n=== Préparation du site ===")


if __name__ == "__main__":
    os.chdir(DOSSIER)
    if "--maj" in sys.argv:
        mettre_a_jour_tout()
    import export_site
    export_site.main()                       # données à jour pour le site
    class SansCache(http.server.SimpleHTTPRequestHandler):
        """Demande au navigateur de toujours recharger les fichiers (sinon Safari garde d'anciennes versions)."""
        def end_headers(self):
            self.send_header("Cache-Control", "no-store, must-revalidate")
            super().end_headers()
    gestion = functools.partial(SansCache, directory=DOSSIER)
    with http.server.ThreadingHTTPServer(("127.0.0.1", PORT), gestion) as serveur:
        url = f"http://localhost:{PORT}/site/"
        print(f"Site ouvert sur {url}")
        webbrowser.open(url)
        try:
            serveur.serve_forever()
        except KeyboardInterrupt:
            print("Serveur arrêté.")
