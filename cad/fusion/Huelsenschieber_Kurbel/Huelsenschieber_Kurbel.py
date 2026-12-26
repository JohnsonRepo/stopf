# Huelsenschieber_Kurbel.py — Hülsenschieber: Langlochhebel + Rohrklemme (MG90S)
#
# Rev. 6: Die Zapfenschraube kommt von unten, oben hält eine Stoppmutter. Bis
# Rev. 5 steckte sie von oben in einer normalen Mutter und löste sich nach
# einigen Hüben: PETG unter der Hülse gibt nach, und der Hebel dreht beim
# Vorschieben in Löserichtung. Der Hebel ist gegenüber Rev. 5 unverändert.
#   Hebel        geschlitzte Klemmnabe (M3 quer, direkt auf der Zahnwelle),
#                dünnes Federblatt, Langloch
#   Rohrklemme   Gelenkzapfen oben (M3 + Messinghülse 5×1), Klemmschraube
#                seitlich. Ihre Vorderseite stößt vorne ans Gleitlager: Dieser
#                Anschlag bestimmt die Endlage, nicht der Servo.
#   Referenzkörper (Servo, Lager, Rohr, Zapfen) werden nicht gedruckt.
#
# Beim Start fragt das Skript drei am Aufbau gemessene Maße ab (A, B, C).
#
# Zwei Stellungen (Namen wie in der Firmware):
#   VORNE  = servo_load, Hülse aufgeschoben, Klemme am Lager
#   HINTEN = servo_home, Rohr aus der Trommel, Trommel darf drehen
#
# Lage: Ansicht von oben mit Trommel rechts. Servowelle bei x = y = 0, Schub
# in +X, Rohrachse bei y = -SEITLICH, Z = 0 = Grundplatte. Gebaut VORNE,
# HINTEN liegt als ausgeblendete Kopie in der Baugruppe.
#
# Alle übrigen Maße stehen im Block MASSE. Live im Parameter-Dialog änderbar sind
# nur welle_d, spiel_nabe, rohr_d, spiel_gleit und zapfen_loch_d. Alles andere:
# Wert im Block ändern und Skript neu ausführen.
#
# Daneben gehört die gleichnamige .manifest-Datei.

import adsk.core, adsk.fusion, traceback, math, re

SKRIPT_NAME = 'Huelsenschieber_Kurbel'   # = Dateiname des Skripts
REVISION = 6                             # bei jeder Änderung hochzählen

# ============================== MASSE (mm) ==================================
# [?] = Datenblatt-/Schätzwert, am eigenen Teil mit dem Messschieber prüfen.

# --- Einbaulage (gemessen) ---
SEITLICH = 28.0             # Servowelle -> Rohrachse, quer zum Rohr
LAGER_HINTEN = 25.0         # Servowelle -> hintere Kante Gleitlager, entlang des Rohrs
LAGER_L = 12.0              # Länge Gleitlager
TROMMEL_AB_LAGER = 22.0     # hintere Lagerkante -> Trommelrand
ROHR_D = 5.0                # Außen-Ø Messingrohr (muss ins Gleitlager passen)
LAGER_D = 13.0              # [?] Außen-Ø Lagerbund (nur Kollisionsprüfung)

# --- Wird beim Start abgefragt (hier stehen nur die Vorgaben) ---
WELLE_OBEN = None           # A: Oberseite Zahnwelle über der Grundplatte
KLEMME_OBEN = 47.5          # B: Oberseite Rohrklemme über der Grundplatte
WELLE_D = 4.8               # C: Zahnwelle über die Zähne, je nach Hersteller 4,6-4,9

# --- Hub ---
TIEFE_VORNE = 30.0          # so weit steht die Rohrspitze VORNE in der Trommel
RESERVE_HINTEN = 3.0        # so weit steht sie HINTEN vor der Trommel
HUB_MAX = 38.0              # dafür reicht das Langloch (Hub = Servowinkel)

# --- Passungen (werden als User-Parameter angelegt) ---
SPIEL_GLEIT = 0.2           # diametral: Rohr in der Klemme (verschiebbar)
ZAPFEN_LOCH_D = 3.2         # M3 im Dach der Klemme

# --- Gelenkzapfen: M3 von unten, darauf Messinghülse 5×1, U-Scheibe, Stoppmutter ---
HUELSE_D = 5.0
HEBEL_SPIEL_Z = 0.3         # Hülse länger als der Hebel dick ist
U_SCHEIBE_T = 0.5
U_SCHEIBE_D = 7.0
STOPPMUTTER_H = 4.0         # M3 DIN 985
SCHRAUBE_D = 3.0
KOPF_D = 5.5                # M3 DIN 912
KOPF_T = 3.0
ZAPFEN_SCHRAUBE_L = 12.0    # M3×16 geht auch, M3×10 erreicht den Kunststoffring nicht
ZAPFEN_DACH = 1.7           # zwischen Messinghülse und Schraubenkopf
SCHACHT_D = 6.4             # für den Schraubenkopf, von unten bis unters Dach

# --- Hebel ---
HEBEL_T = 5.0
LANGLOCH_SPIEL = 0.2        # Langlochbreite = Hülse + Spiel
LANGLOCH_RESERVE = 0.8      # an beiden Enden
KOPF_WAND = 2.8             # Wand um das Langloch
BLATT_B = 2.4               # Federblatt: dünner = weicher
UEBERFAHRT = 3.0            # Grad, die der Servo VORNE weiterfährt
E_MODUL = 2000.0            # N/mm², PETG (für die Kraftabschätzung)

