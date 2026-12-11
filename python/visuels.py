"""
Visuels pour les réseaux sociaux (Instagram / X), générés avec matplotlib.

La police Inter (licence libre OFL) est fournie dans le dossier « polices ».
"""

import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
import pandas as pd
import numpy as np
from PIL import Image

# ---------------------------------------------------------------------------
# Charte graphique
# ---------------------------------------------------------------------------

DOSSIER_POLICES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "polices")
for f in (os.listdir(DOSSIER_POLICES) if os.path.isdir(DOSSIER_POLICES) else []):
    if f.lower().endswith((".otf", ".ttf")):
        font_manager.fontManager.addfont(os.path.join(DOSSIER_POLICES, f))
_noms_polices = {f.name for f in font_manager.fontManager.ttflist}
POLICE = ("Barlow Condensed" if "Barlow Condensed" in _noms_polices
          else "Inter" if "Inter" in _noms_polices else "DejaVu Sans")
# Une police condensée paraît plus petite à taille égale : on agrandit tous les textes d'environ 20 %
ECHELLE_TXT = 1.2 if POLICE == "Barlow Condensed" else 1.0

FOND = "#151A21"        # bleu-gris très sombre
TEXTE = "#ECE8E1"       # blanc cassé
DISCRET = "#8C939D"     # gris moyen pour les libellés
FILET = "#2A313B"       # lignes fines
BARRE = "#39424F"       # barre de distance
ACCENT = "#E4553F"      # une seule couleur d'accent (sprint)
ACCENT_DOUX = "#9C4537"  # même teinte, atténuée (course rapide)

SIGNATURE = ""          # ex. "@moncompte" : affiché en bas à droite
DOSSIER_LOGOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logos")
PSG_ID = 1644


def _logo(fig, team_id, x, y, taille):
    """Place le logo d'une équipe (coin bas-gauche en x, y ; taille en fraction de la largeur)."""
    import numpy as np
    from PIL import Image
    f = os.path.join(DOSSIER_LOGOS, f"{int(team_id)}.png")
    if not os.path.exists(f):
        return False
    w, h = fig.get_size_inches()
    ax = fig.add_axes([x, y, taille, taille * w / h])
    ax.imshow(np.asarray(Image.open(f).convert("RGBA")))
    ax.axis("off")
    return True

FORMATS = {"Instagram (1080 × 1350)": (10.8, 13.5), "X (1600 × 900)": (16, 9)}


def _nb(x, dec=1):
    """Nombre au format français."""
    return f"{x:.{dec}f}".replace(".", ",")


def _texte(fig, x, y, s, taille, couleur=TEXTE, poids="regular", **kw):
    return fig.text(x, y, s, fontsize=taille * ECHELLE_TXT, color=couleur, fontweight=poids, family=POLICE, **kw)


# ---------------------------------------------------------------------------
# Modèle 1 : bilan physique d'un match
# ---------------------------------------------------------------------------

REF_MATCHS = 15
REF_MINI = 5
CLAIR = "#C9C4BC"       # barre du meilleur des deux (duel, saison)
ECHELLE = "tiers"       # "tiers" : 3 couleurs de même largeur ; "reelle" : règle graduée linéaire
# Mêmes codes que le tableau de bord, adaptés au fond sombre
C_VERT = "#6DB784"        # en dessous de ses standards
C_JAUNE = "#D9B95B"       # dans sa fourchette habituelle
C_ROUGE = "#DE5F4C"       # au-dessus de ses standards
BANDE = "#59636F"         # fourchette habituelle
MEDIANE = "#C9CDD3"


def _coefs(base):
    """Coefficients d'entrée courte (même calcul que le tableau de bord)."""
    import outils_rapport as r
    return r.coefs_temps_de_jeu(base)


def _km90(km, minutes, coefs):
    """km par 90 min, corrigé du temps de jeu (une entrée courte gonfle le par 90)."""
    import outils_rapport as r
    return km / minutes * 90 / r.facteur_temps_de_jeu(minutes, coefs["km"])


DOSSIER_PHOTOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "photo_psg")
FICHIER_PHOTOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "photos_joueurs.csv")


def photo_joueur(nom):
    """Chemin de la photo d'un joueur d'après photos_joueurs.csv (joueur;fichier), ou None."""
    try:
        t = pd.read_csv(FICHIER_PHOTOS, sep=";", dtype=str, keep_default_na=False)
    except FileNotFoundError:
        return None
    import unicodedata
    nfc = lambda x: unicodedata.normalize("NFC", str(x))   # « é » peut être codé de deux façons
    f = t.loc[t["joueur"].map(nfc) == nfc(nom), "fichier"]
    if len(f) and f.iloc[0]:
        chemin = os.path.join(DOSSIER_PHOTOS, f.iloc[0])
        return chemin if os.path.exists(chemin) else None
    return None


def buste(chemin):
    """Photo détourée recadrée en buste (tête et épaules), en image PIL RGBA."""
    im = Image.open(chemin).convert("RGBA")
    x0, y0, x1, y1 = im.getchannel("A").point(lambda a: 255 if a > 20 else 0).getbbox()
    return im.crop((x0, y0, x1, min(y1, y0 + int((x1 - x0) * 0.9))))


def _buste(fig, chemin, x_droite, y_bas, hauteur):
    """Buste posé sur y_bas, aligné à droite sur x_droite."""
    im = buste(chemin)
    l, h = im.size
    largeur = hauteur * (l / h) * (fig.bbox.height / fig.bbox.width)
    ax = fig.add_axes([x_droite - largeur, y_bas, largeur, hauteur])
    ax.imshow(np.asarray(im))
    ax.axis("off")


def _norme(base, joueur_id, date, event_id, coefs):
    """(q1, médiane, q3) de ses km/90 corrigés sur ses derniers matchs mesurés avant ce match."""
    import outils_rapport as r
    h = base[(base["joueur_id"] == joueur_id) & (base["date"] < date) & (base["event_id"] != event_id)
             & (base["minutesPlayed"] >= 20) & base["kilometersCovered"].notna()]
    if "physique_estime" in h.columns:
        h = h[~h["physique_estime"].astype(bool)]
    h = r.matchs_reference(h, date, REF_MATCHS, REF_MINI)
    if len(h) < REF_MINI:
        return None
    km90 = _km90(h["kilometersCovered"], h["minutesPlayed"], coefs)
    return km90.quantile(0.25), km90.median(), km90.quantile(0.75)


def bilan_match(lignes, match, base, stade=None, coefs=None, sans_couleur=(), format_nom="Instagram (1080 × 1350)"):
    """
    lignes : les lignes de la base pour ce match (joueurs du PSG).
    match  : la ligne du calendrier.
    base   : toute la base (pour calculer la norme de chaque joueur).
    Seuls les joueurs avec un physique MESURÉ ont une barre.
    """
    if coefs is None:
        coefs = _coefs(base)
    larg, haut = FORMATS[format_nom]
    fig = plt.figure(figsize=(larg, haut), dpi=100, facecolor=FOND)

    utilises = lignes[lignes["minutesPlayed"] > 0]
    j = utilises[utilises["kilometersCovered"].notna()]
    if "physique_estime" in j.columns:
        j = j[~j["physique_estime"].astype(bool)]
    j = j.sort_values("kilometersCovered", ascending=True)

    # ---- En-tête centré : logo – score – logo, puis stade et date ----
    g, y0 = 0.06, 0.945
    dom, ext = (PSG_ID, match["adversaire_id"]) if match["domicile"] else (match["adversaire_id"], PSG_ID)
    s_dom, s_ext = ((match["score_psg"], match["score_adv"]) if match["domicile"]
                    else (match["score_adv"], match["score_psg"]))
    _texte(fig, 0.5, y0, "BILAN PHYSIQUE", 13, ACCENT, "semibold", ha="center")
    taille_logo = 0.115
    h_logo = taille_logo * larg / haut
    y_logo = y0 - 0.025 - h_logo
    ok1 = _logo(fig, dom, 0.5 - 0.19 - taille_logo / 2, y_logo, taille_logo)
    ok2 = _logo(fig, ext, 0.5 + 0.19 - taille_logo / 2, y_logo, taille_logo)
    _texte(fig, 0.5, y_logo + h_logo / 2, f"{int(s_dom)} – {int(s_ext)}", 54, TEXTE, "bold",
           ha="center", va="center")
    if not (ok1 and ok2):   # logos absents : on écrit les noms sous le score
        nom_dom = "PSG" if match["domicile"] else match["adversaire"]
        nom_ext = match["adversaire"] if match["domicile"] else "PSG"
        _texte(fig, 0.5, y_logo - 0.01, f"{nom_dom} – {nom_ext}", 14, DISCRET, ha="center")
    y_info = y_logo - 0.040
    if stade:
        _texte(fig, 0.5, y_info, stade, 14, TEXTE, "medium", ha="center")
        y_info -= 0.026
    _texte(fig, 0.5, y_info, f"{match['date']:%d/%m/%Y}  ·  {match['competition']}", 13, DISCRET, ha="center")

    if j.empty:
        _texte(fig, 0.5, 0.5, "Pas de données physiques mesurées pour ce match.", 16, DISCRET, ha="center")
        return fig

    # ---- Chiffres clés, de part et d'autre du centre ----
    y_filet_haut = y_info - 0.030
    fig.add_artist(plt.Line2D([g, 1 - g], [y_filet_haut] * 2, color=FILET, lw=1, transform=fig.transFigure))
    yk = y_filet_haut - 0.050
    cles = [(f"{_nb(j['kilometersCovered'].sum())} km", "distance totale"),
            (f"{len(utilises)}", "joueurs utilisés")]
    for x, (val, lib) in zip([0.31, 0.69], cles):
        _texte(fig, x, yk, val, 26, TEXTE, "semibold", ha="center")
        _texte(fig, x, yk - 0.026, lib, 12, DISCRET, ha="center")
    fig.add_artist(plt.Line2D([0.5, 0.5], [yk - 0.030, yk + 0.028], color=FILET, lw=1, transform=fig.transFigure))
    fig.add_artist(plt.Line2D([g, 1 - g], [yk - 0.048] * 2, color=FILET, lw=1, transform=fig.transFigure))

    # ---- Graphique ----
    ax = fig.add_axes([0.30, 0.065, 0.62, yk - 0.165])
    ax.set_facecolor(FOND)
    n = len(j)
    # sans_couleur : joueurs jamais colorés (les gardiens)
    normes = [None if l["joueur"] in sans_couleur else _norme(base, l["joueur_id"], l["date"], l["event_id"], coefs) for _, l in j.iterrows()]
    km = j["kilometersCovered"].values
    xmax = km.max() * 1.14
    ep = 0.62
    taille_nom = (13 if n <= 16 else 11) * ECHELLE_TXT
    for i, ((_, l), nm) in enumerate(zip(j.iterrows(), normes)):
        v = l["kilometersCovered"]
        coul = BARRE
        if nm:   # km/90 corrigé comparé à ses propres quartiles, comme sur le tableau de bord
            v90 = _km90(v, l["minutesPlayed"], coefs)
            coul = C_VERT if v90 < nm[0] else (C_ROUGE if v90 > nm[2] else C_JAUNE)
        ax.barh(i, v, height=ep, color=coul, zorder=2)
        ax.text(-xmax * 0.03, i + 0.05, l["joueur"], ha="right", va="center", fontsize=taille_nom,
                color=TEXTE, family=POLICE, fontweight="medium")
        ax.text(-xmax * 0.03, i - 0.33, f"{int(l['minutesPlayed'])}'", ha="right", va="center",
                fontsize=taille_nom - 3, color=DISCRET, family=POLICE)
        ax.text(v + xmax * 0.015, i, _nb(v), ha="left", va="center", fontsize=taille_nom,
                color=TEXTE, family=POLICE, fontweight="semibold")
        # part de la distance au-dessus de 20 km/h, écrite dans la barre
        hi = l.get("metersCoveredHighSpeedRunningKm", np.nan) + l.get("metersCoveredSprintingKm", np.nan)
        if pd.notna(hi) and v and v > xmax * 0.105:
            ax.text(v - xmax * 0.015, i, f"{_nb(hi / v * 100)} %", ha="right", va="center",
                    fontsize=taille_nom - 2, color=FOND if coul != BARRE else TEXTE, family=POLICE, fontweight="semibold")
    ax.set_xlim(0, xmax)
    ax.set_clip_on(False)
    ax.set_ylim(-0.75, n - 0.4)
    for s_ in ax.spines.values():
        s_.set_visible(False)
    ax.set_xticks([])
    ax.set_yticks([])

    # Photos rondes à gauche de chaque ligne
    pos = ax.get_position()
    y_lim = ax.get_ylim()
    pas_px = pos.height * fig.bbox.height / (y_lim[1] - y_lim[0])
    diam = min(0.85 * pas_px / fig.bbox.width, 0.045)
    for i, (_, l) in enumerate(j.iterrows()):
        photo = photo_joueur(l["joueur"])
        if photo:
            y_fig = pos.y0 + (i - y_lim[0]) / (y_lim[1] - y_lim[0]) * pos.height
            _photo_ronde(fig, photo, g + diam / 2, y_fig, diam)

    # ---- Légende (une ligne, centrée) ----
    yl = yk - 0.078
    _texte(fig, 0.5, yl - 0.024, "% dans la barre : part de la distance parcourue au-dessus de 20 km/h", 10.5, DISCRET, ha="center")
    items = [(C_VERT, "sous ses standards", 0.215), (C_JAUNE, "dans ses standards", 0.215), (C_ROUGE, "au-dessus", 0.13)]
    x = 0.5 - sum(p for *_, p in items) / 2
    for coul, lib, pas in items:
        fig.add_artist(plt.Rectangle((x, yl), 0.014, 0.010, color=coul, transform=fig.transFigure))
        _texte(fig, x + 0.022, yl, lib, 11, DISCRET)
        x += pas

    # ---- Pied de page ----
    _texte(fig, g, 0.03, "Données : Sofascore", 10, DISCRET)
    if SIGNATURE:
        _texte(fig, 1 - g, 0.03, SIGNATURE, 11, TEXTE, "semibold", ha="right")
    return fig


def en_png(fig):
    import io
    tampon = io.BytesIO()
    fig.savefig(tampon, format="png", dpi=100, facecolor=FOND)
    plt.close(fig)
    return tampon.getvalue()


# ---------------------------------------------------------------------------
# Modèle 2 : fiche joueur (saison + dernier match du PSG)
# ---------------------------------------------------------------------------

def _statut(v, q1, q3):
    return C_VERT if v < q1 else (C_ROUGE if v > q3 else C_JAUNE)


def _debut_saison(d):
    d = pd.Timestamp(d)
    return pd.Timestamp(d.year if d.month >= 7 else d.year - 1, 7, 1)


def _largeur(fig, txt, taille, poids="regular"):
    t = fig.text(0, 0, txt, fontsize=taille * ECHELLE_TXT, fontweight=poids, family=POLICE, alpha=0)
    w = t.get_window_extent(renderer=fig.canvas.get_renderer()).width / fig.bbox.width
    t.remove()
    return w


def _ligne_barre(fig, y, titre, v, valeur_txt, q1=None, q3=None, ref_vals=None, fmt=None, neutre_max=None,
                 sans_ref="pas assez de matchs de référence"):
    """
    Une barre par donnée : vert jusqu'au 1er quartile, jaune jusqu'au 3e, rouge au-delà ;
    un trait noir à la valeur du match, la valeur au bout de la barre, les quartiles aux changements de couleur.
    neutre_max : barre grise simple de 0 à neutre_max (temps de jeu).
    """
    g, x0, x1 = 0.06, 0.06, 0.83
    hb = 0.017                         # épaisseur de la barre (fraction de la hauteur)
    _texte(fig, g, y + 0.020, titre, 12.5, TEXTE, "medium")
    yb = y - hb / 2
    if neutre_max is not None:
        X = lambda t: x0 + t / neutre_max * (x1 - x0)
        fig.add_artist(plt.Rectangle((x0, yb), x1 - x0, hb, color=FILET, transform=fig.transFigure))
        fig.add_artist(plt.Rectangle((x0, yb), X(v) - x0, hb, color=BARRE, transform=fig.transFigure))
    elif q1 is None:
        fig.add_artist(plt.Rectangle((x0, yb), x1 - x0, hb, color=FILET, transform=fig.transFigure))
        _texte(fig, (x0 + x1) / 2, y, sans_ref, 10.5, DISCRET,
               ha="center", va="center")
        _texte(fig, x1 + 0.018, y, valeur_txt, 17, TEXTE, "semibold", va="center")
        return
    else:
        bas, haut = min(min(ref_vals), v), max(max(ref_vals), v)
        marge = (haut - bas) * 0.15 or abs(haut) * 0.1 or 1
        bas, haut = max(0, bas - marge), haut + marge
        if ECHELLE == "tiers":
            # chaque couleur occupe un tiers ; la valeur est placée proportionnellement dans sa zone
            def X(t):
                bornes = [(bas, q1, 0), (q1, q3, 1), (q3, haut, 2)]
                for a_, b2, k in bornes:
                    if t <= b2 or k == 2:
                        frac = 0.5 if b2 == a_ else min(max((t - a_) / (b2 - a_), 0), 1)
                        return x0 + (k + frac) / 3 * (x1 - x0)
        else:
            X = lambda t: x0 + (t - bas) / (haut - bas) * (x1 - x0)
        for xa, xb_, coul in [(x0, X(q1), C_VERT), (X(q1), X(q3), C_JAUNE), (X(q3), x1, C_ROUGE)]:
            fig.add_artist(plt.Rectangle((xa, yb), max(xb_ - xa, 0), hb, color=coul, lw=0,
                                         transform=fig.transFigure))
        # quartiles aux changements de couleur (écartés s'ils se chevauchent)
        t1, t3 = fmt(q1), fmt(q3)
        w1, w3 = _largeur(fig, t1, 10.5), _largeur(fig, t3, 10.5)
        c1, c3 = X(q1), X(q3)
        ecart = (w1 + w3) / 2 + 0.012
        if c3 - c1 < ecart:
            mil = (c1 + c3) / 2
            c1, c3 = mil - ecart / 2, mil + ecart / 2
        for c, t in [(c1, t1), (c3, t3)]:
            _texte(fig, c, yb - 0.017, t, 10.5, DISCRET, ha="center")
        for c in (X(q1), X(q3)):
            fig.add_artist(plt.Line2D([c, c], [yb - 0.004, yb], color=DISCRET, lw=1, transform=fig.transFigure))
    # curseur « bouton » à la valeur du match : pastille claire cerclée de fond, qui déborde de la barre
    xv = min(max(X(v), x0 + 0.004), x1 - 0.004)
    yc = yb + hb / 2
    fig.add_artist(plt.Line2D([xv], [yc - 0.0015], marker="o", ms=24, color="#000000", alpha=0.35, mew=0,
                              transform=fig.transFigure, zorder=6))       # ombre
    fig.add_artist(plt.Line2D([xv], [yc], marker="o", ms=22, color=TEXTE, mec=FOND, mew=3,
                              transform=fig.transFigure, zorder=7))
    _texte(fig, x1 + 0.018, y, valeur_txt, 17, TEXTE, "semibold", va="center")


