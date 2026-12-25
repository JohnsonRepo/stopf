# Huelsenschieber_Kurbel.py — Hülsenschieber: Langlochhebel + Rohrklemme (SG90)
#
# Rev. 4: ersetzt Kurbelscheibe und Pleuel. Deren Pleuel stand hinten bis 69°
# schräg zum Rohr, das hätte im Gleitlager geklemmt.
#   Hebel        sitzt auf dem Doppelarm-Horn, dünnes Federblatt, Langloch
#   Rohrklemme   Gelenkzapfen oben (M3 + Messinghülse 5×1), Klemmschraube
#                seitlich. Ihre Vorderseite stößt vorne ans Gleitlager: Dieser
#                Anschlag bestimmt die Endlage, nicht der Servo.
#   Referenzkörper (Servo, Horn, Lager, Rohr, Zapfen) werden nicht gedruckt.
#
# Zwei Stellungen (Namen wie in der Firmware):
#   VORNE  = servo_load, Hülse aufgeschoben, Klemme am Lager
#   HINTEN = servo_home, Rohr aus der Trommel, Trommel darf drehen
#
# Lage: Ansicht von oben mit Trommel rechts. Servowelle bei x = y = 0, Schub
# in +X, Rohrachse bei y = -SEITLICH, Z = 0 = Grundplatte. Gebaut VORNE,
# HINTEN liegt als ausgeblendete Kopie in der Baugruppe.
#
# Alle Maße stehen im Block MASSE. Live im Parameter-Dialog änderbar sind nur
# rohr_d, spiel_gleit und zapfen_loch_d. Alles andere: Wert im Block ändern und
# Skript neu ausführen.
#
# Daneben gehört die gleichnamige .manifest-Datei.

import adsk.core, adsk.fusion, traceback, math

SKRIPT_NAME = 'Huelsenschieber_Kurbel'   # = Dateiname des Skripts
REVISION = 4                             # bei jeder Änderung hochzählen

# ============================== MASSE (mm) ==================================
# [?] = Datenblatt-/Schätzwert, am eigenen Teil mit dem Messschieber prüfen.

# --- Einbaulage (gemessen) ---
SEITLICH = 28.0             # Servowelle -> Rohrachse, quer zum Rohr
LAGER_HINTEN = 25.0         # Servowelle -> hintere Kante Gleitlager, entlang des Rohrs
LAGER_L = 12.0              # Länge Gleitlager
TROMMEL_AB_LAGER = 22.0     # hintere Lagerkante -> Trommelrand
ROHR_Z = 40.0               # Rohrachse über der Grundplatte
HORN_OBEN = 40.0            # [?] Oberseite ORIGINAL-Horn über der Grundplatte
ROHR_D = 5.0                # Außen-Ø Messingrohr (muss ins Gleitlager passen)
LAGER_D = 13.0              # [?] Außen-Ø Lagerbund (nur Kollisionsprüfung)

# --- Hub ---
TIEFE_VORNE = 30.0          # so weit steht die Rohrspitze VORNE in der Trommel
RESERVE_HINTEN = 3.0        # so weit steht sie HINTEN vor der Trommel
HUB_MAX = 38.0              # dafür reicht das Langloch (Hub = Servowinkel)

# --- Passungen (werden als User-Parameter angelegt) ---
SPIEL_GLEIT = 0.2           # diametral: Rohr in der Klemme (verschiebbar)
ZAPFEN_LOCH_D = 3.2         # M3 im Dach der Klemme

# --- Gelenkzapfen: M3×10 + U-Scheibe + Messinghülse 5×1 ---
HUELSE_D = 5.0
HEBEL_SPIEL_Z = 0.3         # Hülse länger als der Hebel dick ist
U_SCHEIBE_T = 0.5
U_SCHEIBE_D = 7.0
KOPF_D = 5.5                # M3 DIN 912
KOPF_T = 3.0
ZAPFEN_SCHRAUBE_L = 10.0

# --- Hebel ---
HEBEL_T = 5.0
LANGLOCH_SPIEL = 0.2        # Langlochbreite = Hülse + Spiel
LANGLOCH_RESERVE = 0.8      # an beiden Enden
KOPF_WAND = 2.8             # Wand um das Langloch
BLATT_B = 2.4               # Federblatt: dünner = weicher
UEBERFAHRT = 3.0            # Grad, die der Servo VORNE weiterfährt
E_MODUL = 2000.0            # N/mm², PETG (für die Kraftabschätzung)