# --- Klemmnabe (M3×10 bis M3×16 + Mutter) ---
NABE_SPIEL = 0.1            # diametral; Löcher drucken etwas enger, die Schraube klemmt
EINGRIFF = 3.0              # so tief steckt die Zahnwelle in der Nabe
NABE_B = 16.0               # quer zum Hebel
NABE_SCHLITZ = 1.2          # geht bei zu festem Anziehen zu und stützt die Nabe ab
NABE_SCHARNIER = 3.2        # Wand gegenüber vom Schlitz, biegt sich beim Klemmen
NABE_SCHRAUBE_X = 5.5       # Wellenmitte -> Klemmschraube
NABE_BODEN = 1.0            # unter der Muttertasche
NABE_KOPF_Y = 4.0           # Wellenmitte -> Auflage Schraubenkopf
NABE_MUTTER_Y = 3.5         # Wellenmitte -> Auflage Mutter
KOPF_TASCHE = 6.0           # Breite der Tasche für den Schraubenkopf

# --- Rohrklemme ---
KLEMME_L = 12.0             # entlang des Rohrs
ZAPFEN_VORNE = 4.5          # Zapfen hinter der Anschlagfläche
KLEMMSCHRAUBE_VORNE = 8.0   # Klemmschraube hinter der Anschlagfläche
KLEMME_SERVOSEITE = 6.0     # Rohrachse -> Seitenfläche beim Servo
KLEMME_OBERHALB = 7.5       # Rohrachse -> Oberseite; nicht ändern, sonst passt der Hebel nicht
KLEMME_UNTEN = 4.5          # Rohrachse -> Unterseite
WAND_SCHACHT = 0.5          # zwischen Schacht und seitlicher Muttertasche
WAND_AUSSEN = 2.5           # außen vor der Muttertasche; dünner gibt sie unter der Mutter nach
MUTTER_SW = 5.5             # M3 DIN 934
MUTTER_T = 2.4
KLEMMLOCH_D = 3.4

# --- MG90S [?] (nur Referenzkörper und Prüfung) ---
SERVO_L = 22.8
SERVO_B = 12.2
SERVO_GEHAEUSE_H = 22.7
SERVO_WELLE_ENDE = 5.9      # Wellenmitte -> nahes Gehäuseende
SERVO_TURM_D = 11.6         # runder Aufbau um die Welle
SERVO_TURM_H = 5.0
WELLE_FREI = 4.0            # so weit schaut die Zahnwelle aus dem Servo
SERVO_MOMENT = 177.0        # N·mm, 1,8 kg·cm bei 4,8 V
SERVO_KONTAKT = 75          # Servostellung (Grad), in der der Hebel festgeklemmt wird
# ============================================================================

# --- Materialien (Standardblock, in jedem Skript identisch) ------------------
# Eigene Materialien: Name -> (Basis in Bibliothek, Basis-Dichte, Ziel-Dichte) in g/cm³
EIGENE_MATERIALIEN = {
    'PLA':  ('ABS Plastic', 1.06, 1.24),
    'PETG': ('ABS Plastic', 1.06, 1.27),
}

def material_zuweisen(app, design, ziel, name):
    """Setzt das physikalische Material auf `ziel` (BRepBody oder Component)."""
    mat = design.materials.itemByName(name)
    if not mat and name in EIGENE_MATERIALIEN:
        basis_name, d_basis, d_ziel = EIGENE_MATERIALIEN[name]
        basis = _bibliotheksmaterial(app, basis_name)
        if basis:
            mat = design.materials.addByCopy(basis, name)
            prop = adsk.core.FloatProperty.cast(
                mat.materialProperties.itemByName('Density'))
            prop.value *= d_ziel / d_basis      # relativ skalieren, einheitenfrei
    if not mat:
        gefunden = _bibliotheksmaterial(app, name)
        mat = design.materials.addByCopy(gefunden, name) if gefunden else None
    if mat:
        ziel.material = mat
    return mat        # None = nicht gefunden -> Fusion-Default bleibt, kein Abbruch

def _bibliotheksmaterial(app, name):
    """Alle Materialbibliotheken durchsuchen: erst exakter Name, dann Teilstring."""
    libs = app.materialLibraries
    for k in range(libs.count):
        m = libs.item(k).materials.itemByName(name)
        if m:
            return m
    nl = name.lower()
    for k in range(libs.count):
        mats = libs.item(k).materials
        for i in range(mats.count):
            if nl in mats.item(i).name.lower():
                return mats.item(i)
    return None
# -----------------------------------------------------------------------------

# --- Validierung (Standardblock, in jedem Skript identisch) -------------------
def validierungs_bericht(app, design, ui, hinweise=None):
    """Meldet am Skriptende alle Körper mit Masse und Abmessungen per
    messageBox. Scheitert nie – Validierung darf das Skript nicht abbrechen."""
    try:
        zeilen = ['{} (Rev. {})'.format(SKRIPT_NAME, REVISION), '']
        comps = design.allComponents
        for k in range(comps.count):
            comp = comps.item(k)
            for i in range(comp.bRepBodies.count):
                b = comp.bRepBodies.item(i)
                bb = b.boundingBox
                gr = ((bb.maxPoint.x - bb.minPoint.x) * 10,
                      (bb.maxPoint.y - bb.minPoint.y) * 10,
                      (bb.maxPoint.z - bb.minPoint.z) * 10)
                praefix = '' if comps.count == 1 else comp.name + ' > '
                status = '' if b.isLightBulbOn else '  [ausgeblendet]'
                zeilen.append('{}{}: {:.1f} g, {:.0f} x {:.0f} x {:.0f} mm{}'.format(
                    praefix, b.name, b.physicalProperties.mass * 1000,
                    gr[0], gr[1], gr[2], status))
        if hinweise:
            zeilen += [''] + list(hinweise)
        text = re.sub(r'(?<=\d)\.(?=\d)', ',', '\n'.join(zeilen))     # Dezimalkomma
        ui.messageBox(text, 'Validierung')
    except:
        pass
# -----------------------------------------------------------------------------