def fiche_joueur(base, cal, nom, date_naissance, poste, coefs=None, aujourd_hui=None, event_id=None,
                 photo="auto", format_nom="Instagram (1080 × 1350)"):
    """
    base : toute la base ; cal : le calendrier (colonnes jour/date, statut...).
    date_naissance : pd.Timestamp ou None ; poste : libellé du poste principal.
    event_id : le match du PSG à analyser (par défaut le dernier match terminé).
    """
    import outils_rapport as r
    if coefs is None:
        coefs = r.coefs_temps_de_jeu(base)
    aujourd_hui = pd.Timestamp(aujourd_hui or pd.Timestamp.today()).normalize()
    larg, haut = FORMATS[format_nom]
    fig = plt.figure(figsize=(larg, haut), dpi=100, facecolor=FOND)
    g = 0.06
    hj = base[base["joueur"] == nom].copy()
    if "physique_estime" not in hj.columns:
        hj["physique_estime"] = False
    hj["physique_estime"] = hj["physique_estime"].astype(bool)

    # ---- En-tête ----
    _texte(fig, g, 0.945, "FICHE JOUEUR", 13, ACCENT, "semibold")
    _texte(fig, g, 0.885, nom, 38, TEXTE, "bold")
    _texte(fig, g, 0.848, poste or "", 15, TEXTE, "medium")
    if date_naissance is not None and not pd.isna(date_naissance):
        dn = pd.Timestamp(date_naissance)
        age = aujourd_hui.year - dn.year - ((aujourd_hui.month, aujourd_hui.day) < (dn.month, dn.day))
        _texte(fig, g, 0.820, f"Né le {dn:%d/%m/%Y}  ·  {age} ans", 13, DISCRET)
    photo = photo_joueur(nom) if photo == "auto" else photo
    if photo:       # buste posé sur le filet, à droite
        _buste(fig, photo, 0.94, 0.7905, 0.19)
    else:
        _logo(fig, PSG_ID, 0.94 - 0.115, 0.812, 0.115)
    fig.add_artist(plt.Line2D([g, 1 - g], [0.790] * 2, color=FILET, lw=1, transform=fig.transFigure))

    # ---- Saison ----
    annee = aujourd_hui.year if aujourd_hui.month >= 7 else aujourd_hui.year - 1
    debut = pd.Timestamp(annee, 7, 1)
    saison = hj[(hj["date"] >= debut) & (hj["date"] < aujourd_hui + pd.Timedelta(days=1))]
    joues = saison[saison["minutesPlayed"] > 0]
    fini = cal["termine"] if "termine" in cal.columns else (cal["statut"] == "finished")
    passes = cal[fini & (cal["date"] >= debut) & (cal["date"] < aujourd_hui + pd.Timedelta(days=1))]
    minutes_max = (len(passes) + int((~saison["match_psg"]).sum())) * 90
    minutes = saison["minutesPlayed"].sum()
    mes = joues[joues["kilometersCovered"].notna() & ~joues["physique_estime"]]
    km90 = mes["kilometersCovered"].sum() / mes["minutesPlayed"].sum() * 90 if len(mes) else None

    _texte(fig, g, 0.762, f"SAISON {annee}-{str(annee + 1)[-2:]}", 12, DISCRET, "semibold")
    ys = 0.712
    expo = f" ({minutes / minutes_max * 100:.0f} %)" if minutes_max else ""
    cles = [(f"{len(joues)}", "", "matchs disputés"),
            (f"{minutes:.0f} min", expo, "exposition"),
            (_nb(km90) if km90 else "–", "", "km / 90 min")]
    for i, (val, suite, lib) in enumerate(cles):
        x = (i + 0.5) / 3
        if suite:   # valeur + (part) centrés ensemble dans la colonne
            w_val, w_suite = _largeur(fig, val, 30, "semibold"), _largeur(fig, suite, 15)
            x_deb = x - (w_val + 0.008 + w_suite) / 2
            _texte(fig, x_deb, ys, val, 30, TEXTE, "semibold")
            _texte(fig, x_deb + w_val + 0.008, ys + 0.002, suite, 15, DISCRET)
        else:
            _texte(fig, x, ys, val, 30, TEXTE, "semibold", ha="center")
        _texte(fig, x, ys - 0.028, lib, 12, DISCRET, ha="center")
        if i:
            fig.add_artist(plt.Line2D([i / 3] * 2, [ys - 0.032, ys + 0.034], color=FILET, lw=1,
                                      transform=fig.transFigure))
    fig.add_artist(plt.Line2D([g, 1 - g], [0.662] * 2, color=FILET, lw=1, transform=fig.transFigure))

    # ---- Dernier match du PSG ----
    passes = passes.sort_values("date")
    m = None
    if len(passes):
        choisi = passes[passes["event_id"] == event_id] if event_id is not None else passes.iloc[0:0]
        m = choisi.iloc[0] if len(choisi) else passes.iloc[-1]
    dernier = m is not None and m["event_id"] == passes["event_id"].iloc[-1]
    if m is None:
        return fig
    dom, ext = (PSG_ID, m["adversaire_id"]) if m["domicile"] else (m["adversaire_id"], PSG_ID)
    s_dom, s_ext = (m["score_psg"], m["score_adv"]) if m["domicile"] else (m["score_adv"], m["score_psg"])
    tl = 0.085                           # taille des logos (et du carré temps de jeu), en largeur
    hl = tl * larg / haut                # même taille en hauteur : un carré
    yl = 0.545
    yc = yl + hl / 2
    _logo(fig, dom, g, yl, tl)
    _texte(fig, g + tl + 0.025, yc, f"{int(s_dom)} – {int(s_ext)}", 34, TEXTE, "bold", va="center")
    x_ext = g + tl + 0.05 + _largeur(fig, f"{int(s_dom)} – {int(s_ext)}", 34, "bold")
    _logo(fig, ext, x_ext, yl, tl)
    x_info = x_ext + tl + 0.035
    adv = m["adversaire"] if "adversaire" in m else ""
    _texte(fig, x_info, yc + 0.010, ("PSG – " + adv) if m["domicile"] else (adv + " – PSG"), 14, TEXTE, "medium",
           va="center")
    _texte(fig, x_info, yc - 0.016, f"{m['date']:%d/%m/%Y}  ·  {m['competition']}", 12, DISCRET, va="center")

    ligne = hj[hj["event_id"] == m["event_id"]]
    l = ligne.iloc[0] if len(ligne) else None
    mins = float(l["minutesPlayed"]) if l is not None and pd.notna(l["minutesPlayed"]) else 0.0

    # Carré temps de jeu, à droite, de la taille des logos
    from matplotlib.patches import FancyBboxPatch
    xc0 = 1 - g - tl
    fig.add_artist(FancyBboxPatch((xc0, yl), tl, hl, boxstyle="round,pad=0,rounding_size=0.008",
                                  fc="none", ec=ACCENT, lw=2.2, transform=fig.transFigure, mutation_aspect=larg / haut))
    _texte(fig, xc0 + tl / 2, yc, f"{mins:.0f}'" if mins else "–", 26, ACCENT, "bold", ha="center", va="center")

    if mins == 0:
        _texte(fig, 0.5, 0.27, "Non utilisé", 26, DISCRET, "semibold", ha="center")
        _texte(fig, g, 0.025, "Données : Sofascore", 10, DISCRET)
        return fig

    # Référence : ses 15 derniers matchs mesurés (>= 20 min) de la SAISON EN COURS, club + sélection
    ref = r.matchs_reference(hj[(hj["date"] < m["date"].normalize()) & (hj["minutesPlayed"] >= 20)
                                & hj["kilometersCovered"].notna() & ~hj["physique_estime"]],
                             m["date"], REF_MATCHS, REF_MINI)
    n_prec = int((ref["date"] < _debut_saison(m["date"])).sum())
    gardien = (poste or "").lower().startswith("gardien")
    assez = len(ref) >= REF_MINI and not gardien
    f_km = r.facteur_temps_de_jeu(mins, coefs["km"])
    f_sp = r.facteur_temps_de_jeu(mins, coefs["sprints"])

    def q(serie):
        if assez:
            return dict(q1=serie.quantile(0.25), q3=serie.quantile(0.75), ref_vals=serie.tolist())
        return dict(sans_ref="pas de comparaison pour un gardien" if gardien else "pas assez de matchs de référence")

    rows_y = [None] + [0.462 - i * 0.066 for i in range(6)]

    km = l["kilometersCovered"]
    if pd.isna(km) or bool(l.get("physique_estime", False)):
        _texte(fig, 0.5, 0.25, "Données physiques pas encore disponibles", 16, DISCRET, ha="center")
        _texte(fig, g, 0.03, "Données : Sofascore", 10, DISCRET)
        return fig

    k90 = ref["kilometersCovered"] / ref["minutesPlayed"] * 90 / r.facteur_temps_de_jeu(ref["minutesPlayed"], coefs["km"])
    _ligne_barre(fig, rows_y[1], "Distance totale", km, f"{_nb(km, 2)} km", fmt=lambda x: _nb(x, 1),
                 **q(k90 * mins / 90 * f_km))
    for i, (titre, col) in enumerate([("Course · 15-20 km/h", "metersCoveredRunningKm"),
                                      ("Course rapide · 20-25 km/h", "metersCoveredHighSpeedRunningKm"),
                                      ("Sprint · plus de 25 km/h", "metersCoveredSprintingKm")]):
        v_km = l[col]
        pct = v_km / km * 100
        _ligne_barre(fig, rows_y[2 + i], f"{titre}  ·  {_nb(v_km, 2)} km", pct, f"{_nb(pct)} %",
                     fmt=lambda x: _nb(x) + " %", **q(ref[col] / ref["kilometersCovered"] * 100))
    ns = l["numberOfSprints"]
    s90 = ref["numberOfSprints"] / ref["minutesPlayed"] * 90 / r.facteur_temps_de_jeu(ref["minutesPlayed"], coefs["sprints"])
    _ligne_barre(fig, rows_y[5], "Nombre de sprints", ns, f"{ns:.0f}", fmt=lambda x: f"{x:.0f}",
                 **q(s90 * mins / 90 * f_sp))
    vm = l["topSpeed"]
    _ligne_barre(fig, rows_y[6], "Vitesse max", vm, f"{_nb(vm)} km/h", fmt=lambda x: _nb(x), **q(ref["topSpeed"]))

    # ---- Pied de page : légende des standards, puis la source ----
    if gardien:
        _texte(fig, g, 0.025, "Données : Sofascore", 10, DISCRET)
        return fig
    x = g
    for coul, lib in [(C_VERT, "sous ses standards"), (C_JAUNE, "dans ses standards"), (C_ROUGE, "au-dessus")]:
        fig.add_artist(plt.Rectangle((x, 0.054), 0.014, 0.010, color=coul, transform=fig.transFigure))
        _texte(fig, x + 0.022, 0.054, lib, 11, DISCRET)
        x += 0.022 + _largeur(fig, lib, 11) + 0.035
    fig.add_artist(plt.Line2D([x + 0.007], [0.059], marker="o", ms=11, color=TEXTE, mec=FOND, mew=1.5,
                              transform=fig.transFigure))
    _texte(fig, x + 0.022, 0.054, "ce match", 11, DISCRET)
    _texte(fig, g, 0.025, f"Données : Sofascore  ·  quartiles calculés sur ses {len(ref)} matchs mesurés "
                          + (f"de la saison (club et sélection)" if not n_prec else
                             f"(dont {n_prec} de la saison dernière avec le PSG)"), 10, DISCRET)
    return fig


# ---------------------------------------------------------------------------
# Modèle 3 : Top 3 d'une période (matchs du PSG uniquement)
# ---------------------------------------------------------------------------

def _photo_ronde(fig, chemin, xc, yc, diametre):
    """Visage du joueur dans un rond (diamètre en fraction de la largeur), centré sur (xc, yc)."""
    from PIL import ImageDraw
    im = buste(chemin)
    l, h = im.size
    cote = int(l * 0.62)                       # carré centré sur le visage, en haut du buste
    x0 = (l - cote) // 2
    im = im.crop((x0, 0, x0 + cote, cote)).resize((300, 300))
    fond = Image.new("RGBA", (300, 300), BARRE)
    fond.alpha_composite(im)
    masque = Image.new("L", (300, 300), 0)
    ImageDraw.Draw(masque).ellipse((0, 0, 299, 299), fill=255)
    fond.putalpha(masque)
    hauteur = diametre * fig.bbox.width / fig.bbox.height
    ax = fig.add_axes([xc - diametre / 2, yc - hauteur / 2, diametre, hauteur])
    ax.imshow(np.asarray(fond))
    ax.axis("off")


def top3_periode(base, cal, debut, fin, titre, sans=(), min_part=0.5,
                 format_nom="Instagram (1080 × 1350)"):
    """
    debut, fin : bornes incluses (dates) ; titre : ex. « Octobre 2026 ».
    sans : joueurs exclus (les gardiens) ; min_part : part minimale des minutes possibles pour le km/90.
    """
    debut, fin = pd.Timestamp(debut).normalize(), pd.Timestamp(fin).normalize() + pd.Timedelta(days=1)
    fini = cal["termine"] if "termine" in cal.columns else (cal["statut"] == "finished")
    matchs = cal[fini & (cal["date"] >= debut) & (cal["date"] < fin)]
    d = base[base["event_id"].isin(matchs["event_id"]) & base["match_psg"] & (base["minutesPlayed"] > 0)
             & ~base["joueur"].isin(sans)].copy()
    if "physique_estime" in d.columns:
        d = d[~d["physique_estime"].astype(bool)]
    possible = len(matchs) * 90
    # Exposition : toutes les minutes jouées avec le PSG sur la période (mesurées ou non)
    expo = d.groupby("joueur").agg(minutes=("minutesPlayed", "sum"), matchs=("event_id", "nunique"))
    mes = d[d["kilometersCovered"].notna()]
    g = mes.groupby("joueur")
    cumul = pd.DataFrame({"km": g["kilometersCovered"].sum(), "sprints": g["numberOfSprints"].sum(),
                          "minutes": g["minutesPlayed"].sum(), "matchs": g.size(),
                          "course": g["metersCoveredHighSpeedRunningKm"].sum() + g["metersCoveredSprintingKm"].sum()})
    cumul["pct_course"] = cumul["course"] / cumul["km"] * 100

    categories = [
        ("EXPOSITION", expo["minutes"].nlargest(3),
         lambda j, x: f"{x:.0f} min", lambda j: f"{expo.loc[j, 'minutes'] / possible * 100:.0f} % du temps de jeu"),
        ("DISTANCE TOTALE", cumul["km"].nlargest(3),
         lambda j, x: f"{_nb(x)} km", lambda j: f"{cumul.loc[j, 'matchs']} matchs"),
        ("SPRINTS", cumul["sprints"].nlargest(3),
         lambda j, x: f"{x:.0f}", lambda j: f"{cumul.loc[j, 'matchs']} matchs"),
        ("% DE COURSE RAPIDE  (PLUS DE 20 KM/H)", cumul.loc[cumul["minutes"] >= possible * min_part, "pct_course"].nlargest(3),
         lambda j, x: f"{_nb(x)} %", lambda j: f"{_nb(cumul.loc[j, 'course'])} km en course rapide"),
    ]

    larg, haut = FORMATS[format_nom]
    fig = plt.figure(figsize=(larg, haut), dpi=100, facecolor=FOND)
    g_ = 0.06
    _texte(fig, g_, 0.945, "TOP 3", 13, ACCENT, "semibold")
    _texte(fig, g_, 0.890, titre, 38, TEXTE, "bold")
    _texte(fig, g_, 0.858, f"{len(matchs)} matchs du PSG  ·  {debut:%d/%m} – {fin - pd.Timedelta(days=1):%d/%m/%Y}",
           13, DISCRET)
    _logo(fig, PSG_ID, 0.94 - 0.10, 0.850, 0.10)

    y = 0.815
    hauteur_bloc = 0.183
    for nom_cat, top, fmt_val, fmt_det in categories:
        fig.add_artist(plt.Line2D([g_, 1 - g_], [y] * 2, color=FILET, lw=1, transform=fig.transFigure))
        _texte(fig, g_, y - 0.030, nom_cat, 12, DISCRET, "semibold")
        maxi = top.max() if len(top) else 1
        for k, (joueur, val) in enumerate(top.items()):
            yr = y - 0.062 - k * 0.040
            premier = k == 0
            _texte(fig, g_ + 0.005, yr, str(k + 1), 17 if premier else 15,
                   ACCENT if premier else DISCRET, "bold", va="center")
            photo = photo_joueur(joueur)
            if photo:
                _photo_ronde(fig, photo, g_ + 0.072, yr, 0.044)
            _texte(fig, g_ + 0.110, yr, joueur, 16 if premier else 15, ACCENT if premier else TEXTE,
                   "semibold" if premier else "regular", va="center")
            _texte(fig, 0.60, yr, fmt_det(joueur), 11.5, DISCRET, va="center")
            _texte(fig, 0.94, yr, fmt_val(joueur, val), 17 if premier else 15, ACCENT if premier else TEXTE,
                   "bold" if premier else "medium", ha="right", va="center")
        y -= hauteur_bloc

    _texte(fig, g_, 0.030, f"Données : Sofascore  ·  matchs du PSG uniquement  ·  % de course rapide : au moins "
                           f"{min_part * 100:.0f} % du temps de jeu possible", 10, DISCRET)
    return fig


# ---------------------------------------------------------------------------
# Vignettes rondes pour les tableaux du tableau de bord
# ---------------------------------------------------------------------------

_VIGNETTES = {}


def vignette(nom, taille=96):
    """Visage du joueur dans un rond, en image PNG encodée pour les tableaux Streamlit (None sans photo)."""
    if nom in _VIGNETTES:
        return _VIGNETTES[nom]
    import base64, io
    from PIL import ImageDraw
    chemin = photo_joueur(nom)
    uri = None
    if chemin:
        im = buste(chemin)
        l, h = im.size
        cote = int(l * 0.62)
        x0 = (l - cote) // 2
        im = im.crop((x0, 0, x0 + cote, cote)).resize((taille, taille))
        fond = Image.new("RGBA", (taille, taille), BARRE)
        fond.alpha_composite(im)
        masque = Image.new("L", (taille, taille), 0)
        ImageDraw.Draw(masque).ellipse((0, 0, taille - 1, taille - 1), fill=255)
        fond.putalpha(masque)
        tampon = io.BytesIO()
        fond.save(tampon, format="PNG")
        uri = "data:image/png;base64," + base64.b64encode(tampon.getvalue()).decode()
    _VIGNETTES[nom] = uri
    return uri


# ---------------------------------------------------------------------------
# Modèle 4 : charge d'une période (enchaînement de matchs du PSG)
# ---------------------------------------------------------------------------