# --- Nabe ---
NABE_WAND = 2.5             # um die Horntasche
HORNSCHRAUBE_D = 2.4        # Durchgang Hornschraube
SCHAFT_D = 5.5              # Zugang für Hornschraube und Schraubendreher
UNTER_KOPF = 1.0            # Material unter dem Kopf der Hornschraube

# --- Rohrklemme ---
KLEMME_L = 12.0             # entlang des Rohrs
ZAPFEN_VORNE = 4.5          # Zapfen hinter der Anschlagfläche
KLEMMSCHRAUBE_VORNE = 6.0   # Klemmschraube hinter der Anschlagfläche
KLEMME_SERVOSEITE = 6.0     # Rohrachse -> Seitenfläche beim Servo
KLEMME_UNTEN = 4.5          # Rohrachse -> Unterseite
WAND_ROHR = 0.8             # zwischen Rohr und Muttertasche
DACH = 1.5                  # über bzw. außen vor der Muttertasche
MUTTER_SW = 5.5             # M3 DIN 934
MUTTER_T = 2.4
KLEMMLOCH_D = 3.4

# --- Doppelarm-Horn [?] ---
HORN_L = 35.0               # Länge Spitze bis Spitze
HORN_NABE_D = 7.5           # Breite an der Nabe
HORN_SPITZE_D = 4.5         # Breite an den Spitzen
HORN_T = 2.0                # Dicke der Arme
HORN_SPIEL = 0.1            # radial, Horntasche

# --- SG90 [?] (nur Referenzkörper) ---
SERVO_L = 22.8
SERVO_B = 12.2
SERVO_GEHAEUSE_H = 22.7
SERVO_WELLE_ENDE = 5.9      # Wellenmitte -> nahes Gehäuseende
SERVO_WELLE_D = 4.8
HORN_LUFT = 1.5             # Hornunterseite -> Gehäuseoberkante
SERVO_MOMENT = 170.0        # N·mm, ca. 1,8 kg·cm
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
        ui.messageBox('\n'.join(zeilen), 'Validierung')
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

    # Höhen der Klemme
    g['z_mut_u'] = ROHR_Z + ROHR_D / 2.0 + WAND_ROHR
    g['mut_t'] = MUTTER_T + 0.3
    g['z_kl_o'] = g['z_mut_u'] + g['mut_t'] + DACH
    g['z_kl_u'] = ROHR_Z - KLEMME_UNTEN
    g['huelse_l'] = HEBEL_T + HEBEL_SPIEL_Z

    # Klemme von oben: Vorderseite = Anschlag am Gleitlager
    g['x_kl_1'] = LAGER_HINTEN
    g['x_kl_0'] = LAGER_HINTEN - KLEMME_L
    g['x_ks'] = LAGER_HINTEN - KLEMMSCHRAUBE_VORNE
    g['y_kl_servo'] = g['y_rohr'] + KLEMME_SERVOSEITE
    g['y_mut_1'] = g['y_rohr'] - ROHR_D / 2.0 - WAND_ROHR
    g['y_mut_0'] = g['y_mut_1'] - g['mut_t']
    g['y_kl_aussen'] = g['y_mut_0'] - DACH
    g['mut_b'] = MUTTER_SW + 0.2
    g['mut_ecke'] = MUTTER_SW / math.sqrt(3.0) + 0.1

    # Hebel: Arm liegt über der Klemme, Nabe reicht bis zum Horn hinunter
    g['z_arm_u'] = g['z_kl_o'] + HEBEL_SPIEL_Z / 2.0
    g['z_arm_o'] = g['z_arm_u'] + HEBEL_T
    g['taschen_t'] = HORN_T - 0.3                    # Nabe 0,3 über Hornunterseite
    g['z_nabe_u'] = HORN_OBEN - g['taschen_t']
    g['z_kopf_auflage'] = HORN_OBEN + UNTER_KOPF
    g['z_servo_o'] = HORN_OBEN - HORN_T - HORN_LUFT
    g['nabe_b'] = HORN_NABE_D + 2.0 * NABE_WAND
    g['nabe_r'] = HORN_L / 2.0 + NABE_WAND           # Schwenkradius der Querarme
    g['kopf_b'] = HUELSE_D + LANGLOCH_SPIEL + 2.0 * KOPF_WAND
    g['x_kopf_0'] = g['r_min'] - g['kopf_b'] / 2.0

    # Rohr
    g['rohr_vorne'] = LAGER_HINTEN + TROMMEL_AB_LAGER + TIEFE_VORNE
    g['rohr_hinten'] = g['x_kl_0'] - 6.0
    g['rohr_l'] = g['rohr_vorne'] - g['rohr_hinten']

    # Federblatt: Andruck am Anschlag, wenn der Servo UEBERFAHRT weiterfährt
    r = math.hypot(g['s_vorne'], SEITLICH)
    a0, a1 = g['nabe_b'] / 2.0, g['x_kopf_0']
    ei = E_MODUL * HEBEL_T * BLATT_B ** 3 / 12.0
    kraft = r * math.radians(UEBERFAHRT) * 3.0 * ei / ((r - a0) ** 3 - (r - a1) ** 3)
    g['andruck'] = kraft * SEITLICH / r              # Anteil entlang des Rohrs
    g['moment_vorne'] = kraft * r

    # Reibwert, ab dem das Rohr im Lager klemmt (Querkraft + Höhenversatz)
    h = (g['z_arm_u'] + g['z_arm_o']) / 2.0 - ROHR_Z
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

    w = []
    if g['hub'] > HUB_MAX:
        w.append('WARNUNG: Hub {:.0f} mm größer als HUB_MAX – Langloch zu kurz'.format(g['hub']))
    if g['mu_grenze'] < 0.2:
        w.append('WARNUNG: Rohr klemmt schon ab Reibwert {:.2f}'.format(g['mu_grenze']))
    if g['moment_vorne'] > 0.8 * SERVO_MOMENT:
        w.append('WARNUNG: Federblatt zu steif, Servo braucht vorne {:.0f} N·mm'.format(g['moment_vorne']))
    if g['z_kl_o'] + HEBEL_SPIEL_Z / 2.0 < ROHR_Z + LAGER_D / 2.0 + 0.5:
        w.append('WARNUNG: Hebel streift evtl. den Lagerbund')
    if SEITLICH - KLEMME_SERVOSEITE - g['nabe_r'] < 1.0:
        w.append('WARNUNG: Nabe streift die Rohrklemme')
    if g['z_nabe_u'] > g['z_arm_u'] - 2.0:
        w.append('WARNUNG: Horn sitzt zu hoch für den Hebel – HORN_OBEN prüfen')
    if g['z_kl_o'] + g['huelse_l'] + U_SCHEIBE_T - ZAPFEN_SCHRAUBE_L < g['z_mut_u'] - 0.05:
        w.append('WARNUNG: Zapfenschraube stößt aufs Rohr')
    if g['rohr_vorne'] - g['hub'] < LAGER_HINTEN + LAGER_L:
        w.append('WARNUNG: Rohr verlässt HINTEN das Gleitlager')
    g['warnungen'] = w
    return g