NEU = adsk.fusion.FeatureOperations.NewBodyFeatureOperation
JOIN = adsk.fusion.FeatureOperations.JoinFeatureOperation
CUT = adsk.fusion.FeatureOperations.CutFeatureOperation


def P(x, y, z=0.0):
    """Punkt aus mm-Koordinaten (die API rechnet intern in cm)."""
    return adsk.core.Point3D.create(x / 10.0, y / 10.0, z / 10.0)

def vs(ausdruck):
    return adsk.core.ValueInput.createByString(ausdruck)

def vmm(wert_mm):
    return adsk.core.ValueInput.createByReal(wert_mm / 10.0)


def komma(wert):
    return '' if wert is None else '{:g}'.format(wert).replace('.', ',')

def mass_abfragen(ui, name, text, vorgabe, kleinst, groesst):
    """Eingabefenster für ein Maß in mm, mit Komma oder Punkt. None = abgebrochen."""
    feld = komma(vorgabe)
    frage = text
    while True:
        feld, abgebrochen = ui.inputBox(frage, 'Maß ' + name, feld)
        if abgebrochen:
            return None
        try:
            wert = float(feld.lower().replace('mm', '').replace(',', '.'))
        except ValueError:
            wert = None
        if wert is not None and kleinst <= wert <= groesst:
            return wert
        frage = '{}\nBitte eine Zahl zwischen {} und {} eingeben.'.format(
            text, komma(kleinst), komma(groesst))


def aufbau_abfragen(ui):
    """Fragt A, B und C ab und trägt sie in den Block MASSE ein. False = abgebrochen."""
    global WELLE_OBEN, KLEMME_OBEN, WELLE_D
    a = mass_abfragen(ui, 'A', 'Oberseite der Zahnwelle über der Grundplatte, in mm:',
                      WELLE_OBEN, 15, 60)
    if a is None:
        return False
    b = mass_abfragen(ui, 'B', 'Oberseite der Rohrklemme über der Grundplatte, in mm:',
                      KLEMME_OBEN, 30, 70)
    if b is None:
        return False
    c = mass_abfragen(ui, 'C', 'Durchmesser der Zahnwelle über die Zähne, in mm:',
                      WELLE_D, 4.3, 5.3)
    if c is None:
        return False
    WELLE_OBEN, KLEMME_OBEN, WELLE_D = a, b, c
    return True