def charge_periode(base, cal, debut, fin, titre, sans_km=(), titulaires=None, coupure_jours=9,
                   format_nom="Instagram (1080 × 1350)"):
    """
    Une ligne par joueur utilisé : une case par match (remplie selon ses minutes, depuis la gauche
    pour un titulaire, depuis la droite pour un remplaçant), puis ses cumuls.
    titulaires : {event_id: {joueur_id: bool}} ; à défaut, les 11 joueurs les plus utilisés du match.
    Une trêve (plus de coupure_jours jours entre deux matchs) est signalée par un trait pointillé.
    """
    from matplotlib.patches import FancyBboxPatch
    debut, fin = pd.Timestamp(debut).normalize(), pd.Timestamp(fin).normalize() + pd.Timedelta(days=1)
    fini = cal["termine"] if "termine" in cal.columns else (cal["statut"] == "finished")
    matchs = cal[fini & (cal["date"] >= debut) & (cal["date"] < fin)].sort_values("date")
    d = base[base["event_id"].isin(matchs["event_id"]) & base["match_psg"]].copy()
    if "physique_estime" not in d.columns:
        d["physique_estime"] = False
    d["physique_estime"] = d["physique_estime"].astype(bool)
    mins = d.pivot_table(index="joueur", columns="event_id", values="minutesPlayed", aggfunc="sum").fillna(0)
    mins = mins.reindex(columns=matchs["event_id"], fill_value=0)
    mins = mins[mins.sum(axis=1) > 0]
    ids = d.groupby("joueur")["joueur_id"].first()

    # Titulaire ou remplaçant pour chaque match
    titulaires = dict(titulaires or {})
    for ev in matchs["event_id"]:
        if not titulaires.get(ev):
            dm = d[d["event_id"] == ev].sort_values("minutesPlayed", ascending=False)
            titulaires[ev] = {pid: k < 11 for k, pid in enumerate(dm["joueur_id"])}

    # Cumuls sur les matchs mesurés
    mes = d[d["kilometersCovered"].notna() & ~d["physique_estime"] & (d["minutesPlayed"] > 0)]
    g_ = mes.groupby("joueur")
    cumul = pd.DataFrame({"km": g_["kilometersCovered"].sum(), "min_mes": g_["minutesPlayed"].sum(),
                          "hi": g_["metersCoveredHighSpeedRunningKm"].sum() + g_["metersCoveredSprintingKm"].sum(),
                          "sprints": g_["numberOfSprints"].sum()})
    cumul["km90"] = cumul["km"] / cumul["min_mes"] * 90
    cumul["pct_hi"] = cumul["hi"] / cumul["km"] * 100
    ordre = mins.sum(axis=1).sort_values(ascending=False).index
    n_j, n_m = len(ordre), len(matchs)

    larg, haut = FORMATS[format_nom]
    fig = plt.figure(figsize=(larg, haut), dpi=100, facecolor=FOND)
    g = 0.06
    jours = (matchs["date"].max().normalize() - matchs["date"].min().normalize()).days + 1 if n_m else 0
    _texte(fig, g, 0.945, "CHARGE", 13, ACCENT, "semibold")
    _texte(fig, g, 0.890, titre, 38, TEXTE, "bold")
    sous_titre = f"{n_m} matchs en {jours} jours" if n_m else ""
    if n_m and f"{debut:%d/%m}" not in titre and f"{matchs['date'].min():%d/%m}" not in titre:
        sous_titre += f"  ·  {matchs['date'].min():%d/%m} – {matchs['date'].max():%d/%m/%Y}"
    _texte(fig, g, 0.858, sous_titre, 13, DISCRET)
    _logo(fig, PSG_ID, 0.94 - 0.10, 0.850, 0.10)
    fig.add_artist(plt.Line2D([g, 1 - g], [0.822] * 2, color=FILET, lw=1, transform=fig.transFigure))

    # Colonnes des cases, avec un intervalle en plus à chaque trêve
    dates = matchs["date"].dt.normalize().tolist()
    coupures = [k for k in range(1, n_m) if (dates[k] - dates[k - 1]).days > coupure_jours]
    x_cases0, x_cases1 = 0.350, 0.605
    unites = n_m + 0.7 * len(coupures)
    pas_c = (x_cases1 - x_cases0) / max(unites, 1)
    larg_case = pas_c * 0.74
    x_col, decal = [], 0.0
    for k in range(n_m):
        if k in coupures:
            decal += 0.7
        x_col.append(x_cases0 + (k + decal) * pas_c)
    colonnes = [("exposition", 0.755), ("km", 0.822), ("% > 20", 0.886), ("sprints", 0.945)]

    # En-tête
    y_ent = 0.778
    t_logo = min(0.032, pas_c * 0.75)
    for k, (_, m) in enumerate(matchs.iterrows()):
        xc = x_col[k] + larg_case / 2
        if not _logo(fig, m["adversaire_id"], xc - t_logo / 2, y_ent - t_logo * larg / haut / 2, t_logo):
            _texte(fig, xc, y_ent, str(m["adversaire"])[:3].upper(), 9.5, DISCRET, ha="center", va="center")
        _texte(fig, xc, y_ent - 0.030, f"{m['date']:%d/%m}", 9, DISCRET, ha="center", va="center")
    for lib, x in colonnes:
        _texte(fig, x, y_ent - 0.012, lib, 10.5, DISCRET, ha="right", va="center")

    # Lignes joueurs
    y_haut, y_bas = 0.718, 0.082
    pas = min((y_haut - y_bas) / max(n_j, 1), 0.045)
    taille = 12.5 if pas >= 0.034 else 11.5
    diam = min(pas * 0.74 * haut / larg, 0.038)
    h_case = pas * 0.40
    for i, joueur in enumerate(ordre):
        y = y_haut - i * pas
        if i % 2 == 0:
            fig.add_artist(plt.Rectangle((g - 0.01, y - pas / 2), 1 - 2 * g + 0.02, pas, color="#1A2029",
                                         lw=0, transform=fig.transFigure, zorder=0))
        photo = photo_joueur(joueur)
        if photo:
            _photo_ronde(fig, photo, g + diam / 2, y, diam)
        _texte(fig, g + diam + 0.015, y, joueur, taille, TEXTE, "medium", va="center")
        for k, ev in enumerate(matchs["event_id"]):
            x0 = x_col[k]
            mn = float(mins.loc[joueur, ev])
            fig.add_artist(FancyBboxPatch((x0, y - h_case / 2), larg_case, h_case,
                                          boxstyle="round,pad=0,rounding_size=0.004", fc=FILET, ec="none",
                                          transform=fig.transFigure, mutation_aspect=larg / haut))
            if mn > 0:
                w = larg_case * min(mn, 90) / 90
                tit = titulaires[ev].get(ids[joueur], True)
                xr = x0 if tit else x0 + larg_case - w      # remplaçant : rempli depuis la droite
                fig.add_artist(FancyBboxPatch((xr, y - h_case / 2), w, h_case,
                                              boxstyle="round,pad=0,rounding_size=0.004", fc=TEXTE, ec="none",
                                              alpha=0.85, transform=fig.transFigure, mutation_aspect=larg / haut))
        c = cumul.loc[joueur] if joueur in cumul.index and joueur not in sans_km else None
        valeurs = [f"{mins.loc[joueur].sum():.0f} min",
                   _nb(c["km"]) if c is not None else "–",
                   f"{_nb(c['pct_hi'])} %" if c is not None and c["min_mes"] >= 90 else "–",
                   f"{c['sprints']:.0f}" if c is not None else "–"]
        for (lib, x), val in zip(colonnes, valeurs):
            if lib == "exposition":     # « 450 (83 %) » : minutes en gras, part du temps de jeu en gris
                pct_txt = f" ({mins.loc[joueur].sum() / (n_m * 90) * 100:.0f} %)"
                _texte(fig, x, y, pct_txt, taille - 2, DISCRET, ha="right", va="center")
                x -= _largeur(fig, pct_txt, taille - 2)
            _texte(fig, x, y, val, taille, TEXTE, "semibold" if lib == "exposition" else "regular",
                   ha="right", va="center")

    # Trêves : trait pointillé entre les deux colonnes, sur toute la hauteur
    for k in coupures:
        xm = (x_col[k - 1] + larg_case + x_col[k]) / 2
        fig.add_artist(plt.Line2D([xm, xm], [y_haut - (n_j - 0.5) * pas, y_ent + 0.02], color=ACCENT, lw=1.2,
                                  ls=(0, (2, 3)), alpha=0.9, transform=fig.transFigure, zorder=3))
        _texte(fig, xm, y_ent + 0.032, "trêve", 9.5, ACCENT, "semibold", ha="center", va="center")

    _texte(fig, g, 0.046, "Case pleine = 90 min · remplie par la gauche : titulaire, par la droite : entré en jeu"
                          "  ·  pointillé rouge : trêve internationale", 10, DISCRET)
    _texte(fig, g, 0.026, "Données : Sofascore  ·  matchs du PSG  ·  % > 20 : part de la distance au-dessus de 20 km/h  ·  "
                          "% dès 90 min mesurées", 10, DISCRET)
    return fig



# ---------------------------------------------------------------------------
# Modèle 5 : bilan d'une période (mois) = équipe + top 3 par catégorie
# ---------------------------------------------------------------------------