def parameter_anlegen(design):
    up = design.userParameters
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

def horn_umriss(sk, spiel):
    """SG90-Doppelarm-Horn entlang ±Y: Nabe + 2 Spitzen + Tangenten-Trapeze.
    Die überlappenden Profile werden immer gemeinsam verwendet."""
    rn = HORN_NABE_D / 2.0 + spiel
    rs = HORN_SPITZE_D / 2.0 + spiel
    d = HORN_L / 2.0 - HORN_SPITZE_D / 2.0
    phi = math.asin((rn - rs) / d)          # Winkel der äußeren Tangente
    kreise = sk.sketchCurves.sketchCircles
    linien = sk.sketchCurves.sketchLines
    kreise.addByCenterRadius(P(0, 0), rn / 10.0)
    for s in (1.0, -1.0):
        kreise.addByCenterRadius(P(0, s * d), rs / 10.0)
        ax, ay = rn * math.cos(phi), s * rn * math.sin(phi)
        bx, by = rs * math.cos(phi), s * (d + rs * math.sin(phi))
        ecken = [P(-ax, ay), P(ax, ay), P(bx, by), P(-bx, by)]
        for i in range(4):
            linien.addByTwoPoints(ecken[i], ecken[(i + 1) % 4])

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

def stadion_y(sk, y0, y1, b):
    """Wie stadion(), aber entlang Y durch x = 0."""
    r = b / 2.0
    linien = sk.sketchCurves.sketchLines
    boegen = sk.sketchCurves.sketchArcs
    linien.addByTwoPoints(P(r, y0), P(r, y1))
    linien.addByTwoPoints(P(-r, y1), P(-r, y0))
    boegen.addByCenterStartSweep(P(0, y1), P(r, y1), math.pi)
    boegen.addByCenterStartSweep(P(0, y0), P(-r, y0), math.pi)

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
    """SG90-Referenz: Welle am trommelfernen Gehäuseende."""
    occ = komponente(root, 'SG90_Referenz')
    c = occ.component
    sk = skizze(c, 'Gehaeuse')
    rechteck(sk, -SERVO_WELLE_ENDE, -SERVO_B / 2.0, SERVO_L - SERVO_WELLE_ENDE, SERVO_B / 2.0)
    servo = extrude_z(c, sk, g['z_servo_o'] - SERVO_GEHAEUSE_H, SERVO_GEHAEUSE_H, NEU).bodies.item(0)
    servo.name = 'SG90 (Referenz)'
    sk = skizze(c, 'Welle')
    kreis(sk, P(0, 0), SERVO_WELLE_D)
    extrude_z(c, sk, g['z_servo_o'] - 0.5, HORN_LUFT + 0.5, JOIN, servo)
    return occ