def geometrie():
    """Alle abgeleiteten Lagen (mm). Hängen an den MASSE-Konstanten,
    nicht live an den User-Parametern."""
    g = {}
    g['y_rohr'] = -SEITLICH
    g['hub'] = TIEFE_VORNE + RESERVE_HINTEN

    # Zapfenlage entlang des Rohrs; Hebelwinkel 0 = quer zum Rohr, + = Richtung Trommel
    g['s_vorne'] = LAGER_HINTEN - ZAPFEN_VORNE
    g['s_hinten'] = g['s_vorne'] - g['hub']
    g['w_vorne'] = math.degrees(math.atan2(g['s_vorne'], SEITLICH))
    g['w_hinten'] = math.degrees(math.atan2(g['s_hinten'], SEITLICH))
    s_max = max(abs(g['s_vorne']), abs(g['s_vorne'] - HUB_MAX))
    g['r_min'] = SEITLICH - LANGLOCH_RESERVE
    g['r_max'] = math.hypot(s_max, SEITLICH) + LANGLOCH_RESERVE

    # Höhen der Klemme, von der gemessenen Oberseite nach unten
    g['z_kl_o'] = KLEMME_OBEN
    g['z_rohr'] = g['z_kl_o'] - KLEMME_OBERHALB
    g['z_kl_u'] = g['z_rohr'] - KLEMME_UNTEN
    g['z_dach_u'] = g['z_kl_o'] - ZAPFEN_DACH        # hier liegt der Schraubenkopf an
    g['huelse_l'] = HEBEL_T + HEBEL_SPIEL_Z

    # Klemme von oben: Vorderseite = Anschlag am Gleitlager
    g['x_kl_1'] = LAGER_HINTEN
    g['x_kl_0'] = LAGER_HINTEN - KLEMME_L
    g['x_ks'] = LAGER_HINTEN - KLEMMSCHRAUBE_VORNE
    g['y_kl_servo'] = g['y_rohr'] + KLEMME_SERVOSEITE
    g['y_mut_1'] = g['y_rohr'] - SCHACHT_D / 2.0 - WAND_SCHACHT
    g['y_mut_0'] = g['y_mut_1'] - MUTTER_T - 0.3
    g['y_kl_aussen'] = g['y_mut_0'] - WAND_AUSSEN
    g['mut_b'] = MUTTER_SW + 0.2
    g['mut_ecke'] = MUTTER_SW / math.sqrt(3.0) + 0.1

    # Hebel: Arm liegt über der Klemme, Nabe reicht bis zur Zahnwelle hinunter
    g['z_arm_u'] = g['z_kl_o'] + HEBEL_SPIEL_Z / 2.0
    g['z_arm_o'] = g['z_arm_u'] + HEBEL_T
    g['z_nabe_u'] = WELLE_OBEN - EINGRIFF
    g['z_turm_o'] = WELLE_OBEN - WELLE_FREI
    g['nabe_loch'] = WELLE_D + NABE_SPIEL
    g['x_nabe_0'] = -(NABE_SCHRAUBE_X + KOPF_TASCHE / 2.0 + 1.5)
    g['x_nabe_1'] = g['nabe_loch'] / 2.0 + NABE_SCHARNIER
    g['nabe_r'] = math.hypot(g['x_nabe_0'], NABE_B / 2.0)      # Schwenkradius
    g['z_nabe_schraube'] = g['z_nabe_u'] + NABE_BODEN + g['mut_ecke']
    g['kopf_b'] = HUELSE_D + LANGLOCH_SPIEL + 2.0 * KOPF_WAND
    g['x_kopf_0'] = g['r_min'] - g['kopf_b'] / 2.0

    # Rohr
    g['rohr_vorne'] = LAGER_HINTEN + TROMMEL_AB_LAGER + TIEFE_VORNE
    g['rohr_hinten'] = g['x_kl_0'] - 6.0
    g['rohr_l'] = g['rohr_vorne'] - g['rohr_hinten']

    # Federblatt: Andruck am Anschlag, wenn der Servo UEBERFAHRT weiterfährt
    r = math.hypot(g['s_vorne'], SEITLICH)
    a0, a1 = g['x_nabe_1'], g['x_kopf_0']
    ei = E_MODUL * HEBEL_T * BLATT_B ** 3 / 12.0
    kraft = r * math.radians(UEBERFAHRT) * 3.0 * ei / ((r - a0) ** 3 - (r - a1) ** 3)
    g['andruck'] = kraft * SEITLICH / r              # Anteil entlang des Rohrs
    g['moment_vorne'] = kraft * r

    # Reibwert, ab dem das Rohr im Lager klemmt (Querkraft + Höhenversatz)
    h = (g['z_arm_u'] + g['z_arm_o']) / 2.0 - g['z_rohr']
    mu = 9.0
    for i in range(101):
        s = g['s_vorne'] - g['hub'] * i / 100.0
        a = LAGER_HINTEN - s
        t = abs(s) / SEITLICH
        v = h / LAGER_L
        summe = (math.hypot(t * (a + LAGER_L) / LAGER_L, v)
                 + math.hypot(t * a / LAGER_L, v))
        mu = min(mu, 1.0 / summe)
    g['mu_grenze'] = mu

    # Servowinkel, wenn der Hebel bei SERVO_KONTAKT am Anschlag festgeklemmt wird
    g['servo_load'] = SERVO_KONTAKT + int(round(UEBERFAHRT))
    g['servo_home'] = SERVO_KONTAKT - int(round(g['w_vorne'] - g['w_hinten']))

    w = []
    if g['hub'] > HUB_MAX:
        w.append('WARNUNG: Hub {:.0f} mm größer als HUB_MAX – Langloch zu kurz'.format(g['hub']))
    if g['mu_grenze'] < 0.2:
        w.append('WARNUNG: Rohr klemmt schon ab Reibwert {:.2f}'.format(g['mu_grenze']))
    if g['moment_vorne'] > 0.8 * SERVO_MOMENT:
        w.append('WARNUNG: Federblatt zu steif, Servo braucht vorne {:.0f} N·mm'.format(g['moment_vorne']))
    if g['z_arm_u'] < g['z_rohr'] + LAGER_D / 2.0 + 0.5:
        w.append('WARNUNG: Hebel streift evtl. den Lagerbund')
    if SEITLICH - KLEMME_SERVOSEITE - g['nabe_r'] < 1.0:
        w.append('WARNUNG: Nabe streift die Rohrklemme')
    if g['z_nabe_schraube'] + g['mut_ecke'] + 1.0 > g['z_arm_o']:
        w.append('WARNUNG: Zahnwelle zu hoch für diesen Hebel – Maße A und B prüfen')
    if g['z_nabe_u'] < g['z_turm_o'] + 0.3:
        w.append('WARNUNG: Nabe streift den Servo – EINGRIFF kleiner wählen')
    if g['z_dach_u'] - KOPF_T < g['z_rohr'] + ROHR_D / 2.0 + 0.2:
        w.append('WARNUNG: Kopf der Zapfenschraube stößt aufs Rohr')
    if ZAPFEN_SCHRAUBE_L < ZAPFEN_DACH + g['huelse_l'] + U_SCHEIBE_T + STOPPMUTTER_H:
        w.append('WARNUNG: Zapfenschraube zu kurz für die Stoppmutter')
    if g['rohr_vorne'] - g['hub'] < LAGER_HINTEN + LAGER_L:
        w.append('WARNUNG: Rohr verlässt HINTEN das Gleitlager')
    g['warnungen'] = w
    return g


def parameter_anlegen(design):
    up = design.userParameters
    up.add('welle_d', vs('{} mm'.format(WELLE_D)), 'mm', 'Zahnwelle über die Zähne (Maß C)')
    up.add('spiel_nabe', vs('{} mm'.format(NABE_SPIEL)), 'mm', 'Klemmnabe, diametral')
    up.add('rohr_d', vs('{} mm'.format(ROHR_D)), 'mm', 'Außen-Ø Messingrohr (gemessen)')
    up.add('spiel_gleit', vs('{} mm'.format(SPIEL_GLEIT)), 'mm',
           'Gleitpassung, diametral (Rohr in der Klemme)')
    up.add('zapfen_loch_d', vs('{} mm'.format(ZAPFEN_LOCH_D)), 'mm', 'M3-Loch im Dach der Klemme')


def komponente(root, name):
    occ = root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    occ.component.name = name          # NICHT occ.name (abgeleitet, ':1')
    return occ

def skizze(comp, name, ebene=None):
    sk = comp.sketches.add(ebene if ebene is not None else comp.xYConstructionPlane)
    sk.name = name
    return sk

def alle_profile(sk):
    coll = adsk.core.ObjectCollection.create()
    for i in range(sk.profiles.count):
        coll.add(sk.profiles.item(i))
    return coll

def rechteck(sk, x0, y0, x1, y1):
    return sk.sketchCurves.sketchLines.addTwoPointRectangle(P(x0, y0), P(x1, y1))