def bilan_periode(base, cal, debut, fin, titre, sans=(), min_part=0.5, format_nom="Instagram (1080 × 1350)"):
    """
    Bilan sportif, chiffres d'équipe, distance de l'équipe match par match (le plus intense en rouge),
    puis un mini top 3 pour exposition, distance, sprints et % au-dessus de 20 km/h.
    sans : joueurs exclus des tops (les gardiens).
    """
    debut, fin = pd.Timestamp(debut).normalize(), pd.Timestamp(fin).normalize() + pd.Timedelta(days=1)
    fini = cal["termine"] if "termine" in cal.columns else (cal["statut"] == "finished")
    M = cal[fini & (cal["date"] >= debut) & (cal["date"] < fin)
            & ~cal["competition"].astype(str).str.contains("Friendly", case=False)].sort_values("date")   # sans amicaux
    d = base[base["event_id"].isin(M["event_id"]) & base["match_psg"] & (base["minutesPlayed"] > 0)].copy()
    if "physique_estime" in d.columns:
        d = d[~d["physique_estime"].astype(bool)]
    mes = d[d["kilometersCovered"].notna()]
    km_match = mes.groupby("event_id")["kilometersCovered"].sum()
    hi_match = (mes["metersCoveredHighSpeedRunningKm"] + mes["metersCoveredSprintingKm"]).groupby(mes["event_id"]).sum()
    V = int((M["score_psg"] > M["score_adv"]).sum())
    N = int((M["score_psg"] == M["score_adv"]).sum())
    D = int((M["score_psg"] < M["score_adv"]).sum())

    larg, haut = FORMATS[format_nom]
    fig = plt.figure(figsize=(larg, haut), dpi=100, facecolor=FOND)
    g = 0.06
    filet = lambda y: fig.add_artist(plt.Line2D([g, 1 - g], [y] * 2, color=FILET, lw=1, transform=fig.transFigure))
    _texte(fig, g, 0.945, "BILAN", 13, ACCENT, "semibold")
    _texte(fig, g, 0.890, titre, 38, TEXTE, "bold")
    sous_titre = f"{len(M)} matchs du PSG"
    if f"{debut:%d/%m}" not in titre:          # dates déjà dans le titre : inutile de les répéter
        sous_titre += f"  ·  {debut:%d/%m} – {fin - pd.Timedelta(days=1):%d/%m/%Y}"
    _texte(fig, g, 0.858, sous_titre, 13, DISCRET)
    _logo(fig, PSG_ID, 0.94 - 0.10, 0.850, 0.10)
    filet(0.822)

    # Bilan sportif
    ys = 0.776
    for i, (val, lib, coul) in enumerate([(V, "victoires", C_VERT), (N, "nuls", DISCRET), (D, "défaites", C_ROUGE),
                                          (f"{int(M['score_psg'].sum())}–{int(M['score_adv'].sum())}", "buts", TEXTE)]):
        x = (i + 0.5) / 4
        _texte(fig, x, ys, str(val), 28, coul, "bold", ha="center")
        _texte(fig, x, ys - 0.026, lib, 11.5, DISCRET, ha="center")
    filet(0.728)

    # Chiffres d'équipe
    yk = 0.684
    for i, (val, lib) in enumerate([(f"{_nb(km_match.sum(), 0)} km", "distance totale"),
                                    (f"{_nb(km_match.mean())} km", "par match"),
                                    (str(d["joueur"].nunique()), "joueurs utilisés")]):
        x = (i + 0.5) / 3
        _texte(fig, x, yk, val, 24, TEXTE, "semibold", ha="center")
        _texte(fig, x, yk - 0.025, lib, 11.5, DISCRET, ha="center")
    filet(0.638)

    # Distance de l'équipe par match (matchs mesurés uniquement)
    _texte(fig, g, 0.610, "DISTANCE DE L'ÉQUIPE PAR MATCH", 11.5, DISCRET, "semibold")
    Mm = M[M["event_id"].isin(km_match.index)]
    ev_max = None          # plus de mise en avant du match « le plus intense »
    mx = km_match.max() if len(km_match) else 1
    if len(Mm) <= 6:
        # Peu de matchs : une barre par match, avec l'adversaire et le score
        pas = 0.034
        tl = min(0.026, pas * 0.75 * haut / larg)
        for k, (_, m) in enumerate(Mm.iterrows()):
            y = 0.578 - k * pas
            _logo(fig, m["adversaire_id"], g, y - tl * larg / haut / 2, tl)
            _texte(fig, g + tl + 0.014, y, m["adversaire"], 12, TEXTE, "medium", va="center")
            _texte(fig, 0.31, y, f"{int(m['score_psg'])}-{int(m['score_adv'])}", 12, DISCRET, ha="right", va="center")
            kmv = km_match[m["event_id"]]
            w = (0.80 - 0.34) * kmv / mx
            fig.add_artist(plt.Rectangle((0.34, y - pas * 0.26), w, pas * 0.52, lw=0, transform=fig.transFigure,
                                         color=ACCENT if m["event_id"] == ev_max else BARRE))
            _texte(fig, 0.34 + w + 0.012, y, f"{_nb(kmv)} km" + (f"  ·  {_nb(hi_match[m['event_id']])} km > 20 km/h"
                   if m["event_id"] == ev_max else ""), 11.5, ACCENT if m["event_id"] == ev_max else TEXTE, va="center")
        y_note = 0.578 - len(Mm) * pas - 0.004
    else:
        # Plus de 6 matchs : courbe, un point par match, logos des adversaires en abscisse
        n = len(Mm)
        x0, x1 = g + 0.07, 1 - g - 0.01
        ax = fig.add_axes([x0, 0.445, x1 - x0, 0.135])
        ax.set_facecolor(FOND)
        vals = [km_match[e] for e in Mm["event_id"]]
        xs = list(range(n))
        bas, haut_ = min(vals), max(vals)
        marge = (haut_ - bas) * 0.25 or 2
        ax.set_ylim(bas - marge, haut_ + marge)
        ax.set_xlim(-0.6, n - 0.4)
        ax.plot(xs, vals, color=BARRE, lw=2, zorder=2)
        ax.set_ylim(bas - marge, haut_ + marge * 1.2)
        t_et = (9.5 if n <= 12 else 8.5) * ECHELLE_TXT
        for x, e, val in zip(xs, Mm["event_id"], vals):
            rouge = e == ev_max
            ax.scatter([x], [val], s=70 if rouge else 34, color=ACCENT if rouge else TEXTE, zorder=3,
                       edgecolors=FOND, linewidths=1.5)
            ax.annotate(_nb(val), (x, val), xytext=(0, 7), textcoords="offset points", ha="center", va="bottom",
                        fontsize=t_et + (1 if rouge else 0), color=ACCENT if rouge else DISCRET, family=POLICE,
                        fontweight="semibold" if rouge else "regular")
            if rouge:
                ax.annotate(f"+ intense · {_nb(hi_match[e])} km > 20 km/h", (x, val), xytext=(0, 22),
                            textcoords="offset points", ha="center", va="bottom", fontsize=9, color=ACCENT,
                            family=POLICE, fontweight="semibold", annotation_clip=False)
        for s_ in ax.spines.values():
            s_.set_visible(False)
        ax.set_xticks([])
        ax.tick_params(axis="y", colors=DISCRET, labelsize=9 * ECHELLE_TXT, length=0)
        ax.yaxis.set_major_locator(matplotlib.ticker.MaxNLocator(3))
        ticks = [t for t in ax.get_yticks() if bas - marge <= t <= haut_ + marge]
        ax.set_yticks(ticks)
        ax.set_yticklabels([f"{t:.0f}" for t in ticks], family=POLICE)
        ax.grid(axis="y", color=FILET, lw=0.8)
        ax.set_axisbelow(True)
        # logos sous chaque point (jusqu'à 20 matchs ; au-delà, trop serrés)
        if n <= 20:
            fig.canvas.draw()                        # positions réelles des points, en fraction de la figure
            tl = min(0.028, (x1 - x0) / n * 0.7)
            for x, val, (_, m) in zip(xs, vals, Mm.iterrows()):
                xf = fig.transFigure.inverted().transform(ax.transData.transform((x, val)))[0]
                _logo(fig, m["adversaire_id"], xf - tl / 2, 0.405, tl)
        y_note = 0.385
    filet(y_note + 0.004)

    # Mini top 3 par catégorie (2 x 2)
    dd = d[~d["joueur"].isin(sans)]
    m2 = mes[~mes["joueur"].isin(sans)]
    gg = m2.groupby("joueur")
    minutes = dd.groupby("joueur")["minutesPlayed"].sum()
    possible = len(M) * 90
    pct = ((gg["metersCoveredHighSpeedRunningKm"].sum() + gg["metersCoveredSprintingKm"].sum())
           / gg["kilometersCovered"].sum() * 100)[gg["minutesPlayed"].sum() >= possible * min_part]
    cats = [("EXPOSITION", minutes.nlargest(3), lambda x: f"{x:.0f} min ({x / possible * 100:.0f} %)"),
            ("DISTANCE", gg["kilometersCovered"].sum().nlargest(3), lambda x: f"{_nb(x)} km"),
            ("SPRINTS", gg["numberOfSprints"].sum().nlargest(3), lambda x: f"{x:.0f}"),
            ("% > 20 KM/H", pct.nlargest(3), lambda x: f"{_nb(x)} %")]
    y_top = y_note - 0.030
    h_bloc = (y_top - 0.060) / 2
    pas_l = min(0.033, (h_bloc - 0.030) / 3)
    diam = pas_l * 0.78 * haut / larg
    for c, (nom_cat, top, fmt) in enumerate(cats):
        x0 = g if c % 2 == 0 else 0.53
        x1 = 0.47 if c % 2 == 0 else 1 - g
        y0 = y_top - (c // 2) * h_bloc
        _texte(fig, x0, y0, nom_cat, 11, DISCRET, "semibold")
        for k, (joueur, val) in enumerate(top.items()):
            y = y0 - 0.032 - k * pas_l
            premier = k == 0
            coul = ACCENT if premier else TEXTE
            _texte(fig, x0, y, str(k + 1), 12.5, ACCENT if premier else DISCRET, "bold", va="center")
            ph = photo_joueur(joueur)
            if ph:
                _photo_ronde(fig, ph, x0 + 0.035 + diam / 2, y, diam)
            _texte(fig, x0 + 0.045 + diam, y, joueur, 12, coul, "semibold" if premier else "regular", va="center")
            _texte(fig, x1, y, fmt(val), 12, coul, "semibold", ha="right", va="center")

    _texte(fig, g, 0.026, f"Données : Sofascore  ·  matchs du PSG uniquement  ·  % > 20 km/h : au moins "
                          f"{min_part * 100:.0f} % du temps de jeu possible", 10, DISCRET)
    return fig


# ---------------------------------------------------------------------------
# Modèle 6 : bilan d'une trêve internationale (les joueurs du PSG en sélection)
# ---------------------------------------------------------------------------

PAYS_FR = {
    "Morocco": "Maroc", "Norway": "Norvège", "Ireland": "Irlande", "Greece": "Grèce", "Spain": "Espagne",
    "Iceland": "Islande", "Wales": "Pays de Galles", "Finland": "Finlande", "Italy": "Italie",
    "Czechia": "Tchéquie", "England": "Angleterre", "Northern Ireland": "Irlande du Nord", "Georgia": "Géorgie",
    "Denmark": "Danemark", "Uzbekistan": "Ouzbékistan", "Russia": "Russie", "Türkiye": "Turquie",
    "Belgium": "Belgique", "Ecuador": "Équateur", "Bolivia": "Bolivie", "Germany": "Allemagne",
    "Netherlands": "Pays-Bas", "Switzerland": "Suisse", "Croatia": "Croatie", "Brazil": "Brésil",
    "Argentina": "Argentine", "Colombia": "Colombie", "Korea Republic": "Corée du Sud", "South Korea": "Corée du Sud",
    "Japan": "Japon", "Scotland": "Écosse", "Austria": "Autriche", "Poland": "Pologne", "Sweden": "Suède",
    "Serbia": "Serbie", "Hungary": "Hongrie", "Slovenia": "Slovénie", "Slovakia": "Slovaquie",
    "Albania": "Albanie", "Romania": "Roumanie", "Israel": "Israël", "Senegal": "Sénégal",
    "Algeria": "Algérie", "Tunisia": "Tunisie", "Egypt": "Égypte", "Cameroon": "Cameroun", "Mexico": "Mexique",
    "USA": "États-Unis", "United States": "États-Unis", "Chile": "Chili", "Peru": "Pérou", "Kosovo": "Kosovo",
    "Montenegro": "Monténégro", "Bulgaria": "Bulgarie", "Cyprus": "Chypre", "Luxembourg": "Luxembourg",
    "Lithuania": "Lituanie", "Latvia": "Lettonie", "Estonia": "Estonie", "Armenia": "Arménie",
    "Azerbaijan": "Azerbaïdjan", "Kazakhstan": "Kazakhstan", "Belarus": "Biélorussie", "Moldova": "Moldavie",
    "North Macedonia": "Macédoine du Nord", "Bosnia & Herzegovina": "Bosnie-Herzégovine", "Faroe Islands": "Îles Féroé",
    "Ivory Coast": "Côte d'Ivoire", "Côte d'Ivoire": "Côte d'Ivoire", "Ghana": "Ghana", "Mali": "Mali",
    "DR Congo": "RD Congo", "Guinea": "Guinée", "South Africa": "Afrique du Sud", "Saudi Arabia": "Arabie saoudite",
    "Qatar": "Qatar", "Australia": "Australie", "New Zealand": "Nouvelle-Zélande", "Jamaica": "Jamaïque",
}


def pays_fr(nom):
    """Nom d'équipe nationale en français (« Spain U19 » -> « Espagne U19 »)."""
    nom = str(nom)
    for suffixe in (" U23", " U21", " U20", " U19", " U18", " U17"):
        if nom.endswith(suffixe):
            return PAYS_FR.get(nom[:-len(suffixe)], nom[:-len(suffixe)]) + suffixe
    return PAYS_FR.get(nom, nom)


def treves(cal, mini=10, maxi=40):
    """Trêves de la saison : coupures de mini à maxi jours entre deux matchs officiels du PSG."""
    fini = cal["termine"] if "termine" in cal.columns else (cal["statut"] == "finished")
    off = cal[~cal["competition"].astype(str).str.contains("Friendly", case=False)].sort_values("date")
    res = []
    lignes = list(off.iterrows())
    for (_, a), (_, b) in zip(lignes, lignes[1:]):
        ecart = (b["date"].normalize() - a["date"].normalize()).days
        if mini <= ecart <= maxi and fini.loc[a.name]:
            res.append({"debut": a["date"].normalize() + pd.Timedelta(days=1),
                        "fin": b["date"].normalize() - pd.Timedelta(days=1), "avant": a, "apres": b})
    return res


def matchs_treve(base, treve, marge=45):
    """
    Matchs de sélection joués pendant la trêve par les joueurs qui étaient AU PSG à ce moment-là
    (un match avec le PSG dans les marge jours avant ou après). Renvoie (matchs de la trêve, tous les matchs hors PSG).
    """
    debut, fin = treve["debut"], treve["fin"]
    est_psg = lambda s: s.astype(str).str.contains("Paris Saint-Germain")
    psg = est_psg(base["domicile"]) | est_psg(base["exterieur"])
    hors = base[~psg]
    t = hors[(hors["date"] >= debut) & (hors["date"] < fin + pd.Timedelta(days=1))].sort_values("date")
    autour = base[psg & (base["date"] >= debut - pd.Timedelta(days=marge))
                  & (base["date"] <= fin + pd.Timedelta(days=marge))]
    return t[t["joueur"].isin(autour["joueur"])], hors


def bilan_treve(base, treve, titre=None, calendrier=None, format_nom="Instagram (1080 × 1350)"):
    """
    treve : un élément de treves(cal). Une ligne par joueur de l'effectif appelé en sélection.
    calendrier : fonction (event_id connu, sélection, début, fin) -> matchs de cette sélection sur la période
    (outils_rapport.matchs_selection) ; sans elle, on ne voit que les matchs où un Parisien était sur la feuille.
    """
    from matplotlib.patches import FancyBboxPatch
    debut, fin = treve["debut"], treve["fin"]
    t, hors = matchs_treve(base, treve)

    # Sélection de chaque joueur : l'équipe qu'on retrouve dans tous ses matchs hors PSG
    def nation(joueur):
        # l'équipe présente dans tous ses matchs de la trêve ; si un seul match, celle qu'on retrouve
        # le plus souvent dans ses matchs internationaux (hors matchs de club)
        h = t[t["joueur"] == joueur]
        communes = None
        for _, l in h.iterrows():
            eq = {l["domicile"], l["exterieur"]}
            communes = eq if communes is None else communes & eq
        if communes and len(communes) == 1:
            return communes.pop()
        inter = hors[(hors["joueur"] == joueur) & hors["competition"].astype(str).str.contains(
            "Nations League|Qualification|International|U1\\d|U2\\d|Euro|World Cup|Africa Cup|Copa Am", case=False)]
        cand = pd.concat([inter["domicile"], inter["exterieur"]])
        if communes:
            cand = cand[cand.isin(communes)]
        return cand.mode().iloc[0] if len(cand) else (communes.pop() if communes else "")
    joueurs = t["joueur"].unique().tolist()
    nations = {j: nation(j) for j in joueurs}
    tot = t.groupby("joueur")["minutesPlayed"].sum().reindex(joueurs).fillna(0)
    ordre = tot.sort_values(ascending=False).index

    larg, haut = FORMATS[format_nom]
    fig = plt.figure(figsize=(larg, haut), dpi=100, facecolor=FOND)
    g = 0.06
    mois = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
            "octobre", "novembre", "décembre"]
    titre = titre or f"Trêve de {mois[debut.month - 1]}"
    a = treve["apres"]
    retour = ("PSG – " + str(a["adversaire"])) if a["domicile"] else (str(a["adversaire"]) + " – PSG")
    _texte(fig, g, 0.945, "TRÊVE INTERNATIONALE", 13, ACCENT, "semibold")
    _texte(fig, g, 0.890, titre, 38, TEXTE, "bold")
    _texte(fig, g, 0.858, f"Du {debut:%d/%m} au {fin:%d/%m/%Y}  ·  {len(joueurs)} joueurs en sélection  ·  "
                          f"retour : {retour}", 13, DISCRET)
    _logo(fig, PSG_ID, 0.94 - 0.10, 0.850, 0.10)
    fig.add_artist(plt.Line2D([g, 1 - g], [0.822] * 2, color=FILET, lw=1, transform=fig.transFigure))

    cal_sel = {}
    if calendrier is not None:
        for nat in set(nations.values()):
            connu = t[(t["domicile"] == nat) | (t["exterieur"] == nat)]["event_id"].iloc[0]
            res = calendrier(connu, nat, debut, fin)
            if res:
                cal_sel[nat] = pd.DataFrame(res)

    def matchs_selection(j):
        """Tous les matchs de sa sélection pendant la trêve, y compris ceux où il n'était pas sur la feuille."""
        mj_ = t[t["joueur"] == j]
        s_ = t[(t["domicile"] == nations[j]) | (t["exterieur"] == nations[j])]
        morceaux = [s_, mj_]
        if nations[j] in cal_sel:
            morceaux.append(cal_sel[nations[j]].assign(minutesPlayed=0.0))
        return pd.concat(morceaux).drop_duplicates("event_id").sort_values("date")
    sels = {j: matchs_selection(j) for j in joueurs}
    n_max = max([len(x) for x in sels.values()] + [1])
    x_m0 = 0.335
    pas_m = min(0.140, (0.775 - x_m0) / n_max)
    larg_barre = pas_m * 0.55
    x_expo, x_km = 0.865, 0.945
    y_ent = 0.792
    _texte(fig, x_m0, y_ent, "matchs", 10.5, DISCRET, va="center")
    _texte(fig, x_expo, y_ent, "exposition", 10.5, DISCRET, ha="right", va="center")
    _texte(fig, x_km, y_ent, "retour", 10.5, DISCRET, ha="right", va="center")

    y_haut, y_bas = 0.748, 0.100
    pas = min((y_haut - y_bas) / max(len(ordre), 1), 0.052)
    diam = min(pas * 0.72 * haut / larg, 0.042)
    serre = pas < 0.042                       # beaucoup de joueurs : écriture un peu plus petite
    t_nom, t_pays, t_adv = (11.5, 9, 8.5) if serre else (12.5, 10, 9.5)
    dy = pas * 0.22
    for i, j in enumerate(ordre):
        y = y_haut - i * pas
        if i % 2 == 0:
            fig.add_artist(plt.Rectangle((g - 0.01, y - pas / 2), 1 - 2 * g + 0.02, pas, color="#1A2029",
                                         lw=0, transform=fig.transFigure, zorder=0))
        ph = photo_joueur(j)
        if ph:
            _photo_ronde(fig, ph, g + diam / 2, y, diam)
        xn = g + diam + 0.016
        _texte(fig, xn, y + dy * 0.8, j, t_nom, TEXTE, "medium", va="center")
        _texte(fig, xn, y - dy, pays_fr(nations[j]), t_pays, DISCRET, va="center")
        mj = t[t["joueur"] == j]
        # tous les matchs de sa sélection pendant la trêve (même ceux où il n'était pas sur la feuille)
        sel = sels[j]
        partiel = False
        for k, (_, ls) in enumerate(sel.iterrows()):
            x0 = x_m0 + k * pas_m
            adv = ls["exterieur"] if ls["domicile"] == nations[j] else ls["domicile"]
            _texte(fig, x0, y + dy * 0.8, pays_fr(adv), t_adv, DISCRET, va="center")
            lj = mj[mj["event_id"] == ls["event_id"]]
            l = lj.iloc[0] if len(lj) else ls
            mn = float(l["minutesPlayed"]) if len(lj) and pd.notna(l["minutesPlayed"]) else 0
            mesure = pd.notna(l["kilometersCovered"])
            hb = 0.009
            fig.add_artist(FancyBboxPatch((x0, y - dy - hb / 2), larg_barre, hb,
                                          boxstyle="round,pad=0,rounding_size=0.003", fc=FILET, ec="none",
                                          transform=fig.transFigure, mutation_aspect=larg / haut))
            if mn > 0:
                fig.add_artist(FancyBboxPatch((x0, y - dy - hb / 2), larg_barre * min(mn, 90) / 90, hb,
                                              boxstyle="round,pad=0,rounding_size=0.003",
                                              fc=TEXTE, ec="none",
                                              transform=fig.transFigure, mutation_aspect=larg / haut))
                partiel |= not mesure
            _texte(fig, x0 + larg_barre + 0.007, y - dy, f"{mn:.0f}'" if mn else "–", t_adv,
                   TEXTE if mn else DISCRET, va="center")
        mins = mj["minutesPlayed"].fillna(0).sum()
        # minutes, et en dessous la part des minutes possibles
        _texte(fig, x_expo, y + dy * 0.8, f"{mins:.0f} min", t_nom, TEXTE, "semibold", ha="right", va="center")
        _texte(fig, x_expo, y - dy, f"{mins / (len(mj) * 90) * 100:.0f} %", t_pays, DISCRET, ha="right", va="center")
        # retour au club : le lendemain du dernier match de SA SÉLECTION pendant la trêve (même s'il n'était
        # pas sur la feuille de ce match), d'après tous les matchs de cette sélection présents dans la base
        dernier = sel["date"].max()
        retour_j = dernier.normalize() + pd.Timedelta(days=1)
        jours_avant = (a["date"].normalize() - retour_j).days
        _texte(fig, x_km, y + dy * 0.8, f"{retour_j:%d/%m}", t_nom, TEXTE, "semibold", ha="right", va="center")
        _texte(fig, x_km, y - dy, f"J-{jours_avant}", t_pays, DISCRET, ha="right", va="center")

    _texte(fig, g, 0.050, "Exposition : part des minutes possibles sur les matchs où il était dans le groupe  ·  "
                          "– : pas sur la feuille de match", 10, DISCRET)
    _texte(fig, g, 0.026, "Retour : lendemain du dernier match de sa sélection  ·  J- : jours avant la reprise  ·  "
                          "Données : Sofascore", 10, DISCRET)
    return fig


# ---------------------------------------------------------------------------
# Modèle 7 : duel de deux joueurs sur un match
# ---------------------------------------------------------------------------

def _ref_duel(base, nom, m, coefs, mins):
    """Valeurs du joueur sur le match + ses fourchettes habituelles (Q1–Q3) ramenées à son temps de jeu."""
    import outils_rapport as r
    hj = base[base["joueur"] == nom].copy()
    if "physique_estime" not in hj.columns:
        hj["physique_estime"] = False
    hj["physique_estime"] = hj["physique_estime"].astype(bool)
    ref = r.matchs_reference(hj[(hj["date"] < m["date"].normalize()) & (hj["minutesPlayed"] >= 20)
                                & hj["kilometersCovered"].notna() & ~hj["physique_estime"]],
                             m["date"], REF_MATCHS, REF_MINI)
    if len(ref) < REF_MINI or mins == 0:
        return {}
    f_km = r.facteur_temps_de_jeu(mins, coefs["km"])
    f_sp = r.facteur_temps_de_jeu(mins, coefs["sprints"])
    k90 = ref["kilometersCovered"] / ref["minutesPlayed"] * 90 / r.facteur_temps_de_jeu(ref["minutesPlayed"], coefs["km"])
    s90 = ref["numberOfSprints"] / ref["minutesPlayed"] * 90 / r.facteur_temps_de_jeu(ref["minutesPlayed"], coefs["sprints"])
    hi = (ref["metersCoveredHighSpeedRunningKm"] + ref["metersCoveredSprintingKm"]) / ref["kilometersCovered"] * 100
    q = lambda x: (x.quantile(0.25), x.quantile(0.75))
    return {"km": q(k90 * mins / 90 * f_km), "hi": q(hi), "sprints": q(s90 * mins / 90 * f_sp)}


def duel_match(base, cal, nom_a, nom_b, event_id, postes=None, coefs=None, sans_couleur=(),
               format_nom="Instagram (1080 × 1350)"):
    """
    Deux joueurs face à face sur un match : barres en miroir depuis le centre, colorées selon les standards
    de CHAQUE joueur (vert sous son Q1, jaune entre Q1 et Q3, rouge au-dessus), avec sa fourchette dessous.
    postes : {nom: libellé du poste principal}.
    """
    import outils_rapport as r
    if coefs is None:
        coefs = r.coefs_temps_de_jeu(base)
    postes = postes or {}
    m = cal[cal["event_id"] == event_id].iloc[0]
    larg, haut = FORMATS[format_nom]
    fig = plt.figure(figsize=(larg, haut), dpi=100, facecolor=FOND)
    g = 0.06

    # ---- En-tête : DUEL + le match ----
    _texte(fig, 0.5, 0.950, "DUEL", 13, ACCENT, "semibold", ha="center")
    dom, ext = (PSG_ID, m["adversaire_id"]) if m["domicile"] else (m["adversaire_id"], PSG_ID)
    s_dom, s_ext = (m["score_psg"], m["score_adv"]) if m["domicile"] else (m["score_adv"], m["score_psg"])
    tl = 0.055
    hl = tl * larg / haut
    yl = 0.875
    score = f"{int(s_dom)} – {int(s_ext)}"
    w_sc = _largeur(fig, score, 26, "bold")
    _logo(fig, dom, 0.5 - w_sc / 2 - 0.02 - tl, yl, tl)
    _logo(fig, ext, 0.5 + w_sc / 2 + 0.02, yl, tl)
    _texte(fig, 0.5, yl + hl / 2, score, 26, TEXTE, "bold", ha="center", va="center")
    _texte(fig, 0.5, yl - 0.022, f"{m['date']:%d/%m/%Y}  ·  {m['competition']}", 12, DISCRET, ha="center")

    # ---- Les deux joueurs : bustes posés sur un trait, noms dessous ----
    y_trait = 0.600
    for nom, cote in [(nom_a, "g"), (nom_b, "d")]:
        ph = photo_joueur(nom)
        if ph:
            if cote == "g":
                im = buste(ph)
                l_, h_ = im.size
                hh = 0.19
                ww = hh * (l_ / h_) * (fig.bbox.height / fig.bbox.width)
                ax = fig.add_axes([0.27 - ww / 2, y_trait, ww, hh])
                ax.imshow(np.asarray(im)); ax.axis("off")
            else:
                im = buste(ph)
                l_, h_ = im.size
                hh = 0.19
                ww = hh * (l_ / h_) * (fig.bbox.height / fig.bbox.width)
                ax = fig.add_axes([0.73 - ww / 2, y_trait, ww, hh])
                ax.imshow(np.asarray(im)); ax.axis("off")
        xc = 0.27 if cote == "g" else 0.73
        _texte(fig, xc, y_trait - 0.032, nom, 19, TEXTE, "bold", ha="center")
        if postes.get(nom):
            _texte(fig, xc, y_trait - 0.058, postes[nom], 12, DISCRET, ha="center")
    fig.add_artist(plt.Line2D([g, 1 - g], [y_trait] * 2, color=FILET, lw=1, transform=fig.transFigure))
    _texte(fig, 0.5, y_trait + 0.075, "VS", 22, ACCENT, "bold", ha="center", va="center")

    # ---- Les lignes de comparaison ----
    def ligne(nom):
        l = base[(base["joueur"] == nom) & (base["event_id"] == event_id)]
        return l.iloc[0] if len(l) else None
    la, lb = ligne(nom_a), ligne(nom_b)
    mins = [float(l["minutesPlayed"]) if l is not None and pd.notna(l["minutesPlayed"]) else 0 for l in (la, lb)]
    refs = [{} if nom in sans_couleur else _ref_duel(base, nom, m, coefs, mn)
            for nom, mn in zip((nom_a, nom_b), mins)]

    def val(l, cle):
        if l is None or pd.isna(l["kilometersCovered"]):
            return None
        if cle == "km":
            return float(l["kilometersCovered"])
        if cle == "hi":
            return float((l["metersCoveredHighSpeedRunningKm"] + l["metersCoveredSprintingKm"]) / l["kilometersCovered"] * 100)
        return float(l["numberOfSprints"])

    lignes = [("TEMPS DE JEU", None, lambda x: f"{x:.0f}'", lambda x: f"{x:.0f}"),
              ("DISTANCE", "km", lambda x: f"{_nb(x, 2)} km", lambda x: _nb(x)),
              ("% AU-DESSUS DE 20 KM/H", "hi", lambda x: f"{_nb(x)} %", lambda x: _nb(x)),
              ("SPRINTS", "sprints", lambda x: f"{x:.0f}", lambda x: f"{x:.0f}")]
    y0, pas = 0.455, 0.092
    demi = 0.36                                  # longueur max d'une barre depuis le centre
    for i, (titre, cle, fmt, fmt_q) in enumerate(lignes):
        y = y0 - i * pas
        _texte(fig, 0.5, y + 0.030, titre, 11, DISCRET, "semibold", ha="center")
        vals = mins if cle is None else [val(la, cle), val(lb, cle)]
        mx = max([v_ for v_ in vals if v_ is not None] + [1e-9])
        if cle is None:
            mx = max(mx, 90)
        for k, v_ in enumerate(vals):
            sens = -1 if k == 0 else 1
            x_c = 0.5 + sens * 0.012
            if v_ is None:
                _texte(fig, x_c + sens * 0.02, y, "non mesuré", 11, DISCRET, ha="right" if k == 0 else "left",
                       va="center")
                continue
            q = refs[k].get(cle) if cle else None
            coul = BARRE if q is None else (C_VERT if v_ < q[0] else (C_ROUGE if v_ > q[1] else C_JAUNE))
            w = demi * v_ / mx
            x_bar = x_c - w if k == 0 else x_c
            fig.add_artist(plt.Rectangle((x_bar, y - 0.012), w, 0.024, color=coul, lw=0, transform=fig.transFigure))
            x_txt = x_c + sens * (w + 0.012)
            _texte(fig, x_txt, y, fmt(v_), 17, TEXTE, "semibold", ha="right" if k == 0 else "left", va="center")
            if q is not None:
                _texte(fig, x_c + sens * 0.004, y - 0.030, f"habituel {fmt_q(q[0])} – {fmt_q(q[1])}", 10, DISCRET,
                       ha="right" if k == 0 else "left", va="center")

    # ---- Pied de page ----
    x = g
    for coul, lib in [(C_VERT, "sous ses standards"), (C_JAUNE, "dans ses standards"), (C_ROUGE, "au-dessus")]:
        fig.add_artist(plt.Rectangle((x, 0.054), 0.014, 0.010, color=coul, transform=fig.transFigure))
        _texte(fig, x + 0.022, 0.054, lib, 11, DISCRET)
        x += 0.022 + _largeur(fig, lib, 11) + 0.035
    _texte(fig, g, 0.026, "Données : Sofascore  ·  chaque joueur est comparé à ses propres matchs de la saison "
                          "(1er–3e quartile)", 10, DISCRET)
    return fig