def lager_bauen(root, g):
    """Gleitlager-Referenz, symmetrisch um den lokalen Ursprung."""
    occ = komponente(root, 'Gleitlager_Referenz')
    c = occ.component
    sk = skizze(c, 'Lagerbund', c.yZConstructionPlane)
    kreis(sk, sk.modelToSketchSpace(P(0, 0, ROHR_Z)), LAGER_D)
    lager = extrude_sym(c, sk, LAGER_L, NEU).bodies.item(0)
    lager.name = 'Gleitlager (Referenz)'
    sk = skizze(c, 'Lagerbohrung', c.yZConstructionPlane)
    kreis(sk, sk.modelToSketchSpace(P(0, 0, ROHR_Z)), ROHR_D + 0.1)
    cut_durch(c, sk, lager)
    return occ


def hebel_bauen(root, g):
    """Hebel, lokal entlang +X, Servowelle im Ursprung."""
    occ = komponente(root, 'Hebel')
    c = occ.component
    z_u, z_o = g['z_arm_u'], g['z_arm_o']

    # Nabe über die volle Höhe -> druckt kopfüber ohne Stützen
    sk = skizze(c, 'Nabe')
    y = g['nabe_r'] - g['nabe_b'] / 2.0
    stadion_y(sk, -y, y, g['nabe_b'])
    hebel = extrude_z(c, sk, g['z_nabe_u'], z_o - g['z_nabe_u'], NEU).bodies.item(0)
    hebel.name = 'Hebel'

    # Federblatt mit Keilen an beiden Enden, 1 mm in Nabe und Kopf hinein
    x0, x1 = g['nabe_b'] / 2.0, g['x_kopf_0']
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

    # Horntasche von unten, quer zum Hebel; Hornschraube von oben
    sk = skizze(c, 'Horntasche')
    horn_umriss(sk, HORN_SPIEL)
    extrude_z(c, sk, g['z_nabe_u'], g['taschen_t'], CUT, hebel)
    sk = skizze(c, 'Hornschraube')
    kreis(sk, P(0, 0), HORNSCHRAUBE_D)
    cut_durch(c, sk, hebel)
    sk = skizze(c, 'Hornschraube_Zugang')
    kreis(sk, P(0, 0), SCHAFT_D)
    extrude_z(c, sk, g['z_kopf_auflage'], z_o - g['z_kopf_auflage'] + 1.0, CUT, hebel)

    sk = skizze(c, 'Horn_Referenz')
    horn_umriss(sk, 0.0)
    ext = extrude_z(c, sk, HORN_OBEN - HORN_T, HORN_T, NEU)
    for i in range(ext.bodies.count):
        ext.bodies.item(i).name = 'Horn (Referenz)'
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
    kreis(sk, sk.modelToSketchSpace(P(0, yr, ROHR_Z)), ROHR_D + SPIEL_GLEIT, 'rohr_d + spiel_gleit')
    cut_durch(c, sk, klemme)

    # Gelenkzapfen: Muttertasche von hinten, Loch durchs Dach
    sk = skizze(c, 'Mutter_Zapfen')
    rechteck(sk, x0 - 1.0, yr - mb, xz + me, yr + mb)
    extrude_z(c, sk, g['z_mut_u'], g['mut_t'], CUT, klemme)
    sk = skizze(c, 'Loch_Zapfen')
    kreis(sk, P(xz, yr), ZAPFEN_LOCH_D, 'zapfen_loch_d')
    extrude_z(c, sk, g['z_mut_u'] + 1.0, g['z_kl_o'] - g['z_mut_u'], CUT, klemme)

    # Klemmschraube von außen aufs Rohr: Muttertasche von hinten, Querloch
    sk = skizze(c, 'Mutter_Klemmschraube')
    rechteck(sk, x0 - 1.0, g['y_mut_0'] - oy, xs + me, g['y_mut_1'] - oy)
    extrude_z(c, sk, ROHR_Z - mb, g['mut_b'], CUT, klemme)
    sk = skizze(c, 'Loch_Klemmschraube', c.xZConstructionPlane)
    kreis(sk, sk.modelToSketchSpace(P(xs, 0, ROHR_Z)), KLEMMLOCH_D)
    extrude_sym(c, sk, y_loch_1 - y_loch_0, CUT, klemme)

    # Referenzen: Rohr, Messinghülse, Zapfenschraube
    sk = skizze(c, 'Messingrohr', c.yZConstructionPlane)
    kreis(sk, sk.modelToSketchSpace(P(0, yr, ROHR_Z)), ROHR_D)
    rohr = extrude_sym(c, sk, g['rohr_l'], NEU).bodies.item(0)
    rohr.name = 'Messingrohr (Referenz)'
    sk = skizze(c, 'Zapfenhuelse')
    kreis(sk, P(xz, yr), HUELSE_D)
    extrude_z(c, sk, g['z_kl_o'], g['huelse_l'], NEU).bodies.item(0).name = 'Messinghuelse (Referenz)'
    z = g['z_kl_o'] + g['huelse_l']
    sk = skizze(c, 'Zapfenscheibe')
    kreis(sk, P(xz, yr), U_SCHEIBE_D)
    schraube = extrude_z(c, sk, z, U_SCHEIBE_T, NEU).bodies.item(0)
    schraube.name = 'Zapfenschraube (Referenz)'
    sk = skizze(c, 'Zapfenkopf')
    kreis(sk, P(xz, yr), KOPF_D)
    extrude_z(c, sk, z + U_SCHEIBE_T - 0.1, KOPF_T + 0.1, JOIN, schraube)
    return occ, rohr, ox, oy, yr