def stadion(sk, x0, x1, y, b):
    """Langloch entlang X: Bogenmittelpunkte bei x0 und x1, Breite b (mm)."""
    r = b / 2.0
    linien = sk.sketchCurves.sketchLines
    boegen = sk.sketchCurves.sketchArcs
    linien.addByTwoPoints(P(x0, y - r), P(x1, y - r))
    linien.addByTwoPoints(P(x1, y + r), P(x0, y + r))
    boegen.addByCenterStartSweep(P(x1, y), P(x1, y - r), math.pi)
    boegen.addByCenterStartSweep(P(x0, y), P(x0, y + r), math.pi)

def kreis(sk, p, d, ausdruck=None):
    """Kreis um Skizzenpunkt p (Point3D in cm), Ø d in mm. Mit `ausdruck`
    hängt der Durchmesser live am User-Parameter (Mittelpunkt fixiert)."""
    c = sk.sketchCurves.sketchCircles.addByCenterRadius(p, d / 20.0)
    if ausdruck:
        c.centerSketchPoint.isFixed = True
        dim = sk.sketchDimensions.addDiameterDimension(
            c, adsk.core.Point3D.create(p.x + d / 20.0 + 0.3, p.y + d / 20.0 + 0.3, 0))
        dim.parameter.expression = ausdruck
    return c

def extrude_z(comp, sk, z0, h, op, koerper=None):
    """Alle Profile einer XY-Skizze von Höhe z0 aus um h in +Z extrudieren (mm)."""
    feats = comp.features.extrudeFeatures
    ext_in = feats.createInput(alle_profile(sk), op)
    if z0 != 0:
        ext_in.startExtent = adsk.fusion.OffsetStartDefinition.create(vmm(z0))
    ext_in.setOneSideExtent(
        adsk.fusion.DistanceExtentDefinition.create(vmm(h)),
        adsk.fusion.ExtentDirections.PositiveExtentDirection)
    if koerper is not None:
        ext_in.participantBodies = (koerper if isinstance(koerper, list)
                                    else [koerper])
    return feats.add(ext_in)

def extrude_sym(comp, sk, laenge, op, koerper=None):
    """Alle Profile symmetrisch zur Skizzenebene extrudieren (Gesamtlänge in mm).
    Richtungsunabhängig – für Durchgangsschnitte und das Rohr."""
    feats = comp.features.extrudeFeatures
    ext_in = feats.createInput(alle_profile(sk), op)
    ext_in.setSymmetricExtent(vmm(laenge), True)
    if koerper is not None:
        ext_in.participantBodies = (koerper if isinstance(koerper, list)
                                    else [koerper])
    return feats.add(ext_in)

def cut_durch(comp, sk, koerper):
    return extrude_sym(comp, sk, 400.0, CUT, koerper)

def vieleck(sk, punkte):
    ecken = [P(x, y) for x, y in punkte]
    for i in range(len(ecken)):
        sk.sketchCurves.sketchLines.addByTwoPoints(ecken[i], ecken[(i + 1) % len(ecken)])

def lage(winkel_rad, dx, dy):
    """Matrix: um Z drehen (um den Ursprung), dann in XY verschieben (mm)."""
    m = adsk.core.Matrix3D.create()
    if winkel_rad:
        m.setToRotation(winkel_rad, adsk.core.Vector3D.create(0, 0, 1),
                        adsk.core.Point3D.create(0, 0, 0))
    m.translation = adsk.core.Vector3D.create(dx / 10.0, dy / 10.0, 0)
    return m


# --- Gelenke ------------------------------------------------------------------
def zylinder(body, punkt_mm, achse, radius_mm):
    """Zylinderfläche von body mit Achse durch punkt_mm, parallel zu achse."""
    p = P(*punkt_mm)
    a = adsk.core.Vector3D.create(*achse)
    for i in range(body.faces.count):
        f = body.faces.item(i)
        if f.geometry.surfaceType != adsk.core.SurfaceTypes.CylinderSurfaceType:
            continue
        cyl = adsk.core.Cylinder.cast(f.geometry)
        ax = cyl.axis.copy()
        ax.normalize()
        if abs(abs(ax.dotProduct(a)) - 1.0) > 1e-6:
            continue
        if cyl.origin.vectorTo(p).crossProduct(ax).length > 1e-3:
            continue
        if abs(cyl.radius - radius_mm / 10.0) > 1e-3:
            continue
        return f
    return None

def gelenk(root, occ1, occ2, flaeche, art, name, hinweise):
    """As-Built-Gelenk an der Zylinderachse von `flaeche` (gehört zu occ1).
    Fehler werden gemeldet, brechen das Skript aber nicht ab."""
    try:
        if flaeche is None:
            hinweise.append('Gelenk {}: Zylinderfläche nicht gefunden'.format(name))
            return None
        proxy = flaeche.createForAssemblyContext(occ1)
        geo = None
        for kp in (adsk.fusion.JointKeyPointTypes.MiddleKeyPoint,
                   adsk.fusion.JointKeyPointTypes.CenterKeyPoint,
                   adsk.fusion.JointKeyPointTypes.StartKeyPoint):
            try:
                geo = adsk.fusion.JointGeometry.createByNonPlanarFace(proxy, kp)
                break
            except:
                geo = None
        if geo is None:
            hinweise.append('Gelenk {}: keine Gelenkgeometrie'.format(name))
            return None
        ab_in = root.asBuiltJoints.createInput(occ1, occ2, geo)
        z = adsk.fusion.JointDirections.ZAxisJointDirection   # = Zylinderachse
        if art == 'dreh':
            ab_in.setAsRevoluteJointMotion(z)
        elif art == 'schieb':
            ab_in.setAsSliderJointMotion(z)
        else:
            ab_in.setAsCylindricalJointMotion(z)
        j = root.asBuiltJoints.add(ab_in)
        j.name = name
        return j
    except:
        hinweise.append('Gelenk {} nicht angelegt: {}'.format(
            name, traceback.format_exc().strip().splitlines()[-1]))
        return None
# -----------------------------------------------------------------------------