def _duel_bustes(fig, nom_a, nom_b, postes, y_trait=0.600):
    """Les deux bustes posés sur un trait, « VS » au centre, noms et postes dessous."""
    for nom, xc in [(nom_a, 0.27), (nom_b, 0.73)]:
        ph = photo_joueur(nom)
        if ph:
            im = buste(ph)
            l_, h_ = im.size
            hh = 0.19
            ww = hh * (l_ / h_) * (fig.bbox.height / fig.bbox.width)
            ax = fig.add_axes([xc - ww / 2, y_trait, ww, hh])
            ax.imshow(np.asarray(im))
            ax.axis("off")
        _texte(fig, xc, y_trait - 0.032, nom, 19, TEXTE, "bold", ha="center")
        if postes.get(nom):
            _texte(fig, xc, y_trait - 0.058, postes[nom], 12, DISCRET, ha="center")
    fig.add_artist(plt.Line2D([0.06, 0.94], [y_trait] * 2, color=FILET, lw=1, transform=fig.transFigure))
    _texte(fig, 0.5, y_trait + 0.075, "VS", 22, ACCENT, "bold", ha="center", va="center")


def duel_saison(base, cal, nom_a, nom_b, postes=None, aujourd_hui=None, titre=None,
                format_nom="Instagram (1080 × 1350)"):
    """
    Deux joueurs face à face sur la saison (club + sélection, comme la fiche joueur) : cumuls en miroir,
    la barre du meilleur de chaque ligne en rouge.
    """
    postes = postes or {}
    aujourd_hui = pd.Timestamp(aujourd_hui or pd.Timestamp.today()).normalize()
    debut = _debut_saison(aujourd_hui)
    fin = aujourd_hui + pd.Timedelta(days=1)
    fini = cal["termine"] if "termine" in cal.columns else (cal["statut"] == "finished")
    passes = cal[fini & (cal["date"] >= debut) & (cal["date"] < fin)
                 & ~cal["competition"].astype(str).str.contains("Friendly", case=False)]
    larg, haut = FORMATS[format_nom]
    fig = plt.figure(figsize=(larg, haut), dpi=100, facecolor=FOND)
    g = 0.06

    _texte(fig, 0.5, 0.950, "DUEL", 13, ACCENT, "semibold", ha="center")
    _texte(fig, 0.5, 0.895, titre or f"Saison {debut.year}-{str(debut.year + 1)[-2:]}", 34, TEXTE, "bold",
           ha="center")
    _texte(fig, 0.5, 0.862, f"Jusqu'au {aujourd_hui:%d/%m/%Y}  ·  toutes compétitions, club et sélection",
           12, DISCRET, ha="center")
    _duel_bustes(fig, nom_a, nom_b, postes)

    def stats(nom):
        h = base[(base["joueur"] == nom) & (base["date"] >= debut) & (base["date"] < fin)].copy()
        h = h[~h["competition"].astype(str).str.contains("Friendly", case=False)]
        if "physique_estime" not in h.columns:
            h["physique_estime"] = False
        joues = h[h["minutesPlayed"] > 0]
        mes = joues[joues["kilometersCovered"].notna() & ~joues["physique_estime"].astype(bool)]
        possible = (len(passes) + int((~h["match_psg"].astype(bool)).sum())) * 90
        mn = joues["minutesPlayed"].sum()
        km = mes["kilometersCovered"].sum()
        return {"matchs": len(joues), "minutes": mn, "pct": mn / possible * 100 if possible else 0,
                "km": km if len(mes) else None,
                "hi": ((mes["metersCoveredHighSpeedRunningKm"] + mes["metersCoveredSprintingKm"]).sum() / km * 100)
                      if km else None,
                "sprints": mes["numberOfSprints"].sum() if len(mes) else None,
                "n_mes": len(mes)}
    sa, sb = stats(nom_a), stats(nom_b)

    lignes = [("MATCHS DISPUTÉS", "matchs", lambda s: f"{s['matchs']}"),
              ("EXPOSITION", "minutes", lambda s: f"{s['minutes']:.0f} min ({s['pct']:.0f} %)"),
              ("DISTANCE TOTALE", "km", lambda s: f"{_nb(s['km'])} km"),
              ("% AU-DESSUS DE 20 KM/H", "hi", lambda s: f"{_nb(s['hi'])} %"),
              ("SPRINTS", "sprints", lambda s: f"{s['sprints']:.0f}")]
    y0, pas = 0.465, 0.080
    demi = 0.30
    for i, (titre_l, cle, fmt) in enumerate(lignes):
        y = y0 - i * pas
        _texte(fig, 0.5, y + 0.027, titre_l, 11, DISCRET, "semibold", ha="center")
        vals = [sa[cle], sb[cle]]
        ok = [x for x in vals if x is not None]
        mx = max(ok + [1e-9])
        meilleur = max(range(2), key=lambda k: -1 if vals[k] is None else vals[k]) if len(ok) == 2 and vals[0] != vals[1] else None
        for k, (s_, v_) in enumerate(zip((sa, sb), vals)):
            sens = -1 if k == 0 else 1
            x_c = 0.5 + sens * 0.012
            if v_ is None:
                _texte(fig, x_c + sens * 0.02, y, "non mesuré", 11, DISCRET, ha="right" if k == 0 else "left", va="center")
                continue
            w = demi * v_ / mx
            fig.add_artist(plt.Rectangle((x_c - w if k == 0 else x_c, y - 0.011), w, 0.022, lw=0,
                                         color=ACCENT if k == meilleur else BARRE, transform=fig.transFigure))
            _texte(fig, x_c + sens * (w + 0.012), y, fmt(s_), 15, ACCENT if k == meilleur else TEXTE, "semibold",
                   ha="right" if k == 0 else "left", va="center")

    _texte(fig, g, 0.050, f"Distance, % et sprints : matchs mesurés uniquement ({sa['n_mes']} pour {nom_a}, "
                          f"{sb['n_mes']} pour {nom_b})  ·  en rouge : le meilleur des deux", 10, DISCRET)
    _texte(fig, g, 0.026, "Données : Sofascore  ·  amicaux exclus", 10, DISCRET)
    return fig


def duel(base, cal, nom_a, nom_b, event_id, postes=None, coefs=None, aujourd_hui=None, sans_couleur=(),
         format_nom="Instagram (1080 × 1350)"):
    """
    Duel complet sur un seul visuel : la saison (matchs du PSG uniquement, le meilleur en rouge),
    puis un match choisi (couleurs selon les standards de chaque joueur, fourchette habituelle dessous).
    """
    import outils_rapport as r
    if coefs is None:
        coefs = r.coefs_temps_de_jeu(base)
    postes = postes or {}
    aujourd_hui = pd.Timestamp(aujourd_hui or pd.Timestamp.today()).normalize()
    debut, fin = _debut_saison(aujourd_hui), aujourd_hui + pd.Timedelta(days=1)
    fini = cal["termine"] if "termine" in cal.columns else (cal["statut"] == "finished")
    passes = cal[fini & (cal["date"] >= debut) & (cal["date"] < fin)
                 & ~cal["competition"].astype(str).str.contains("Friendly", case=False)]
    m = cal[cal["event_id"] == event_id].iloc[0]
    larg, haut = FORMATS[format_nom]
    fig = plt.figure(figsize=(larg, haut), dpi=100, facecolor=FOND)
    g = 0.06

    # ---- En-tête et bustes ----
    _texte(fig, 0.5, 0.955, "DUEL", 13, ACCENT, "semibold", ha="center")
    y_trait = 0.780
    for nom, xc in [(nom_a, 0.27), (nom_b, 0.73)]:
        ph = photo_joueur(nom)
        if ph:
            im = buste(ph)
            l_, h_ = im.size
            hh = 0.145
            ww = hh * (l_ / h_) * (fig.bbox.height / fig.bbox.width)
            ax = fig.add_axes([xc - ww / 2, y_trait, ww, hh])
            ax.imshow(np.asarray(im))
            ax.axis("off")
        _texte(fig, xc, y_trait - 0.030, nom, 18, TEXTE, "bold", ha="center")
        if postes.get(nom):
            _texte(fig, xc, y_trait - 0.054, postes[nom], 11.5, DISCRET, ha="center")
    fig.add_artist(plt.Line2D([g, 1 - g], [y_trait] * 2, color=FILET, lw=1, transform=fig.transFigure))
    _texte(fig, 0.5, y_trait + 0.060, "VS", 22, ACCENT, "bold", ha="center", va="center")

    def barres(y, titre, vals, textes, couleurs, sous=None, h=0.019, demi=0.31, taille=14):
        _texte(fig, 0.5, y + 0.024, titre, 10.5, DISCRET, "semibold", ha="center")
        ok = [x for x in vals if x is not None]
        mx = max(ok + [1e-9])
        for k, v_ in enumerate(vals):
            sens = -1 if k == 0 else 1
            x_c = 0.5 + sens * 0.012
            cote = "right" if k == 0 else "left"
            if v_ is None:
                _texte(fig, x_c + sens * 0.02, y, "non mesuré", 10.5, DISCRET, ha=cote, va="center")
                continue
            w = demi * v_ / mx
            fig.add_artist(plt.Rectangle((x_c - w if k == 0 else x_c, y - h / 2), w, h, lw=0,
                                         color=couleurs[k], transform=fig.transFigure))
            _texte(fig, x_c + sens * (w + 0.012), y, textes[k], taille, TEXTE,
                   "bold" if couleurs[k] == CLAIR else "semibold", ha=cote, va="center")
            if sous and sous[k]:
                _texte(fig, x_c + sens * 0.004, y - 0.024, sous[k], 9.5, DISCRET, ha=cote, va="center")

    # ---- Saison (matchs du PSG) ----
    _texte(fig, g, 0.688, f"SAISON {debut.year}-{str(debut.year + 1)[-2:]}", 12, TEXTE, "bold")
    _texte(fig, g + _largeur(fig, f"SAISON {debut.year}-{str(debut.year + 1)[-2:]}", 12, "bold") + 0.012, 0.688,
           f"matchs du PSG  ·  jusqu'au {aujourd_hui:%d/%m}", 11, DISCRET)

    def stats(nom):
        h = base[(base["joueur"] == nom) & base["event_id"].isin(passes["event_id"]) & base["match_psg"]].copy()
        if "physique_estime" not in h.columns:
            h["physique_estime"] = False
        joues = h[h["minutesPlayed"] > 0]
        mes = joues[joues["kilometersCovered"].notna() & ~joues["physique_estime"].astype(bool)]
        mn = joues["minutesPlayed"].sum()
        km = mes["kilometersCovered"].sum()
        return {"matchs": len(joues), "minutes": mn, "pct": mn / (len(passes) * 90) * 100 if len(passes) else 0,
                "km": km if len(mes) else None, "n_mes": len(mes),
                "hi": ((mes["metersCoveredHighSpeedRunningKm"] + mes["metersCoveredSprintingKm"]).sum() / km * 100)
                      if km else None,
                "sprints": mes["numberOfSprints"].sum() if len(mes) else None}
    sa, sb = stats(nom_a), stats(nom_b)
    lignes_s = [("MATCHS DISPUTÉS", "matchs", lambda s: f"{s['matchs']}"),
                ("EXPOSITION", "minutes", lambda s: f"{s['minutes']:.0f} min ({s['pct']:.0f} %)"),
                ("DISTANCE TOTALE", "km", lambda s: f"{_nb(s['km'])} km"),
                ("% AU-DESSUS DE 20 KM/H", "hi", lambda s: f"{_nb(s['hi'])} %"),
                ("SPRINTS", "sprints", lambda s: f"{s['sprints']:.0f}")]
    for i, (titre, cle, fmt) in enumerate(lignes_s):
        vals = [sa[cle], sb[cle]]
        meilleur = (0 if vals[0] > vals[1] else 1) if None not in vals and vals[0] != vals[1] else None
        barres(0.640 - i * 0.050, titre, vals, [fmt(sa), fmt(sb)],
               [CLAIR if k == meilleur else BARRE for k in range(2)])

    # ---- Match choisi ----
    y_m = 0.372
    fig.add_artist(plt.Line2D([g, 1 - g], [y_m + 0.040] * 2, color=FILET, lw=1, transform=fig.transFigure))
    dom, ext = (PSG_ID, m["adversaire_id"]) if m["domicile"] else (m["adversaire_id"], PSG_ID)
    s_dom, s_ext = (m["score_psg"], m["score_adv"]) if m["domicile"] else (m["score_adv"], m["score_psg"])
    tl = 0.030
    hl = tl * larg / haut
    _texte(fig, g, y_m, "MATCH", 12, TEXTE, "bold", va="center")
    x = g + _largeur(fig, "MATCH", 12, "bold") + 0.015
    _logo(fig, dom, x, y_m - hl / 2, tl)
    x += tl + 0.010
    sc = f"{int(s_dom)} – {int(s_ext)}"
    _texte(fig, x, y_m, sc, 13, TEXTE, "bold", va="center")
    x += _largeur(fig, sc, 13, "bold") + 0.010
    _logo(fig, ext, x, y_m - hl / 2, tl)
    x += tl + 0.015
    _texte(fig, x, y_m, f"{m['date']:%d/%m/%Y}  ·  {m['competition']}", 11, DISCRET, va="center")

    def ligne(nom):
        l = base[(base["joueur"] == nom) & (base["event_id"] == event_id)]
        return l.iloc[0] if len(l) else None
    la, lb = ligne(nom_a), ligne(nom_b)
    mins = [float(l["minutesPlayed"]) if l is not None and pd.notna(l["minutesPlayed"]) else 0 for l in (la, lb)]
    refs = [{} if nom in sans_couleur else _ref_duel(base, nom, m, coefs, mn) for nom, mn in zip((nom_a, nom_b), mins)]

    def val(l, cle):
        if l is None or pd.isna(l["kilometersCovered"]) or not float(l["minutesPlayed"] or 0):
            return None
        if cle == "km":
            return float(l["kilometersCovered"])
        if cle == "hi":
            return float((l["metersCoveredHighSpeedRunningKm"] + l["metersCoveredSprintingKm"]) / l["kilometersCovered"] * 100)
        return float(l["numberOfSprints"])
    lignes_m = [("TEMPS DE JEU", None, lambda x: f"{x:.0f}'", None),
                ("DISTANCE", "km", lambda x: f"{_nb(x, 2)} km", lambda x: _nb(x)),
                ("% AU-DESSUS DE 20 KM/H", "hi", lambda x: f"{_nb(x)} %", lambda x: _nb(x)),
                ("SPRINTS", "sprints", lambda x: f"{x:.0f}", lambda x: f"{x:.0f}")]
    for i, (titre, cle, fmt, fmt_q) in enumerate(lignes_m):
        y = 0.318 - i * 0.068
        vals = mins if cle is None else [val(la, cle), val(lb, cle)]
        couleurs, sous = [], []
        for k, v_ in enumerate(vals):
            q = refs[k].get(cle) if cle else None
            couleurs.append(BARRE if q is None or v_ is None else
                            (C_VERT if v_ < q[0] else (C_ROUGE if v_ > q[1] else C_JAUNE)))
            sous.append(f"habituel {fmt_q(q[0])} – {fmt_q(q[1])}" if q is not None and v_ is not None else None)
        barres(y, titre, vals, [fmt(x) if x is not None else "" for x in vals], couleurs, sous)

    # ---- Pied de page ----
    x = g
    for coul, lib in [(CLAIR, "saison : le meilleur des deux"), (C_VERT, "match : sous ses standards"),
                      (C_JAUNE, "dans ses standards"), (C_ROUGE, "au-dessus")]:
        fig.add_artist(plt.Rectangle((x, 0.050), 0.014, 0.010, color=coul, transform=fig.transFigure))
        _texte(fig, x + 0.022, 0.050, lib, 10, DISCRET)
        x += 0.022 + _largeur(fig, lib, 10) + 0.028
    _texte(fig, g, 0.024, f"Données : Sofascore  ·  distance, % et sprints de la saison : matchs mesurés "
                          f"({sa['n_mes']} et {sb['n_mes']})", 10, DISCRET)
    return fig


