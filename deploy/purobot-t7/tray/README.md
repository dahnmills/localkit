# Bac réutilisable Purobot Crystal (impression 3D)

Généré par `make_tray.py` (paramétrique). Longueur et largeur mesurées (685 × 375 mm) ;
le reste est estimé : ajuster les options puis relancer.

```bash
pip install trimesh manifold3d
python3 make_tray.py --bed 256          # pièces pour Bambu Lab X1 Carbon
python3 make_tray.py --proto 0.35       # mini proto d'une seule pièce
```

## Pièces (X1 Carbon)
- `tray_part1..6.stl` : le bac en 6 pièces, à coller (languettes sous le fond).
- `tray_waste_trap_frame.stl` × 4 et `tray_waste_trap_lid.stl` × 4 : 2 demi-rabats par bout.
  Axe de charnière : filament 1,75 mm. Rondelle acier M8 (Ø16 × 1,6) collée dans le couvercle.

## Orientation et supports (aucun support nécessaire)
- Bac : ouverture vers le haut. Le rebord a un chanfrein dessous ; seules des petites
  zones de pont de 12 mm (sous les languettes) restent, que le slicer gère.
- Cadre de rabat : debout, tel qu'exporté (charnière en haut, dessous à 45°).
- Couvercle : à plat, logement de rondelle vers le haut.

## Réglages conseillés
PETG, buse 0,4, couches 0,2 mm, 4 parois, 5 couches pleines dessus/dessous,
plateau texturé PEI 70-80 °C. Collage : cyanoacrylate + activateur, puis joint
silicone ou époxy dans les angles intérieurs.