def servo_bauen(root, g):
    """MG90S-Referenz: Welle am trommelfernen Gehäuseende."""
    occ = komponente(root, 'MG90S_Referenz')
    c = occ.component
    z_geh_o = g['z_turm_o'] - SERVO_TURM_H
    sk = skizze(c, 'Gehaeuse')
    rechteck(sk, -SERVO_WELLE_ENDE, -SERVO_B / 2.0, SERVO_L - SERVO_WELLE_ENDE, SERVO_B / 2.0)
    servo = extrude_z(c, sk, z_geh_o - SERVO_GEHAEUSE_H, SERVO_GEHAEUSE_H, NEU).bodies.item(0)
    servo.name = 'MG90S (Referenz)'
    sk = skizze(c, 'Turm')
    kreis(sk, P(0, 0), SERVO_TURM_D)
    extrude_z(c, sk, z_geh_o - 0.5, SERVO_TURM_H + 0.5, JOIN, servo)
    sk = skizze(c, 'Zahnwelle')
    kreis(sk, P(0, 0), WELLE_D)
    extrude_z(c, sk, g['z_turm_o'] - 0.5, WELLE_FREI + 0.5, JOIN, servo)
    return occ


def lager_bauen(root, g):
    """Gleitlager-Referenz, symmetrisch um den lokalen Ursprung."""
    occ = komponente(root, 'Gleitlager_Referenz')
    c = occ.component
    sk = skizze(c, 'Lagerbund', c.yZConstructionPlane)
    kreis(sk, sk.modelToSketchSpace(P(0, 0, g['z_rohr'])), LAGER_D)
    lager = extrude_sym(c, sk, LAGER_L, NEU).bodies.item(0)
    lager.name = 'Gleitlager (Referenz)'
    sk = skizze(c, 'Lagerbohrung', c.yZConstructionPlane)
    kreis(sk, sk.modelToSketchSpace(P(0, 0, g['z_rohr'])), ROHR_D + 0.1)
    cut_durch(c, sk, lager)
    return occ


def hebel_bauen(root, g):
    """Hebel, lokal entlang +X, Servowelle im Ursprung. Die Nabe ist nach -X
    geschlitzt, eine M3 quer dazu klemmt sie auf die Zahnwelle. Der Kopf liegt
    bei -Y: Das ist eingebaut die Seite weg von der Trommel."""
    occ = komponente(root, 'Hebel')
    c = occ.component
    z_u, z_o = g['z_arm_u'], g['z_arm_o']

    # Nabe über die volle Höhe -> druckt kopfüber ohne Stützen
    xn, x0, yn, f = g['x_nabe_0'], g['x_nabe_1'], NABE_B / 2.0, 1.5
    sk = skizze(c, 'Nabe')
    vieleck(sk, [(xn + f, -yn), (x0 - f, -yn), (x0, f - yn), (x0, yn - f),
                 (x0 - f, yn), (xn + f, yn), (xn, yn - f), (xn, f - yn)])
    hebel = extrude_z(c, sk, g['z_nabe_u'], z_o - g['z_nabe_u'], NEU).bodies.item(0)
    hebel.name = 'Hebel'

    # Federblatt mit Keilen an beiden Enden, 1 mm in Nabe und Kopf hinein
    x1 = g['x_kopf_0']
    b, k = BLATT_B / 2.0, BLATT_B / 2.0 + 2.0
    sk = skizze(c, 'Federblatt')
    vieleck(sk, [(x0 - 1, -k), (x0, -k), (x0 + 2, -b), (x1 - 0.5, -b), (x1 + 1.5, -k), (x1 + 3, -k),
                 (x1 + 3, k), (x1 + 1.5, k), (x1 - 0.5, b), (x0 + 2, b), (x0, k), (x0 - 1, k)])
    extrude_z(c, sk, z_u, HEBEL_T, JOIN, hebel)

    sk = skizze(c, 'Langlochkopf')
    stadion(sk, g['r_min'], g['r_max'], 0.0, g['kopf_b'])
    extrude_z(c, sk, z_u, HEBEL_T, JOIN, hebel)
    sk = skizze(c, 'Langloch')
    stadion(sk, g['r_min'], g['r_max'], 0.0, HUELSE_D + LANGLOCH_SPIEL)
    extrude_z(c, sk, z_u - 1.0, HEBEL_T + 2.0, CUT, hebel)

    sk = skizze(c, 'Langloch_Bauplatte')             # Ausgleich für den Elefantenfuß
    stadion(sk, g['r_min'], g['r_max'], 0.0, HUELSE_D + LANGLOCH_SPIEL + 0.6)
    extrude_z(c, sk, z_o - 0.4, 1.4, CUT, hebel)

    # Klemmung: Loch und Schlitz durch die ganze Nabe
    sk = skizze(c, 'Wellenloch')
    kreis(sk, P(0, 0), g['nabe_loch'], 'welle_d + spiel_nabe')
    cut_durch(c, sk, hebel)
    sk = skizze(c, 'Klemmschlitz')
    rechteck(sk, xn - 1.0, -NABE_SCHLITZ / 2.0, 0.0, NABE_SCHLITZ / 2.0)
    cut_durch(c, sk, hebel)

    # Klemmschraube quer dazu, Taschen für Kopf und Mutter von den Seiten
    xs, zs = -NABE_SCHRAUBE_X, g['z_nabe_schraube']
    kb, mb, me = KOPF_TASCHE / 2.0, g['mut_b'] / 2.0, g['mut_ecke']
    sk = skizze(c, 'Klemmschraube', c.xZConstructionPlane)
    kreis(sk, sk.modelToSketchSpace(P(xs, 0, zs)), KLEMMLOCH_D)
    extrude_sym(c, sk, 2.0 * NABE_B, CUT, hebel)
    sk = skizze(c, 'Kopftasche')
    rechteck(sk, xs - kb, -yn - 1.0, xs + kb, -NABE_KOPF_Y)
    extrude_z(c, sk, zs - kb, KOPF_TASCHE, CUT, hebel)
    sk = skizze(c, 'Muttertasche')
    rechteck(sk, xs - mb, NABE_MUTTER_Y, xs + mb, yn + 1.0)
    extrude_z(c, sk, zs - me, 2.0 * me, CUT, hebel)
    return occ, hebel