# ---------------------------------------------------------------------------
# Duel réglable : chaque côté = un joueur + un périmètre (dates, compétitions)
# ---------------------------------------------------------------------------

def stats_perimetre(base, cal, joueur, debut, fin, competitions=None):
    """
    Cumuls d'un joueur sur les matchs du PSG terminés entre debut et fin (inclus), éventuellement limités
    à certaines compétitions (liste de noms, ex. ["UEFA Champions League"]). Amicaux exclus.
    """
    debut, fin = pd.Timestamp(debut).normalize(), pd.Timestamp(fin).normalize() + pd.Timedelta(days=1)
    fini = cal["termine"] if "termine" in cal.columns else (cal["statut"] == "finished")
    M = cal[fini & (cal["date"] >= debut) & (cal["date"] < fin)
            & ~cal["competition"].astype(str).str.contains("Friendly", case=False)]
    if competitions:
        M = M[M["competition"].isin(competitions)]
    h = base[(base["joueur"] == joueur) & base["event_id"].isin(M["event_id"]) & base["match_psg"]].copy()
    if "physique_estime" not in h.columns:
        h["physique_estime"] = False
    joues = h[h["minutesPlayed"] > 0]
    mes = joues[joues["kilometersCovered"].notna() & ~joues["physique_estime"].astype(bool)]
    mn, km = joues["minutesPlayed"].sum(), mes["kilometersCovered"].sum()
    return {"matchs": len(joues), "minutes": mn, "pct": mn / (len(M) * 90) * 100 if len(M) else 0,
            "km": km if len(mes) else None,
            "km90": km / mes["minutesPlayed"].sum() * 90 if len(mes) else None,
            "sp90": mes["numberOfSprints"].sum() / mes["minutesPlayed"].sum() * 90 if len(mes) else None,
            "hi": ((mes["metersCoveredHighSpeedRunningKm"] + mes["metersCoveredSprintingKm"]).sum() / km * 100)
                  if km else None,
            "sprints": mes["numberOfSprints"].sum() if len(mes) else None,
            "n_mes": len(mes), "n_possible": len(M)}


def _couleurs_barres(vals):
    """Barres : rouge = le plus physique, vert = le moins physique, gris si égalité ou valeur seule."""
    ok = [round(x, 6) for x in vals if x is not None]
    if len(ok) < 2 or len(set(ok)) == 1:
        return [BARRE] * len(vals)
    mx, mn = max(ok), min(ok)
    return [BARRE if x is None else (C_ROUGE if round(x, 6) == mx else (C_VERT if round(x, 6) == mn else BARRE))
            for x in vals]


def duel_libre(base, cal, cote_a, cote_b, event_id=None, postes=None, coefs=None, sans_couleur=(),
               partie="tout", page=None, donnees=None, donnees_match=None, titre=None,
               format_nom="Instagram (1080 × 1350)"):
    """
    cote_a / cote_b : {"joueur", "debut", "fin", "competitions" (liste ou None), "libelle"}.
    Partie haute : cumuls sur le périmètre de chaque côté (le meilleur des deux en barre claire).
    Partie basse (si event_id) : le match, couleurs selon les standards de chaque joueur.
    Si c'est deux fois le même joueur : un seul buste au centre, les libellés des périmètres de part et d'autre.
    """
    import outils_rapport as r
    if coefs is None:
        coefs = r.coefs_temps_de_jeu(base)
    postes = postes or {}
    nom_a, nom_b = cote_a["joueur"], cote_b["joueur"]
    meme_joueur = nom_a == nom_b
    meme_perimetre = all(cote_a.get(k) == cote_b.get(k) for k in ("debut", "fin", "competitions"))
    larg, haut = FORMATS[format_nom]
    fig = plt.figure(figsize=(larg, haut), dpi=100, facecolor=FOND)
    g = 0.06
    avec_match = event_id is not None and not meme_joueur

    # ---- En-tête et bustes ----
    _texte(fig, 0.5, 0.952, (titre or "Face à face").upper(), 22, ACCENT, "bold", ha="center", va="center")
    y_trait = 0.780
    hh = 0.145

    def poser_buste(nom, xc):
        ph = photo_joueur(nom)
        if ph:
            im = buste(ph)
            l_, h_ = im.size
            ww = hh * (l_ / h_) * (fig.bbox.height / fig.bbox.width)
            ax = fig.add_axes([xc - ww / 2, y_trait, ww, hh])
            ax.imshow(np.asarray(im))
            ax.axis("off")
    if meme_joueur:
        poser_buste(nom_a, 0.5)
        _texte(fig, 0.5, y_trait - 0.030, nom_a, 18, TEXTE, "bold", ha="center")
        if postes.get(nom_a):
            _texte(fig, 0.5, y_trait - 0.054, postes[nom_a], 11.5, DISCRET, ha="center")
        for cote, xc in [(cote_a, 0.20), (cote_b, 0.80)]:
            _texte(fig, xc, y_trait + 0.060, cote["libelle"], 20, TEXTE, "bold", ha="center", va="center")
        _texte(fig, 0.30 if False else 0.5, y_trait + 0.165, "", 1, FOND)
    else:
        for nom, xc in [(nom_a, 0.27), (nom_b, 0.73)]:
            poser_buste(nom, xc)
            _texte(fig, xc, y_trait - 0.030, nom, 18, TEXTE, "bold", ha="center")
            if postes.get(nom):
                _texte(fig, xc, y_trait - 0.054, postes[nom], 11.5, DISCRET, ha="center")
        _texte(fig, 0.5, y_trait + 0.060, "VS", 22, ACCENT, "bold", ha="center", va="center")
    fig.add_artist(plt.Line2D([g, 1 - g], [y_trait] * 2, color=FILET, lw=1, transform=fig.transFigure))

    COURT = {"MATCHS DISPUTÉS": "MATCHS", "DISTANCE TOTALE": "DISTANCE", "% AU-DESSUS DE 20 KM/H": "% > 20 KM/H",
             "KM / 90 MIN": "KM / 90", "SPRINTS / 90 MIN": "SPRINTS / 90", "MINUTES JOUÉES": "MINUTES",
             "% D'EXPOSITION": "% EXPOSITION"}

    def barres(y, titre, vals, textes, couleurs, sous=None, h=0.019, demi=0.31, taille=14, compact=False):
        if compact:    # libellé court au centre, entre les deux barres
            _texte(fig, 0.5, y, COURT.get(titre, titre), 9.5, DISCRET, "semibold", ha="center", va="center")
            ecart, demi = 0.085, 0.25
        else:
            _texte(fig, 0.5, y + 0.024, titre, 10.5, DISCRET, "semibold", ha="center")
            ecart = 0.012
        ok = [x for x in vals if x is not None]
        mx = max(ok + [1e-9])
        for k, v_ in enumerate(vals):
            sens = -1 if k == 0 else 1
            x_c = 0.5 + sens * ecart
            cote = "right" if k == 0 else "left"
            if v_ is None:
                _texte(fig, x_c + sens * 0.02, y, "non mesuré", 10.5, DISCRET, ha=cote, va="center")
                continue
            w = demi * v_ / mx
            fig.add_artist(plt.Rectangle((x_c - w if k == 0 else x_c, y - h / 2), w, h, lw=0,
                                         color=couleurs[k], transform=fig.transFigure))
            _texte(fig, x_c + sens * (w + 0.012), y, textes[k], taille, TEXTE,
                   "semibold", ha=cote, va="center")
            if sous and sous[k]:
                _texte(fig, x_c + sens * 0.004, y - 0.024, sous[k], 9.5, DISCRET, ha=cote, va="center")

    if page:   # numéro de la diapo dans un carrousel (« 1/2 »)
        _texte(fig, 1 - g, 0.952, page, 13, DISCRET, "semibold", ha="right", va="center")
    seul_match = partie == "match" and avec_match
    if partie == "periode":
        avec_match = False

    # ---- Partie haute : le périmètre ----
    def libelle_perimetre(c):
        d, f = pd.Timestamp(c["debut"]), pd.Timestamp(c["fin"])
        comp = " + ".join({"UEFA Champions League": "LDC"}.get(x, x) for x in c["competitions"]) \
            if c.get("competitions") else "toutes compétitions"
        return f"{comp}  ·  du {d:%d/%m/%y} au {f:%d/%m/%y}"
    y_titre = 0.688
    if seul_match:
        pass
    elif meme_perimetre:
        _texte(fig, g, y_titre, cote_a["libelle"].upper(), 12, TEXTE, "bold")
        _texte(fig, g + _largeur(fig, cote_a["libelle"].upper(), 12, "bold") + 0.012, y_titre,
               f"matchs du PSG  ·  {libelle_perimetre(cote_a)}", 10.5, DISCRET)
    else:
        _texte(fig, 0.5 - 0.012, y_titre, libelle_perimetre(cote_a), 10, DISCRET, ha="right")
        _texte(fig, 0.5 + 0.012, y_titre, libelle_perimetre(cote_b), 10, DISCRET)
    sa = stats_perimetre(base, cal, nom_a, cote_a["debut"], cote_a["fin"], cote_a.get("competitions"))
    sb = stats_perimetre(base, cal, nom_b, cote_b["debut"], cote_b["fin"], cote_b.get("competitions"))
    lignes_s = [("MATCHS DISPUTÉS", "matchs", lambda s: f"{s['matchs']}"),
                ("MINUTES JOUÉES", "minutes", lambda s: f"{s['minutes']:.0f} min"),
                ("DISTANCE TOTALE", "km", lambda s: f"{_nb(s['km'])} km"),
                ("SPRINTS", "sprints", lambda s: f"{s['sprints']:.0f}"),
                ("% D'EXPOSITION", "pct", lambda s: f"{s['pct']:.0f} %"),
                ("KM / 90 MIN", "km90", lambda s: _nb(s["km90"], 2)),
                ("SPRINTS / 90 MIN", "sp90", lambda s: _nb(s["sp90"])),
                ("% AU-DESSUS DE 20 KM/H", "hi", lambda s: f"{_nb(s['hi'])} %")]
    if donnees:
        lignes_s = [l_ for l_ in lignes_s if l_[1] in donnees]
    k_s = max(len(lignes_s), 1)
    pas_s = min(0.060, 0.300 / k_s) if avec_match else min(0.095, 0.540 / k_s)
    y_s0 = 0.655 if avec_match else 0.632
    for i, (titre, cle, fmt) in enumerate([] if seul_match else lignes_s):
        vals = [sa[cle], sb[cle]]
        barres(y_s0 - i * pas_s, titre, vals,
               [fmt(sa) if sa[cle] is not None else "", fmt(sb) if sb[cle] is not None else ""],
               _couleurs_barres(vals), taille=13 if avec_match else 16, h=0.018 if avec_match else 0.024,
               compact=avec_match)

    # ---- Partie basse : le match ----
    if avec_match:
        m = cal[cal["event_id"] == event_id].iloc[0]
        y_m = 0.665 if seul_match else 0.308
        if not seul_match:
            fig.add_artist(plt.Line2D([g, 1 - g], [y_m + 0.032] * 2, color=FILET, lw=1, transform=fig.transFigure))
        dom, ext = (PSG_ID, m["adversaire_id"]) if m["domicile"] else (m["adversaire_id"], PSG_ID)
        s_dom, s_ext = (m["score_psg"], m["score_adv"]) if m["domicile"] else (m["score_adv"], m["score_psg"])
        if seul_match:     # en-tête du match centré, en grand
            tl = 0.075
            hl = tl * larg / haut
            sc = f"{int(s_dom)} – {int(s_ext)}"
            w_sc = _largeur(fig, sc, 36, "bold")
            _logo(fig, dom, 0.5 - w_sc / 2 - 0.03 - tl, y_m - hl / 2, tl)
            _texte(fig, 0.5, y_m, sc, 36, TEXTE, "bold", ha="center", va="center")
            _logo(fig, ext, 0.5 + w_sc / 2 + 0.03, y_m - hl / 2, tl)
            _texte(fig, 0.5, y_m - 0.052, f"{m['date']:%d/%m/%Y}  ·  {m['competition']}", 14, DISCRET, ha="center",
                   va="center")
        else:
            tl = 0.030
            hl = tl * larg / haut
            _texte(fig, g, y_m, "MATCH", 12, TEXTE, "bold", va="center")
            x = g + _largeur(fig, "MATCH", 12, "bold") + 0.015
            _logo(fig, dom, x, y_m - hl / 2, tl)
            x += tl + 0.010
            sc = f"{int(s_dom)} – {int(s_ext)}"
            _texte(fig, x, y_m, sc, 13, TEXTE, "bold", va="center")
            x += _largeur(fig, sc, 13, "bold") + 0.010
            _logo(fig, ext, x, y_m - hl / 2, tl)
            x += tl + 0.015
            _texte(fig, x, y_m, f"{m['date']:%d/%m/%Y}  ·  {m['competition']}", 11, DISCRET, va="center")

        def ligne(nom):
            l = base[(base["joueur"] == nom) & (base["event_id"] == event_id)]
            return l.iloc[0] if len(l) else None
        la, lb = ligne(nom_a), ligne(nom_b)
        mins = [float(l["minutesPlayed"]) if l is not None and pd.notna(l["minutesPlayed"]) else 0 for l in (la, lb)]
        refs = [{} if nom in sans_couleur else _ref_duel(base, nom, m, coefs, mn) for nom, mn in zip((nom_a, nom_b), mins)]

        def val(l, cle):
            if l is None or pd.isna(l["kilometersCovered"]) or not float(l["minutesPlayed"] or 0):
                return None
            if cle == "km":
                return float(l["kilometersCovered"])
            if cle == "km90":
                return float(l["kilometersCovered"]) / float(l["minutesPlayed"]) * 90
            if cle == "hi":
                return float((l["metersCoveredHighSpeedRunningKm"] + l["metersCoveredSprintingKm"]) / l["kilometersCovered"] * 100)
            return float(l["numberOfSprints"])
        lignes_m = [("TEMPS DE JEU", None, lambda x: f"{x:.0f}'", None),
                    ("DISTANCE", "km", lambda x: f"{_nb(x, 2)} km", lambda x: _nb(x)),
                    ("SPRINTS", "sprints", lambda x: f"{x:.0f}", lambda x: f"{x:.0f}"),
                    ("KM / 90 MIN", "km90", lambda x: _nb(x, 2), None),
                    ("% AU-DESSUS DE 20 KM/H", "hi", lambda x: f"{_nb(x)} %", lambda x: _nb(x))]
        if donnees_match:
            lignes_m = [l_ for l_ in lignes_m if (l_[1] or "temps") in donnees_match]
        for i, (titre, cle, fmt, fmt_q) in enumerate(lignes_m):
            y = (0.545 - i * 0.100) if seul_match else (0.262 - i * 0.041)
            vals = mins if cle is None else [val(la, cle), val(lb, cle)]
            couleurs, sous = _couleurs_barres(vals), None
            barres(y, titre, vals, [fmt(x) if x is not None else "" for x in vals], couleurs, sous,
                   taille=16 if seul_match else 13, h=0.026 if seul_match else 0.020, compact=not seul_match)

    # ---- Pied de page ----
    x = g
    legende = [(C_ROUGE, "le plus physique"), (C_VERT, "le moins physique")]
    for coul, lib in legende:
        fig.add_artist(plt.Rectangle((x, 0.050), 0.014, 0.010, color=coul, transform=fig.transFigure))
        _texte(fig, x + 0.022, 0.050, lib, 10, DISCRET)
        x += 0.022 + _largeur(fig, lib, 10) + 0.028
    _texte(fig, g, 0.024, "Données : Sofascore" + ("" if seul_match else
                          f"  ·  matchs du PSG  ·  distance, km/90, % et sprints : matchs mesurés "
                          f"({sa['n_mes']} et {sb['n_mes']})"), 10, DISCRET)
    return fig


# ---------------------------------------------------------------------------
# Style « tableau » : gros chiffres en police condensée, le meilleur en vert (le moins bon en rouge dès 3 colonnes)
# ---------------------------------------------------------------------------

def _police_condensee():
    import matplotlib.font_manager as fm
    for w in ("SemiBold", "Bold"):
        f = os.path.join(os.path.dirname(os.path.abspath(__file__)), "polices", f"BarlowCondensed-{w}.ttf")
        if os.path.exists(f):
            fm.fontManager.addfont(f)
    return "Barlow Condensed"


VERT_VIF, ROUGE_VIF = "#4CD964", "#FF4B3E"
PANNEAU = "#1B212A"


def tableau_comparatif(titre, sous_titre, colonnes, sections, pied="", format_nom="Instagram (1080 × 1350)"):
    """
    colonnes : liste de {"nom", "photo" (chemin ou None), "logo" (team_id ou None), "detail"}.
    sections : liste de {"titre" (ou None), "entete" (fonction(fig, y) qui dessine une ligne d'en-tête, ou None),
                         "lignes": [(libellé, [valeurs], format, plus_haut_meilleur ou None)]}.
    plus_haut_meilleur None : pas de couleur (ex. temps de jeu).
    """
    from matplotlib.patches import FancyBboxPatch
    COND = _police_condensee()
    larg, haut = FORMATS[format_nom]
    fig = plt.figure(figsize=(larg, haut), dpi=100, facecolor=FOND)
    g = 0.045
    T = lambda x, y, s, taille, coul=TEXTE, **kw: fig.text(x, y, s, fontsize=taille, color=coul, family=COND,
                                                          fontweight=kw.pop("poids", "bold"), **kw)
    n = len(colonnes)
    x_lib1 = 0.30                                   # fin de la colonne des libellés
    xs = [x_lib1 + (k + 0.5) * (1 - g - x_lib1) / n for k in range(n)]

    def panneau(y_haut, y_bas):
        fig.add_artist(FancyBboxPatch((g, y_bas), 1 - 2 * g, y_haut - y_bas, boxstyle="round,pad=0,rounding_size=0.012",
                                      fc=PANNEAU, ec=FILET, lw=1.2, transform=fig.transFigure,
                                      mutation_aspect=larg / haut, zorder=0))

    # Titre
    panneau(0.975, 0.868)
    mots = titre.split(" ", 1)
    t0 = T(g + 0.03, 0.930, mots[0].upper() + " ", 46, ACCENT, va="center")
    if len(mots) > 1:
        w0 = t0.get_window_extent(renderer=fig.canvas.get_renderer()).width / fig.bbox.width
        T(g + 0.03 + w0, 0.930, mots[1].upper(), 46, TEXTE, va="center")
    T(g + 0.03, 0.889, sous_titre.upper(), 15, DISCRET, va="center", poids="semibold")
    _logo(fig, PSG_ID, 1 - g - 0.03 - 0.075, 0.875, 0.075)

    # En-tête des colonnes
    y = 0.852
    h_ent = 0.132
    panneau(y, y - h_ent)
    for x, c in zip(xs, colonnes):
        if c.get("photo"):
            _photo_ronde(fig, c["photo"], x, y - 0.050, 0.095)
        elif c.get("logo") is not None:
            _logo(fig, c["logo"], x - 0.038, y - 0.083, 0.076)
        T(x, y - 0.106, c["nom"].upper(), 17, TEXTE, ha="center", va="center")
        if c.get("detail"):
            T(x, y - 0.123, c["detail"].upper(), 11.5, DISCRET, ha="center", va="center", poids="semibold")
    y -= h_ent + 0.012

    # Sections : la hauteur des lignes s'adapte pour tout faire tenir
    n_tot = sum(len(sec["lignes"]) + (1 if sec.get("entete") or sec.get("titre") else 0) for sec in sections)
    dispo = y - 0.045 - len(sections) * 0.024
    pas = min(0.080, dispo / max(n_tot, 1))
    t_val = 38 if pas >= 0.068 else (30 if pas >= 0.045 else 25)
    t_lib = 19 if pas >= 0.068 else (17 if pas >= 0.045 else 15)
    for sec in sections:
        n_l = len(sec["lignes"]) + (1 if sec.get("entete") or sec.get("titre") else 0)
        h_sec = n_l * pas + 0.012
        panneau(y, y - h_sec)
        yl = y - 0.006 - pas / 2
        if sec.get("entete"):
            sec["entete"](fig, yl)
            yl -= pas
        elif sec.get("titre"):
            T(g + 0.025, yl, sec["titre"].upper(), 14, ACCENT, va="center")
            yl -= pas
        for i, (lib, vals, fmt, haut_meilleur) in enumerate(sec["lignes"]):
            if i:
                fig.add_artist(plt.Line2D([g + 0.02, 1 - g - 0.02], [yl + pas / 2] * 2, color=FILET, lw=0.8,
                                          transform=fig.transFigure))
            T(g + 0.025, yl, lib.upper(), t_lib, TEXTE, va="center")
            ok = [v_ for v_ in vals if v_ is not None]
            meilleur = pire = None
            if haut_meilleur is not None and len(set(ok)) > 1:
                meilleur = (max if haut_meilleur else min)(ok)
                pire = (min if haut_meilleur else max)(ok) if n >= 3 else None
            for x, v_ in zip(xs, vals):
                coul = VERT_VIF if v_ == meilleur else (ROUGE_VIF if v_ == pire else TEXTE)
                T(x, yl, "–" if v_ is None else fmt(v_), t_val, coul if v_ is not None else DISCRET,
                  ha="center", va="center")
            yl -= pas
        y -= h_sec + 0.012

    if pied:
        T(g + 0.005, 0.022, pied.upper(), 11.5, DISCRET, poids="semibold")
    return fig