def run(context):
    ui = None
    try:
        app = adsk.core.Application.get()
        ui = app.userInterface

        # 1) Neues Dokument — nie ins aktive Dokument bauen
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
                elif b.name.startswith('Zapfenschraube'):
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
               zylinder(hebel, (0, 0, 0), (0, 0, 1), SCHAFT_D / 2.0),
               'dreh', 'Hebel', hinweise)
        gelenk(root, occ_schieber, occ_lager,
               zylinder(rohr, (0, yr, ROHR_Z), (1, 0, 0), ROHR_D / 2.0),
               'schieb', 'Rohr_Gleitlager', hinweise)

        # 7) Bericht
        app.activeViewport.fit()
        validierungs_bericht(app, design, ui, hinweise=g['warnungen'] + hinweise + [
            'Hub {:.0f} mm: Rohrspitze VORNE {:.0f} mm in der Trommel, HINTEN {:.0f} mm davor'.format(
                g['hub'], TIEFE_VORNE, RESERVE_HINTEN),
            'Hebel quer zum Rohr = 0°: VORNE {:.0f}° Richtung Trommel (+{:.0f}° Überfahrt), '
            'HINTEN {:.0f}° davon weg'.format(g['w_vorne'], UEBERFAHRT, -g['w_hinten']),
            'Andruck am Anschlag ca. {:.1f} N (Servo {:.0f} von {:.0f} N·mm); '
            'Rohr klemmt erst ab Reibwert {:.2f}'.format(
                g['andruck'], g['moment_vorne'], SERVO_MOMENT, g['mu_grenze']),
            'Messingrohr Ø{:.0f}: mindestens {:.0f} mm lang zuschneiden'.format(ROHR_D, g['rohr_l']),
            'Zapfen: M3×{:.0f} DIN 912, U-Scheibe, Messinghülse 5×1 × {:.1f} mm, Mutter M3'.format(
                ZAPFEN_SCHRAUBE_L, g['huelse_l']),
            'Klemmschraube: M3×6 oder M3×8 + Mutter M3, von außen aufs Rohr',
            '[?] Vor dem Druck messen: Original-Horn (HORN_*), HORN_OBEN mit aufgestecktem '
            'Original-Horn, LAGER_D',
            'Druck: Hebel kopfüber (Horntasche oben), Klemme auf der Anschlagfläche stehend '
            '(Muttertaschen oben), beide ohne Stützen',
            'Nicht drucken: alles mit (Referenz). Ausgeblendete Kopien = Stellung HINTEN',
        ])

    except:
        if ui:
            ui.messageBox('Skript fehlgeschlagen:\n{}'.format(
                traceback.format_exc()))