def schieber_bauen(root, g):
    """Rohrklemme + Rohr + Zapfen. Der lokale Ursprung liegt in Rohrmitte (x)
    und in der Mitte des Klemmschraubenlochs (y): So sind Rohr und Querloch
    symmetrisch extrudierbar, unabhängig von der Ebenenrichtung."""
    occ = komponente(root, 'Schieber')
    c = occ.component
    ox = (g['rohr_vorne'] + g['rohr_hinten']) / 2.0
    y_loch_0, y_loch_1 = g['y_kl_aussen'] - 1.0, g['y_rohr']
    oy = (y_loch_0 + y_loch_1) / 2.0
    x0, x1 = g['x_kl_0'] - ox, g['x_kl_1'] - ox
    xz, xs = g['s_vorne'] - ox, g['x_ks'] - ox
    yr = g['y_rohr'] - oy
    mb, me = g['mut_b'] / 2.0, g['mut_ecke']

    sk = skizze(c, 'Rohrklemme')
    rechteck(sk, x0, g['y_kl_aussen'] - oy, x1, g['y_kl_servo'] - oy)
    klemme = extrude_z(c, sk, g['z_kl_u'], g['z_kl_o'] - g['z_kl_u'], NEU).bodies.item(0)
    klemme.name = 'Rohrklemme'

    sk = skizze(c, 'Rohrbohrung', c.yZConstructionPlane)
    kreis(sk, sk.modelToSketchSpace(P(0, yr, g['z_rohr'])), ROHR_D + SPIEL_GLEIT, 'rohr_d + spiel_gleit')
    cut_durch(c, sk, klemme)

    # Gelenkzapfen: Schacht für den Schraubenkopf von unten, Loch durchs Dach.
    # Das eingeschobene Rohr versperrt der Schraube danach den Weg nach unten.
    sk = skizze(c, 'Schacht_Zapfen')
    kreis(sk, P(xz, yr), SCHACHT_D)
    extrude_z(c, sk, g['z_kl_u'] - 1.0, g['z_dach_u'] - g['z_kl_u'] + 1.0, CUT, klemme)
    sk = skizze(c, 'Loch_Zapfen')
    kreis(sk, P(xz, yr), ZAPFEN_LOCH_D, 'zapfen_loch_d')
    extrude_z(c, sk, g['z_dach_u'] - 1.0, ZAPFEN_DACH + 2.0, CUT, klemme)

    # Klemmschraube von außen aufs Rohr: Muttertasche von hinten, Querloch
    sk = skizze(c, 'Mutter_Klemmschraube')
    rechteck(sk, x0 - 1.0, g['y_mut_0'] - oy, xs + me, g['y_mut_1'] - oy)
    extrude_z(c, sk, g['z_rohr'] - mb, g['mut_b'], CUT, klemme)
    sk = skizze(c, 'Loch_Klemmschraube', c.xZConstructionPlane)
    kreis(sk, sk.modelToSketchSpace(P(xs, 0, g['z_rohr'])), KLEMMLOCH_D)
    extrude_sym(c, sk, y_loch_1 - y_loch_0, CUT, klemme)

    # Referenzen: Rohr, Zapfenschraube, darauf Messinghülse, Scheibe und Stoppmutter
    sk = skizze(c, 'Messingrohr', c.yZConstructionPlane)
    kreis(sk, sk.modelToSketchSpace(P(0, yr, g['z_rohr'])), ROHR_D)
    rohr = extrude_sym(c, sk, g['rohr_l'], NEU).bodies.item(0)
    rohr.name = 'Messingrohr (Referenz)'
    sk = skizze(c, 'Zapfenhuelse')
    kreis(sk, P(xz, yr), HUELSE_D)
    huelse = extrude_z(c, sk, g['z_kl_o'], g['huelse_l'], NEU).bodies.item(0)
    huelse.name = 'Messinghuelse (Referenz)'
    z = g['z_kl_o'] + g['huelse_l']
    sk = skizze(c, 'Zapfenscheibe')
    kreis(sk, P(xz, yr), U_SCHEIBE_D)
    mutter = extrude_z(c, sk, z, U_SCHEIBE_T, NEU).bodies.item(0)
    mutter.name = 'Stoppmutter (Referenz)'
    z += U_SCHEIBE_T
    r = MUTTER_SW / math.sqrt(3.0)
    sk = skizze(c, 'Stoppmutter')
    vieleck(sk, [(xz + r * math.cos(math.radians(60 * i)), yr + r * math.sin(math.radians(60 * i)))
                 for i in range(6)])
    extrude_z(c, sk, z - 0.1, STOPPMUTTER_H + 0.1, JOIN, mutter)
    for koerper in (huelse, mutter):
        sk = skizze(c, 'Innenloch')
        kreis(sk, P(xz, yr), SCHRAUBE_D)
        extrude_z(c, sk, g['z_kl_o'] - 1.0, 20.0, CUT, koerper)
    sk = skizze(c, 'Zapfenkopf')
    kreis(sk, P(xz, yr), KOPF_D)
    schraube = extrude_z(c, sk, g['z_dach_u'] - KOPF_T, KOPF_T, NEU).bodies.item(0)
    schraube.name = 'Zapfenschraube (Referenz)'
    sk = skizze(c, 'Zapfenschaft')
    kreis(sk, P(xz, yr), SCHRAUBE_D)
    extrude_z(c, sk, g['z_dach_u'] - 0.1, ZAPFEN_SCHRAUBE_L + 0.1, JOIN, schraube)
    return occ, rohr, ox, oy, yr