def duel_tableau(base, cal, cote_a, cote_b, event_id=None, postes=None, format_nom="Instagram (1080 × 1350)"):
    """Le duel au style tableau : périmètre de chaque côté en haut, le match choisi en bas (facultatif)."""
    postes = postes or {}
    sa = stats_perimetre(base, cal, cote_a["joueur"], cote_a["debut"], cote_a["fin"], cote_a.get("competitions"))
    sb = stats_perimetre(base, cal, cote_b["joueur"], cote_b["debut"], cote_b["fin"], cote_b.get("competitions"))
    meme_joueur = cote_a["joueur"] == cote_b["joueur"]
    colonnes = []
    for c in (cote_a, cote_b):
        colonnes.append({"nom": c["libelle"] if meme_joueur else c["joueur"], "photo": photo_joueur(c["joueur"]),
                         "detail": c["joueur"] if meme_joueur else postes.get(c["joueur"], "")})
    S = [sa, sb]
    ent = lambda cle: [s_[cle] for s_ in S]
    lignes_p = [("Matchs disputés", ent("matchs"), lambda x: f"{x}", True),
                ("Minutes", ent("minutes"), lambda x: f"{x:.0f}", True),
                ("Distance (km)", ent("km"), lambda x: _nb(x), True),
                ("Sprints", ent("sprints"), lambda x: f"{x:.0f}", True),
                ("Km / 90 min", ent("km90"), lambda x: _nb(x, 2), True),
                ("Sprints / 90 min", ent("sp90"), lambda x: _nb(x), True),
                ("% > 20 km/h", ent("hi"), lambda x: _nb(x), True)]
    meme_perimetre = all(cote_a.get(k) == cote_b.get(k) for k in ("debut", "fin", "competitions"))
    sections = [{"titre": cote_a["libelle"] + " · matchs du PSG" if meme_perimetre else None, "lignes": lignes_p}]
    if event_id is not None and not meme_joueur:
        m = cal[cal["event_id"] == event_id].iloc[0]

        def entete(fig, y):
            g = 0.045
            larg, haut = FORMATS[format_nom]
            dom, ext = (PSG_ID, m["adversaire_id"]) if m["domicile"] else (m["adversaire_id"], PSG_ID)
            s_dom, s_ext = (m["score_psg"], m["score_adv"]) if m["domicile"] else (m["score_adv"], m["score_psg"])
            tl = 0.032
            x = g + 0.025
            fig.text(x, y, "MATCH", fontsize=14, color=ACCENT, family="Barlow Condensed", fontweight="bold", va="center")
            x += 0.075
            _logo(fig, dom, x, y - tl * larg / haut / 2, tl)
            x += tl + 0.01
            fig.text(x, y, f"{int(s_dom)} – {int(s_ext)}", fontsize=16, color=TEXTE, family="Barlow Condensed",
                     fontweight="bold", va="center")
            x += 0.065
            _logo(fig, ext, x, y - tl * larg / haut / 2, tl)
            fig.text(x + tl + 0.015, y, f"{m['date']:%d/%m/%Y} · {m['competition']}".upper(), fontsize=13,
                     color=DISCRET, family="Barlow Condensed", fontweight="semibold", va="center")

        def ligne(nom):
            l = base[(base["joueur"] == nom) & (base["event_id"] == event_id)]
            return l.iloc[0] if len(l) else None
        L = [ligne(cote_a["joueur"]), ligne(cote_b["joueur"])]
        mes = lambda l: l is not None and pd.notna(l["kilometersCovered"]) and float(l["minutesPlayed"] or 0) > 0
        mins = [float(l["minutesPlayed"]) if l is not None and pd.notna(l["minutesPlayed"]) else 0 for l in L]
        lignes_m = [("Temps de jeu", mins, lambda x: f"{x:.0f}'", None),
                    ("Distance (km)", [float(l["kilometersCovered"]) if mes(l) else None for l in L], lambda x: _nb(x, 2), True),
                    ("Sprints", [float(l["numberOfSprints"]) if mes(l) else None for l in L], lambda x: f"{x:.0f}", True),
                    ("% > 20 km/h", [float((l["metersCoveredHighSpeedRunningKm"] + l["metersCoveredSprintingKm"])
                                           / l["kilometersCovered"] * 100) if mes(l) else None for l in L],
                     lambda x: _nb(x), True)]
        sections.append({"entete": entete, "lignes": lignes_m})
    debut = pd.Timestamp(cote_a["debut"])
    titre = "Duel physique"
    sous = f"Saison {debut.year if debut.month >= 7 else debut.year - 1}-{str((debut.year if debut.month >= 7 else debut.year - 1) + 1)[-2:]}"
    if not meme_perimetre:
        sous = f"{cote_a['libelle']} vs {cote_b['libelle']}"
    return tableau_comparatif(titre, sous, colonnes, sections,
                              pied="Données Sofascore · matchs du PSG · en vert : le meilleur des deux", format_nom=format_nom)


# ---------------------------------------------------------------------------
# Comparatif (2 à 5 colonnes) : DA sobre + police condensée, sans panneaux, sans barres
# rouge = le plus physique, vert = le moins physique, blanc entre les deux
# ---------------------------------------------------------------------------

def _couleurs_charge(vals):
    """Rouge pour le(s) maximum(s), vert pour le(s) minimum(s), blanc sinon ; tout blanc si tous égaux."""
    ok = [round(x, 6) for x in vals if x is not None]
    if len(ok) < 2 or len(set(ok)) == 1:
        return [TEXTE if x is not None else DISCRET for x in vals]
    mx, mn = max(ok), min(ok)
    return [DISCRET if x is None else (ROUGE_VIF if round(x, 6) == mx else (VERT_VIF if round(x, 6) == mn else TEXTE))
            for x in vals]


def comparatif(base, cal, cotes, event_id=None, postes=None, panneaux=False, donnees=None, donnees_match=None,
               titre=None, format_nom="Instagram (1080 × 1350)"):
    """
    cotes : 2 à 5 dicts {"joueur", "debut", "fin", "competitions" (liste ou None), "libelle"}.
    Haut : cumuls de chacun sur son périmètre ; bas (facultatif) : le match choisi.
    """
    COND = _police_condensee()
    postes = postes or {}
    larg, haut = FORMATS[format_nom]
    fig = plt.figure(figsize=(larg, haut), dpi=100, facecolor=FOND)
    g = 0.055
    T = lambda x, y, s, taille, coul=TEXTE, **kw: fig.text(x, y, s, fontsize=taille, color=coul, family=COND,
                                                          fontweight=kw.pop("poids", "bold"), **kw)
    from matplotlib.patches import FancyBboxPatch

    def filet(y):
        if not panneaux:
            fig.add_artist(plt.Line2D([g, 1 - g], [y] * 2, color=FILET, lw=1, transform=fig.transFigure))

    def panneau(y_haut, y_bas):
        if panneaux:
            fig.add_artist(FancyBboxPatch((g - 0.02, y_bas), 1 - 2 * g + 0.04, y_haut - y_bas,
                                          boxstyle="round,pad=0,rounding_size=0.012", fc=PANNEAU, ec=FILET, lw=1.2,
                                          transform=fig.transFigure, mutation_aspect=larg / haut, zorder=-1))
    n = len(cotes)
    joueurs = [c["joueur"] for c in cotes]
    meme_joueur = len(set(joueurs)) == 1
    meme_perimetre = all(all(c.get(k) == cotes[0].get(k) for k in ("debut", "fin", "competitions")) for c in cotes)
    x_lib1 = 0.235
    xs = [x_lib1 + (k + 0.5) * (1 - g - x_lib1) / n for k in range(n)]

    # ---- Titre : logo PSG collé au titre ----
    tl = 0.085
    _logo(fig, PSG_ID, g, 0.925 - tl * larg / haut / 2, tl)
    x_t = g + tl + 0.025
    mots = (titre or ("Duel physique" if n == 2 else "Comparatif physique")).upper().split(" ", 1)
    t0 = T(x_t, 0.937, mots[0] + " ", 44, ACCENT, va="center")
    w0 = t0.get_window_extent(renderer=fig.canvas.get_renderer()).width / fig.bbox.width
    if len(mots) > 1:
        T(x_t + w0, 0.937, mots[1], 44, TEXTE, va="center")
    d0 = pd.Timestamp(cotes[0]["debut"])
    an = d0.year if d0.month >= 7 else d0.year - 1
    sous = (f"Saison {an}-{str(an + 1)[-2:]}" if meme_perimetre else " vs ".join(c["libelle"] for c in cotes))
    if meme_joueur:
        sous = joueurs[0] + "  ·  " + sous
    T(x_t, 0.900, sous.upper(), 15, DISCRET, va="center", poids="semibold")
    filet(0.868)
    panneau(0.985, 0.872)
    if n > 2:
        panneau(0.862, 0.700)

    # ---- En-têtes des colonnes ----
    y_donnees = 0.690
    if n == 2:
        # Deux colonnes : grands bustes (ou un seul au centre pour un même joueur), posés sur un trait
        y_tr, hh = 0.665, 0.190
        def poser(nom, xc):
            ph = photo_joueur(nom)
            if ph:
                im = buste(ph)
                l_, h_ = im.size
                ww = hh * (l_ / h_) * (fig.bbox.height / fig.bbox.width)
                ax = fig.add_axes([xc - ww / 2, y_tr, ww, hh])
                ax.imshow(np.asarray(im))
                ax.axis("off")
        if meme_joueur:
            poser(joueurs[0], (xs[0] + xs[1]) / 2)
            for x, c in zip(xs, cotes):
                T(x + (-0.06 if x < 0.6 else 0.06), y_tr + 0.075, c["libelle"].upper(), 40, TEXTE, ha="center",
                  va="center")
        else:
            for x, c in zip(xs, cotes):
                poser(c["joueur"], x)
                nom = c["joueur"].split(" ", 1)[-1] if " " in c["joueur"] else c["joueur"]
                T(x, y_tr - 0.028, nom.upper(), 24, TEXTE, ha="center", va="center")
                if postes.get(c["joueur"]):
                    T(x, y_tr - 0.052, postes[c["joueur"]].upper(), 12, DISCRET, ha="center", va="center",
                      poids="semibold")
            T((xs[0] + xs[1]) / 2, y_tr + 0.075, "VS", 34, ACCENT, ha="center", va="center")
        filet(y_tr)
        y_donnees = y_tr - (0.025 if meme_joueur else 0.075)
    diam = min(0.105, (1 - g - x_lib1) / n * 0.62)
    y_ph = 0.808
    for x, c in ([] if n == 2 else zip(xs, cotes)):
        ph = photo_joueur(c["joueur"])
        if ph:
            _photo_ronde(fig, ph, x, y_ph, diam)
        if meme_joueur:
            T(x, 0.737, c["libelle"].upper(), 18, TEXTE, ha="center", va="center")
        else:
            nom = c["joueur"].split(" ", 1)[-1] if " " in c["joueur"] else c["joueur"]
            T(x, 0.737, nom.upper(), 18, TEXTE, ha="center", va="center")
            if postes.get(c["joueur"]):
                T(x, 0.716, postes[c["joueur"]].upper(), 11, DISCRET, ha="center", va="center", poids="semibold")

    # ---- Données ----
    S = [stats_perimetre(base, cal, c["joueur"], c["debut"], c["fin"], c.get("competitions")) for c in cotes]
    col = lambda cle: [s_[cle] for s_ in S]
    sections = [("SAISON · MATCHS DU PSG" if meme_perimetre else "PÉRIMÈTRE DE CHACUN · MATCHS DU PSG", None, [
        (lib, col(cle), fmt) for lib, cle, fmt in [
            ("Matchs disputés", "matchs", lambda x: f"{x:.0f}"),
            ("Minutes jouées", "minutes", lambda x: f"{x:.0f}"),
            ("Distance (km)", "km", lambda x: _nb(x)),
            ("Sprints", "sprints", lambda x: f"{x:.0f}"),
            ("% d'exposition", "pct", lambda x: f"{x:.0f}"),
            ("Km / 90 min", "km90", lambda x: _nb(x, 2)),
            ("Sprints / 90 min", "sp90", lambda x: _nb(x)),
            ("% > 20 km/h", "hi", lambda x: _nb(x))] if not donnees or cle in donnees])]
    if event_id is not None and not meme_joueur:
        m = cal[cal["event_id"] == event_id].iloc[0]
        L = []
        for c in cotes:
            l = base[(base["joueur"] == c["joueur"]) & (base["event_id"] == event_id)]
            L.append(l.iloc[0] if len(l) else None)
        mes = lambda l: l is not None and pd.notna(l["kilometersCovered"]) and float(l["minutesPlayed"] or 0) > 0
        lignes_cm = [
            ("Temps de jeu", [float(l["minutesPlayed"]) if l is not None and pd.notna(l["minutesPlayed"]) else 0
                              for l in L], lambda x: f"{x:.0f}'"),
            ("Distance (km)", [float(l["kilometersCovered"]) if mes(l) else None for l in L], lambda x: _nb(x, 2)),
            ("Sprints", [float(l["numberOfSprints"]) if mes(l) else None for l in L], lambda x: f"{x:.0f}"),
            ("Km / 90 min", [float(l["kilometersCovered"]) / float(l["minutesPlayed"]) * 90 if mes(l) else None
                             for l in L], lambda x: _nb(x, 2)),
            ("% > 20 km/h", [float((l["metersCoveredHighSpeedRunningKm"] + l["metersCoveredSprintingKm"])
                                   / l["kilometersCovered"] * 100) if mes(l) else None for l in L], lambda x: _nb(x))]
        cles_m = ["temps", "km", "sprints", "km90", "hi"]
        if donnees_match:
            lignes_cm = [l_ for l_, k_ in zip(lignes_cm, cles_m) if k_ in donnees_match]
        sections.append(("MATCH", m, lignes_cm))

    n_lignes = sum(len(s_[2]) + 1 for s_ in sections)
    y = y_donnees
    pas = min(0.075, (y - (0.085 if panneaux else 0.065)) / n_lignes)
    t_val = 42 if pas >= 0.068 else (34 if pas >= 0.06 else (28 if pas >= 0.047 else 24))
    t_lib = 20 if pas >= 0.068 else (18 if pas >= 0.06 else (16 if pas >= 0.047 else 14.5))
    for k_sec, (titre, m, lignes) in enumerate(sections):
        if k_sec:
            filet(y + pas * 0.15)
            y -= 0.008 if panneaux else 0
        haut_sec = y + (0.004 if panneaux else 0)
        yl = y - pas * 0.5
        if m is None:
            T(g, yl, titre, 14, ACCENT, va="center")
        else:
            T(g, yl, "MATCH", 14, ACCENT, va="center")
            dom, ext = (PSG_ID, m["adversaire_id"]) if m["domicile"] else (m["adversaire_id"], PSG_ID)
            s_dom, s_ext = (m["score_psg"], m["score_adv"]) if m["domicile"] else (m["score_adv"], m["score_psg"])
            tl2 = 0.030
            x = g + 0.075
            _logo(fig, dom, x, yl - tl2 * larg / haut / 2, tl2)
            x += tl2 + 0.010
            tx = T(x, yl, f"{int(s_dom)} – {int(s_ext)}", 17, TEXTE, va="center")
            x += tx.get_window_extent(renderer=fig.canvas.get_renderer()).width / fig.bbox.width + 0.010
            _logo(fig, ext, x, yl - tl2 * larg / haut / 2, tl2)
            T(x + tl2 + 0.015, yl, f"{m['date']:%d/%m/%Y} · {m['competition']}".upper(), 13, DISCRET, va="center",
              poids="semibold")
        yl -= pas
        for i, (lib, vals, fmt) in enumerate(lignes):
            if i:
                fig.add_artist(plt.Line2D([g, 1 - g], [yl + pas / 2] * 2, color="#20262F", lw=0.8,
                                          transform=fig.transFigure))
            T(g, yl, lib.upper(), t_lib, TEXTE, va="center")
            for x, v_, coul in zip(xs, vals, _couleurs_charge(vals)):
                T(x, yl, "–" if v_ is None else fmt(v_), t_val, coul, ha="center", va="center")
            yl -= pas
        panneau(haut_sec, yl + pas * 0.5 - 0.004)
        y = yl + pas * 0.5 - pas * 0.25

    # ---- Pied de page ----
    yp = 0.030
    x = g
    for coul, lib in [(ROUGE_VIF, "le plus physique"), (VERT_VIF, "le moins physique")]:
        fig.add_artist(plt.Rectangle((x, yp - 0.002), 0.013, 0.010, color=coul, transform=fig.transFigure))
        t_ = T(x + 0.020, yp, lib.upper(), 12, DISCRET, poids="semibold")
        x += 0.020 + t_.get_window_extent(renderer=fig.canvas.get_renderer()).width / fig.bbox.width + 0.030
    T(1 - g, yp, "DONNÉES SOFASCORE · MATCHS DU PSG MESURÉS", 12, DISCRET, ha="right", poids="semibold")
    return fig


