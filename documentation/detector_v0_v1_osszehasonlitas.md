# YOLO11n detektor V0 és V1 összehasonlítása

## Azonos 20 képes teszt

A két projektmodellt ugyanazon a 20 rögzített képen futtattam le. A minták a `test` adathalmazból származnak, 20 különböző UA-DETRAC szekvenciából egy-egy képet tartalmaznak. Mindkét modell 640 px bemeneti méretet használt; a mAP-mérést az Ultralytics 8.4.137 standard validátorával, CPU-n futtattam. A per-képes darabszám összevetéshez confidence 0,25 és NMS IoU 0,70 volt beállítva.

| Mutató | V0 | V1 | V1 − V0 |
|---|---:|---:|---:|
| Precision | 76,71% | 69,17% | −7,54 százalékpont |
| Recall | 61,90% | 69,50% | +7,60 százalékpont |
| mAP50 | 58,74% | 66,26% | +7,52 százalékpont |
| mAP50–95 | 48,07% | 51,75% | +3,68 százalékpont |
| Minden osztály darabszáma pontos, képek | 1/20 (5%) | 0/20 (0%) | −1 minta |

A darabszám-pontosság azt jelenti, hogy egy képen mind a négy kategória előrejelzett darabszáma pontosan megegyezik a címkékkel. Ez a mérés a dobozok pozícióját önmagában nem minősíti; a mAP mutatók használják az IoU alapú lokalizációs egyezést.

## Értelmezés

Ezen a kis, előre rögzített mintán a V1 recallja és mAP értékei magasabbak, precisionje alacsonyabb. A V1 tehát több címkézett objektumot talál meg, de több téves pozitív találatot is adhat. A minden-osztályos pontos darabszámot egy képen sem érte el; a V0 ezt egy mintán teljesítette. Ez alapján a V1 előnye nem egyértelmű minden alkalmazási célra. Ha a cél a minél több objektum megtalálása, a recall növekedése kedvező; ha a téves riasztások visszafogása fontos, a precision esése hátrány.

A 20 kép előzetes, korlátozott méretű mérés. Ne tekintsük a teljes teszthalmaz végső eredményének; kis mintán a metrikák érzékenyek a kiválasztott képekre. A mellékelt mintánkénti CSV-ben szerepelnek az elvárt darabszámok, mindkét modell darabszámai, valamint az egyezés ítélete.

## Korábbi validációs összesítés

A training naplókból korábban közölt validációs értékek V0 esetén 78,82% precision, 68,05% recall, 75,87% mAP50 és 59,56% mAP50–95; V1 esetén 72,40%, 71,50%, 76,40% és 59,80%. Ezek eltérő forrású/epochú validációs adatok, ezért az azonos 20 képes teszt fenti eredményei külön kezelendők.

## Környezet és reprodukálás

- Súlyok: `ai/model/runs/detect/yolo11_detector/weights/best.pt` és `ai/model/runs/detect/yolo11_detector_v1/weights/best.pt`.
- A V1 SHA-256 egyezik a `documentation/detector_v1/model.sha256` állományban rögzített értékkel.
- Futás: `/opt/anaconda3/envs/deep-learning-env/bin/python ai/model/test.py`.
- Összesített mAP tábla: `documentation/detector_v0_v1_summary.csv`.
- Mintánkénti elvárt és előrejelzett darabszám: `documentation/detector_v0_v1_test_samples.csv`.

## Következő lépés

KIEGÉSZÍTENDŐ: a 20 mintás eredmény bővítése legalább 20 független, nehéz és hibás esettel; osztályonkénti hibaelemzés; a jelentésbe a futó rendszer és a modellválasztó képernyőképei; csapatadatok és tényleges feladatmegosztás.