def run(context):
    ui = None
    try:
        app = adsk.core.Application.get()
        ui = app.userInterface

        # 1) Maße abfragen, dann neues Dokument — nie ins aktive Dokument bauen
        if not aufbau_abfragen(ui):
            return
        doc = app.documents.add(
            adsk.core.DocumentTypes.FusionDesignDocumentType)
        try:
            doc.name = '{}_r{}'.format(SKRIPT_NAME, REVISION)   # rein kosmetisch
        except RuntimeError:
            pass

        design = adsk.fusion.Design.cast(app.activeProduct)
        design.designType = adsk.fusion.DesignTypes.ParametricDesignType
        root = design.rootComponent

        parameter_anlegen(design)
        g = geometrie()
        hinweise = []

        # 2) Teile
        occ_servo = servo_bauen(root, g)
        occ_lager = lager_bauen(root, g)
        occ_hebel, hebel = hebel_bauen(root, g)
        occ_schieber, rohr, ox, oy, yr = schieber_bauen(root, g)

        # 3) Materialien
        for occ in (occ_servo, occ_lager, occ_hebel, occ_schieber):
            comp = occ.component
            for i in range(comp.bRepBodies.count):
                b = comp.bRepBodies.item(i)
                if b.name.startswith('Messing'):
                    material_zuweisen(app, design, b, 'Brass')
                elif b.name.startswith(('Zapfenschraube', 'Stoppmutter')):
                    material_zuweisen(app, design, b, 'Steel')
                elif '(Referenz)' in b.name:
                    material_zuweisen(app, design, b, 'ABS Plastic')
                else:
                    material_zuweisen(app, design, b, 'PETG')

        # 4) Stellung VORNE; Hebelwinkel 0 = quer zum Rohr = -90° im Modell
        w_v = math.radians(g['w_vorne'] - 90.0)
        w_h = math.radians(g['w_hinten'] - 90.0)
        occ_lager.transform2 = lage(0.0, LAGER_HINTEN + LAGER_L / 2.0, g['y_rohr'])
        occ_hebel.transform2 = lage(w_v, 0.0, 0.0)
        occ_schieber.transform2 = lage(0.0, ox, oy)
        if design.snapshots.hasPendingSnapshot:
            design.snapshots.add()

        # 5) Stellung HINTEN als ausgeblendete Kopie
        for occ, m in ((occ_hebel, lage(w_h, 0.0, 0.0)),
                       (occ_schieber, lage(0.0, ox - g['hub'], oy))):
            kopie = root.occurrences.addExistingComponent(occ.component, m)
            kopie.isLightBulbOn = False

        # 6) Gelenke (Hebel und Schieber einzeln beweglich)
        occ_servo.isGrounded = True
        occ_lager.isGrounded = True
        gelenk(root, occ_hebel, occ_servo,
               zylinder(hebel, (0, 0, 0), (0, 0, 1), g['nabe_loch'] / 2.0),
               'dreh', 'Hebel', hinweise)
        gelenk(root, occ_schieber, occ_lager,
               zylinder(rohr, (0, yr, g['z_rohr']), (1, 0, 0), ROHR_D / 2.0),
               'schieb', 'Rohr_Gleitlager', hinweise)

        # 7) Bericht
        app.activeViewport.fit()
        validierungs_bericht(app, design, ui, hinweise=g['warnungen'] + hinweise + [
            'Gebaut mit A = {:g}, B = {:g}, C = {:g} mm'.format(WELLE_OBEN, KLEMME_OBEN, WELLE_D),
            'Neu gegenüber Rev. 5: nur die Rohrklemme. Druck: auf der Anschlagfläche stehend '
            '(offene Muttertasche nach oben), ohne Stützen, 4 Wände. Der Hebel aus Rev. 5 passt weiter',
            'Falls du den Hebel auch druckst: kopfüber (Klemmnabe nach oben), ohne Stützen, 4 Wände',
            'Klemmnabe: M3×10 (bis M3×16) + Mutter M3. Die Zahnwelle muss mindestens '
            '{:.1f} mm aus dem Servo schauen'.format(EINGRIFF + 0.5),
            'Zapfen (vor dem Einschieben des Rohrs): M3×{:.0f} von unten durch den Schacht, darauf '
            'Messinghülse 5×1 × {:.1f} mm, Hebel, U-Scheibe, Stoppmutter M3'.format(
                ZAPFEN_SCHRAUBE_L, g['huelse_l']),
            'Rohr: Klemmschraube M3×8 oder M3×10 + Mutter M3, von außen aufs Rohr (M3×6 ist zu kurz)',
            'Servo: servo_home {}, servo_load {}. Hebel bei servo {} festklemmen, '
            'Rohrklemme dabei am Gleitlager'.format(
                g['servo_home'], g['servo_load'], SERVO_KONTAKT),
            'Hub {:.0f} mm: Rohrspitze VORNE {:.0f} mm in der Trommel, HINTEN {:.0f} mm davor'.format(
                g['hub'], TIEFE_VORNE, RESERVE_HINTEN),
            'Andruck am Anschlag ca. {:.1f} N (Servo {:.0f} von {:.0f} N·mm); '
            'Rohr klemmt erst ab Reibwert {:.2f}'.format(
                g['andruck'], g['moment_vorne'], SERVO_MOMENT, g['mu_grenze']),
            'Messingrohr Ø{:.0f}: mindestens {:.0f} mm lang zuschneiden'.format(ROHR_D, g['rohr_l']),
            'Nicht drucken: alles mit (Referenz). Ausgeblendete Kopien = Stellung HINTEN',
        ])

    except:
        if ui:
            ui.messageBox('Skript fehlgeschlagen:\n{}'.format(
                traceback.format_exc()))