# ---------------------------------------------------------------------------
# Ligue 1 vs LDC (niveau équipe) : profil physique du PSG selon la compétition
# ---------------------------------------------------------------------------

def _famille_competition(nom):
    n = str(nom).lower()
    if n.startswith("ligue 1"):
        return "Ligue 1"
    if n.startswith("uefa champions league"):
        return "LDC"
    if n.startswith("coupe de france"):
        return "Coupe de France"
    return None


def equipe_competitions(base, cal, debut, fin, comp_a="Ligue 1", comp_b="LDC", titre=None, sans=(),
                        min_mesures=10, n_utilises=10, format_nom="Instagram (1080 × 1350)"):
    """
    Haut : moyennes par match de l'équipe (matchs où au moins min_mesures joueurs sont mesurés), en barres miroir.
    Bas : les joueurs dont le km/90 augmente le plus de comp_a à comp_b (au moins 90 min mesurées dans chacune).
    """
    debut, fin = pd.Timestamp(debut).normalize(), pd.Timestamp(fin).normalize() + pd.Timedelta(days=1)
    fini = cal["termine"] if "termine" in cal.columns else (cal["statut"] == "finished")
    M = cal[fini & (cal["date"] >= debut) & (cal["date"] < fin)].copy()
    M["famille"] = M["competition"].apply(_famille_competition)
    d = base[base["event_id"].isin(M["event_id"]) & base["match_psg"] & (base["minutesPlayed"] > 0)].copy()
    if "physique_estime" in d.columns:
        d = d[~d["physique_estime"].astype(bool)]
    d["famille"] = d["event_id"].map(M.set_index("event_id")["famille"])
    mes = d[d["kilometersCovered"].notna()]
    mes = mes.assign(hi=mes["metersCoveredHighSpeedRunningKm"] + mes["metersCoveredSprintingKm"])

    par_match = mes.groupby("event_id").agg(km=("kilometersCovered", "sum"), hi=("hi", "sum"),
                                            sprints=("numberOfSprints", "sum"), n=("joueur", "size"),
                                            famille=("famille", "first"))
    par_match = par_match[par_match["n"] >= min_mesures]

    def resume(fam):
        pm = par_match[par_match["famille"] == fam]
        mf = M[M["famille"] == fam]
        if not len(pm):
            return None
        return {"matchs": len(mf), "mesures": len(pm),
                "bilan": f"{int((mf['score_psg'] > mf['score_adv']).sum())} V · {int((mf['score_psg'] == mf['score_adv']).sum())} N · "
                         f"{int((mf['score_psg'] < mf['score_adv']).sum())} D",
                "km": pm["km"].mean(), "hi_km": pm["hi"].mean(), "pct": pm["hi"].sum() / pm["km"].sum() * 100,
                "sprints": pm["sprints"].mean()}
    ra, rb = resume(comp_a), resume(comp_b)

    larg, haut = FORMATS[format_nom]
    fig = plt.figure(figsize=(larg, haut), dpi=100, facecolor=FOND)
    g = 0.06
    _texte(fig, 0.5, 0.952, (titre or "Profil physique du PSG").upper(), 22, ACCENT, "bold", ha="center", va="center")
    an = debut.year if debut.month >= 7 else debut.year - 1
    _texte(fig, 0.5, 0.918, f"Saison {an}-{str(an + 1)[-2:]}  ·  moyennes par match de l'équipe", 13, DISCRET,
           ha="center", va="center")
    # Les deux compétitions face à face, logo PSG au centre
    y_c = 0.835
    tl = 0.10
    _logo(fig, PSG_ID, 0.5 - tl / 2, y_c - tl * larg / haut / 2, tl)
    for r_, nom, xc in [(ra, comp_a, 0.22), (rb, comp_b, 0.78)]:
        _texte(fig, xc, y_c + 0.012, nom.upper(), 34, TEXTE, "bold", ha="center", va="center")
        if r_:
            _texte(fig, xc, y_c - 0.030, f"{r_['matchs']} matchs  ·  {r_['bilan']}", 12, DISCRET, ha="center",
                   va="center")
    fig.add_artist(plt.Line2D([g, 1 - g], [0.770] * 2, color=FILET, lw=1, transform=fig.transFigure))

    lignes = [("DISTANCE PAR MATCH", "km", lambda x: f"{_nb(x)} km"),
              ("% AU-DESSUS DE 20 KM/H", "pct", lambda x: f"{_nb(x)} %"),
              ("SPRINTS PAR MATCH", "sprints", lambda x: f"{x:.0f}")]
    for i, (lib, cle, fmt) in enumerate(lignes):
        y = 0.705 - i * 0.074
        _texte(fig, 0.5, y + 0.027, lib, 11, DISCRET, "semibold", ha="center", va="center")
        vals = [r_[cle] if r_ else None for r_ in (ra, rb)]
        ok = [x for x in vals if x is not None]
        mx = max(ok + [1e-9])
        for k, (v_, coul) in enumerate(zip(vals, _couleurs_barres(vals))):
            sens = -1 if k == 0 else 1
            x_c = 0.5 + sens * 0.012
            if v_ is None:
                _texte(fig, x_c + sens * 0.02, y, "non mesuré", 11, DISCRET, ha="right" if k == 0 else "left", va="center")
                continue
            w = 0.31 * v_ / mx
            fig.add_artist(plt.Rectangle((x_c - w if k == 0 else x_c, y - 0.012), w, 0.024, color=coul, lw=0,
                                         transform=fig.transFigure))
            _texte(fig, x_c + sens * (w + 0.012), y, fmt(v_), 16, TEXTE, "semibold",
                   ha="right" if k == 0 else "left", va="center")

    # Les plus utilisés dans chaque compétition (tous les matchs, mesurés ou non)
    y0 = 0.478
    fig.add_artist(plt.Line2D([g, 1 - g], [y0 + 0.035] * 2, color=FILET, lw=1, transform=fig.transFigure))
    _texte(fig, 0.5, y0, "LES PLUS UTILISÉS", 13, TEXTE, "bold", ha="center", va="center")
    pas_u = min(0.088, (y0 - 0.060 - 0.088) / max(n_utilises - 0.5, 1))
    diam = min(0.062, pas_u * 0.78 * haut / larg)
    for fam, x0, cote in [(comp_a, g, "g"), (comp_b, 0.5 + 0.03, "d")]:
        n_m = int((M["famille"] == fam).sum())
        dm = d[(d["famille"] == fam) & ~d["joueur"].isin(sans)]
        # minutes possibles : durée réelle de chaque match (prolongations comprises), au moins 90
        duree = d[d["famille"] == fam].groupby("event_id")["minutesPlayed"].max().clip(lower=90)
        possible = duree.sum() + (n_m - len(duree)) * 90
        top = dm.groupby("joueur")["minutesPlayed"].sum().nlargest(n_utilises)
        x1 = 0.5 - 0.03 if cote == "g" else 1 - g
        for k, (joueur, mn) in enumerate(top.items()):
            y = y0 - 0.060 - k * pas_u
            premier = k == 0
            ph = photo_joueur(joueur)
            if ph:
                _photo_ronde(fig, ph, x0 + diam / 2, y, diam)
            nom = joueur
            t_n = 14 if pas_u >= 0.05 else 12.5
            _texte(fig, x0 + diam + 0.016, y, f"{k + 1}. {nom}", t_n, ACCENT if premier else TEXTE, "semibold",
                   va="center")
            pct = mn / possible * 100 if possible else 0
            if pas_u >= 0.05:
                _texte(fig, x1, y + 0.009, f"{mn:.0f} min", 13, TEXTE, "semibold", ha="right", va="center")
                _texte(fig, x1, y - 0.012, f"{pct:.0f} %", 11, DISCRET, ha="right", va="center")
            else:   # lignes serrées : minutes et % sur une ligne
                pct_t = f"  {pct:.0f} %"
                _texte(fig, x1, y, pct_t, 10.5, DISCRET, ha="right", va="center")
                _texte(fig, x1 - _largeur(fig, pct_t, 10.5), y, f"{mn:.0f} min", 12.5, TEXTE, "semibold",
                       ha="right", va="center")
        if not len(top):
            _texte(fig, (x0 + x1) / 2, y0 - 0.12, "aucun match", 12, DISCRET, ha="center", va="center")
    fig.add_artist(plt.Line2D([0.5, 0.5], [y0 - 0.060 - (n_utilises - 0.5) * pas_u, y0 - 0.030], color=FILET, lw=1, transform=fig.transFigure))

    x = g
    for coul, lib in [(C_ROUGE, "le plus physique"), (C_VERT, "le moins physique")]:
        fig.add_artist(plt.Rectangle((x, 0.050), 0.014, 0.010, color=coul, transform=fig.transFigure))
        _texte(fig, x + 0.022, 0.050, lib, 10, DISCRET)
        x += 0.022 + _largeur(fig, lib, 10) + 0.028
    n_mes = f"{ra['mesures'] if ra else 0} et {rb['mesures'] if rb else 0}"
    _texte(fig, g, 0.024, f"Données : Sofascore  ·  moyennes d'équipe sur les matchs mesurés ({n_mes})  ·  "
                          f"plus utilisés : minutes sur tous les matchs (gardiens exclus)", 10, DISCRET)
    return fig


# ---------------------------------------------------------------------------
# Mon onze : composition du prochain match (terrain 4-3-3 + tout l'effectif)
# ---------------------------------------------------------------------------

# position sur le terrain (x de 0 = gauche à 1 = droite, y en fraction de la hauteur du visuel)
POSTES_433 = {"GB": (0.50, 0.470),
              "DG": (0.13, 0.570), "DCG": (0.37, 0.555), "DCD": (0.63, 0.555), "DD": (0.87, 0.570),
              "MDC": (0.50, 0.643), "MRG": (0.27, 0.698), "MRD": (0.73, 0.698),
              "AG": (0.13, 0.768), "BU": (0.50, 0.792), "AD": (0.87, 0.768)}
COULEURS_STATUT = {"frais": C_VERT, "à gérer": C_JAUNE, "à préserver": C_ROUGE, "à surveiller": C_JAUNE, "en reprise": "#5B8DEF",
                   "chargé": C_ROUGE, "manque de rythme": DISCRET}
MOIS_FR = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
           "novembre", "décembre"]
JOURS_FR = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]


def _nom_court(nom):
    return nom.split(" ", 1)[-1] if " " in nom else nom


def _rond_joueur(fig, nom, xc, yc, diametre, couleur=None):
    """Photo ronde (ou initiales sans photo) avec un contour de couleur."""
    from matplotlib.patches import Ellipse
    rapport = fig.bbox.width / fig.bbox.height
    chemin = photo_joueur(nom)
    if chemin:
        _photo_ronde(fig, chemin, xc, yc, diametre)
    else:
        fig.add_artist(Ellipse((xc, yc), diametre, diametre * rapport, transform=fig.transFigure,
                               facecolor=BARRE, edgecolor="none"))
        init = "".join(m[0] for m in nom.split()[:2]).upper()
        _texte(fig, xc, yc, init, 15, TEXTE, "semibold", ha="center", va="center")
    if couleur:
        d = diametre * 1.10
        fig.add_artist(Ellipse((xc, yc), d, d * rapport, transform=fig.transFigure, facecolor="none",
                               edgecolor=couleur, lw=3.5))


def mon_onze(compo, banc, hors_groupe, absents, statuts, match, titre="MON ONZE", fraicheur=True,
             format_nom="Instagram (1080 × 1350)"):
    """
    compo : {poste: joueur} (postes de POSTES_433) ; banc, hors_groupe : listes de noms ;
    absents : DataFrame (joueur, blessure, retour_prevu) ; statuts : {joueur: statut de fraîcheur} ;
    match : ligne du calendrier (adversaire, adversaire_id, domicile, competition, date).
    """
    from matplotlib.patches import Rectangle, Arc
    larg, haut = FORMATS[format_nom]
    fig = plt.figure(figsize=(larg, haut), dpi=100, facecolor=FOND)
    g = 0.06
    filet = lambda y: fig.add_artist(plt.Line2D([g, 1 - g], [y] * 2, color=FILET, lw=1, transform=fig.transFigure))
    couleur = lambda n: COULEURS_STATUT.get(statuts.get(n)) if fraicheur else None

    # ---- En-tête ----
    d = pd.Timestamp(match["date"])
    affiche = f"PSG – {match['adversaire']}" if match["domicile"] else f"{match['adversaire']} – PSG"
    debut_t, _, fin_t = titre.rpartition(" ")          # dernier mot du titre en rouge
    if debut_t:
        _texte(fig, g, 0.900, debut_t + " ", 40, TEXTE, "bold")
    _texte(fig, g + (_largeur(fig, debut_t + " ", 40, "bold") if debut_t else 0), 0.900, fin_t, 40, ACCENT, "bold")
    _texte(fig, g, 0.866, f"{affiche}  ·  {match['competition'].split(',')[0]}", 15, TEXTE, "medium")
    _texte(fig, g, 0.842, f"{JOURS_FR[d.weekday()].capitalize()} {d.day} {MOIS_FR[d.month - 1]} {d.year}"
           + (f"  ·  {d:%Hh%M}" if d.hour or d.minute else ""), 12.5, DISCRET)
    _logo(fig, PSG_ID, 0.94 - 0.085 * 2 - 0.02, 0.850, 0.085)
    if pd.notna(match.get("adversaire_id")):
        _logo(fig, match["adversaire_id"], 0.94 - 0.085, 0.850, 0.085)

    # ---- Terrain ----
    x0, x1, y0, y1 = g, 1 - g, 0.402, 0.822
    ax = fig.add_axes([x0, y0, x1 - x0, y1 - y0])
    ax.set_xlim(0, 68); ax.set_ylim(0, 105); ax.axis("off")
    tr = "#2B333E"
    kw = dict(color=tr, lw=1.6)
    ax.add_patch(Rectangle((0, 0), 68, 105, fill=False, ec=tr, lw=1.6))
    ax.plot([0, 68], [52.5, 52.5], **kw)
    ax.add_patch(Arc((34, 52.5), 18.3, 18.3 * ((x1 - x0) * larg / 68) / ((y1 - y0) * haut / 105),
                     ec=tr, lw=1.6))
    for yb, sens in ((0, 1), (105, -1)):
        ax.plot([13.8, 13.8, 54.2, 54.2], [yb, yb + sens * 16.5, yb + sens * 16.5, yb], **kw)
        ax.plot([24.8, 24.8, 43.2, 43.2], [yb, yb + sens * 5.5, yb + sens * 5.5, yb], **kw)

    D = 0.074
    for poste, (px, py) in POSTES_433.items():
        xc = x0 + 0.04 + px * (x1 - x0 - 0.08)
        j = compo.get(poste)
        if j:
            _rond_joueur(fig, j, xc, py, D, couleur(j))
            _texte(fig, xc, py - D * larg / haut / 2 - 0.022, _nom_court(j).upper(), 14, TEXTE, "semibold",
                   ha="center")
        else:
            from matplotlib.patches import Ellipse
            fig.add_artist(Ellipse((xc, py), D, D * larg / haut, transform=fig.transFigure, facecolor="none",
                                   edgecolor=DISCRET, lw=1.5, ls="--"))
            _texte(fig, xc, py, poste, 13, DISCRET, "semibold", ha="center", va="center")

    # ---- Légende des contours ----
    Y_LEG = 0.368
    presents = [] if not fraicheur else [s for s in COULEURS_STATUT if any(statuts.get(n) == s for n in list(compo.values()) + list(banc))]
    x = 1 - g
    for s in reversed(presents):
        w = _largeur(fig, s, 11)
        _texte(fig, x, Y_LEG, s, 11, DISCRET, ha="right")
        x -= w + 0.016
        from matplotlib.patches import Ellipse
        fig.add_artist(Ellipse((x + 0.004, Y_LEG + 0.0045), 0.013, 0.013 * larg / haut, transform=fig.transFigure,
                               facecolor="none", edgecolor=COULEURS_STATUT[s], lw=2.2))
        x -= 0.030

    # ---- Remplaçants ----
    _texte(fig, g, Y_LEG, f"REMPLAÇANTS  ·  {len(banc)}", 13, ACCENT, "semibold")
    d_b, par_ligne = 0.060, 6
    for i, n in enumerate(banc):
        lig, col = divmod(i, par_ligne)
        nb_lig = min(par_ligne, len(banc) - lig * par_ligne)
        pas = (1 - 2 * g) / par_ligne
        xc = 0.5 + (col - (nb_lig - 1) / 2) * pas
        yc = 0.318 - lig * 0.088
        _rond_joueur(fig, n, xc, yc, d_b, couleur(n))
        _texte(fig, xc, yc - d_b * larg / haut / 2 - 0.021, _nom_court(n), 13, TEXTE, "medium", ha="center")
    y_f = 0.318 - ((len(banc) - 1) // par_ligne + 1) * 0.088 + 0.030
    filet(y_f)

    # ---- Hors groupe et absents ----
    yl = y_f - 0.028
    _texte(fig, g, yl, f"HORS GROUPE  ·  {len(hors_groupe)}", 13, DISCRET, "semibold")
    _texte(fig, 0.5 + 0.02, yl, f"ABSENTS  ·  {len(absents)}", 13, DISCRET, "semibold")
    pas_l = 0.024
    n_max = max(int((yl - 0.055) / pas_l), 1)
    colonnes_hg = 1 if len(hors_groupe) <= n_max else 2
    for i, n in enumerate(hors_groupe):
        c, l = divmod(i, n_max)
        _texte(fig, g + c * 0.21, yl - 0.030 - l * pas_l, n if colonnes_hg == 1 else _nom_court(n), 13.5, TEXTE)
    deux_lignes = yl - 0.030 - (len(absents) - 1) * 0.048 - 0.021 > 0.045   # sinon : nom seul, 1 ligne
    for i, (_, a) in enumerate(absents.iterrows()):
        y = yl - 0.030 - i * (0.048 if deux_lignes else pas_l)   # nom, puis blessure et retour
        xa = 0.5 + 0.02
        _texte(fig, xa, y, "+", 17, C_ROUGE, "bold", va="baseline")
        _texte(fig, xa + 0.022, y, a["joueur"], 13.5, TEXTE, "semibold")
        det = str(a.get("blessure") or "")
        if pd.notna(a.get("retour_prevu")):
            rp = pd.Timestamp(a["retour_prevu"])
            det += ("  ·  " if det else "") + f"retour prévu {MOIS_FR[rp.month - 1]} {rp.year}"
        while det and _largeur(fig, det, 11.5) > 0.5 - g - 0.04:
            det = det[:-2].rstrip() + "…" if not det.endswith("…") else det[:-2].rstrip() + "…"
        if deux_lignes:
            _texte(fig, xa + 0.022, y - 0.021, det, 11.5, DISCRET)

    _texte(fig, g, 0.022, "Données : Sofascore" + ("  ·  blessures : Transfermarkt" if len(absents) else "")
           + ("  ·  contour : fraîcheur estimée d'après les matchs joués"
                                                    if fraicheur else ""), 10, DISCRET)
    if SIGNATURE:
        _texte(fig, 1 - g, 0.022, SIGNATURE, 11, TEXTE, "semibold", ha="right")
    return fig
