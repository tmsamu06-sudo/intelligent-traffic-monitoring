# Samu – ByteTrack és forgalomfigyelő rendszer fejlesztési útmutató

## Kiindulási állapot és a projekt meglévő struktúrája

A projekt gyökérkönyvtára jelenleg az alábbi struktúrát követi:

```text
intelligent-traffic-monitoring/
├── ai/
│   ├── dataset/
│   │   ├── images/
│   │   │   ├── train/
│   │   │   ├── val/
│   │   │   └── test/
│   │   ├── labels/
│   │   └── data.yaml
│   ├── model/
│   │   ├── runs/detect/
│   │   │   ├── yolo11_detector/
│   │   │   ├── yolo11_detector-2/
│   │   │   └── yolo11_detector-3/
│   │   ├── test.py
│   │   └── train.py
│   └── tracker/
│       └── tracker.py
├── backend/
├── frontend/
├── runs/
├── .gitignore
├── README.md
└── yolo11n.pt
```

A fenti a jelenleg látható struktúra. Az útmutató új fájlokat csak ott javasol létrehozni, ahol a következő fejlesztési fázis megköveteli őket. A meglévő fájlokat és könyvtárakat nem kell átnevezni.

**Fontos különbség:** az `ai/model/test.py` a YOLO objektumdetektálási tesztelésére szolgál. A ByteTrack kiértékelése külön feladat: ahhoz videós tracking-kimeneteket és objektumazonosítókat tartalmazó ground-truth annotációkat kell összevetni.

A modell súlyfájljának tényleges helyét a három `runs/detect` futás közül ellenőrizni kell. Ne feltételezzétek automatikusan, hogy a `yolo11_detector-3` a legjobb futás; a `best.pt` és az eredmények alapján válasszátok ki a megfelelő súlyokat.

---

## Javasolt célstruktúra a következő fejlesztési fázisok után

A képernyőképen nem látható fájlok még nem léteznek, ezeket csak a megfelelő fázisban hozzátok létre. A meglévő `train.py`, `test.py`, `tracker.py`, `backend/` és `frontend/` helye maradjon változatlan.

```text
intelligent-traffic-monitoring/
├── ai/
│   ├── dataset/
│   │   ├── images/
│   │   ├── labels/
│   │   ├── videos/test/
│   │   ├── annotations/tracking/
│   │   │   ├── raw/
│   │   │   └── processed/
│   │   ├── test_manifest.csv
│   │   └── data.yaml
│   ├── model/
│   │   ├── runs/detect/
│   │   ├── train.py
│   │   └── test.py
│   ├── tracker/
│   │   ├── tracker.py
│   │   ├── tracking_utils.py
│   │   ├── bytetrack.yaml
│   │   ├── bytetrack_tuned.yaml
│   │   ├── visualization.py
│   │   └── evaluation.py
│   └── analytics/
│       ├── speed_estimator.py
│       ├── vehicle_counter.py
│       └── traffic_analyzer.py
├── backend/
├── frontend/
└── runs/
    └── tracking/
```

A `videos/`, `annotations/`, `analytics/` és az új trackerfájlok javasolt bővítések. A nagy UA-DETRAC videókat és eredeti annotációkat ne duplikáljátok szükségtelenül; a manifesztben lehet hivatkozni a forrásukra.

---

## Munkamegosztási alapelv

A fejlesztés minden fázisában mindketten dolgoztok. Az alábbi feladatok elsődleges felelősségeket jelölnek, nem azt jelentik, hogy a másik fél nem nyúlhat az adott részhez. Minden fázis végén közös integráció és keresztellenőrzés szükséges.

A közös adatinterfészt, elnevezéseket és koordináta-konvenciókat még az implementáció előtt egyeztessétek. Ne készítsetek két eltérő formátumú megoldást ugyanarra az adatra.

# 1. Tesztadatok előkészítése

**Státusz:** kötelező.

### Cél

A YOLO-formátumú `train/val/test` képadatkészlet már rendelkezésre áll. A ByteTrackhez ezen felül az UA-DETRAC eredeti videósorozataira és az azokhoz tartozó, objektum-ID-ket tartalmazó trackingannotációkra lesz szükség.

A mostani `images/` és `labels/` mappák detektálási adatok. Ezek önmagukban nem garantálják a tracking kiértékeléséhez szükséges, képkockák között állandó járműazonosítókat.

### Samu feladatai

1. Keresd meg az eredeti UA-DETRAC tesztvideókat, és készíts listát az elérhető videósorozatokról.
2. Válassz ki 10 különálló tesztvideót. A másik 10-et Bendegúz készíti elő; a két lista együtt adja a legalább 20 független tesztesetet.
3. Ellenőrizd, hogy a videók valóban különálló szekvenciák-e, és nem ugyanannak a videónak egymást követő kivágásai.
4. Minden videónál olvasd ki a felbontást, FPS-t, képkockaszámot és időtartamot.
5. Ellenőrizd, hogy minden videó elejétől a végéig dekódolható-e.
6. Készíts videó-manifesztet, amelyben szerepel a sequence ID, a videó elérési útja, az FPS, a felbontás, a képkockaszám és a teszteset rövid leírása.
7. Jelöld, hogy a videó milyen helyzetet képvisel: ritka vagy sűrű forgalom, takarás, gyors mozgás, képből kilépés vagy több jármű egymás mellett.
8. Ellenőrizd, hogy a kiválasztott videók nem kerültek-e be a YOLO tanítási adatok közé olyan módon, hogy ugyanazon szekvencia képkockái a train és test között keveredjenek.

### Közös adatformátum

A manifeszt legalább az alábbi mezőket tartalmazza:

- `sequence_id`
- `video_path`
- `annotation_path`
- `fps`
- `width`
- `height`
- `frame_count`
- `scenario`
- `split`

Az `annotation_path` mező kezdetben üres lehet, amíg Bendegúz nem rendeli hozzá az annotációkat.

### Javasolt új mappák

```text
ai/dataset/
├── images/
├── labels/
├── videos/
│   └── test/
├── annotations/
│   └── tracking/
│       ├── raw/
│       └── processed/
├── test_manifest.csv
└── data.yaml
```

A videókat és az eredeti annotációkat ne másoljátok be többször, ha már máshol rendelkezésre állnak. Ilyenkor a manifesztben használjatok helyes elérési utat.

### Átadandó eredmény

- 10 kiválasztott videó adatai.
- Kitöltött videó-manifeszt.
- Videó-metaadatok.
- Rövid lista a tesztelt forgalmi helyzetekről.

### Ellenőrzés

Bendegúzzal közösen ellenőrizzétek, hogy az összesen legalább 20 tesztvideó különálló, megnyitható, és mindegyikhez hozzá lehet rendelni a megfelelő ground-truth annotációt.

# 2. ByteTrack implementálása

**Státusz:** kötelező.

### Cél

A meglévő YOLO11n modell detekcióit továbbítani a ByteTracknek, majd a járműveket követni a videó egymást követő képkockáin.

### Samu feladatai

1. A `ai/model/runs/detect/.../weights/best.pt` ténylegesen kiválasztott modelljének betöltése. A pontos run mappát előbb ellenőrizd.
2. A videó képkockáinak időrendi beolvasása.
3. YOLO11n inference futtatása minden képkockán.
4. A detekciókból a bounding boxok, confidence értékek és class ID-k kinyerése.
5. A detekciók továbbítása a ByteTrack felé az Ultralytics verziótok által támogatott formában.
6. A ByteTrack által visszaadott track ID-k és bounding boxok kinyerése.
7. A követett objektumok eredményének továbbítása a közös trackingadat-kezelő réteg felé.
8. Annak biztosítása, hogy a képkockák sorrendje ne változzon meg, és a tracker minden képkockán megfelelően frissüljön.
9. Üres detekciós képkocka esetén is kezelni kell a tracker frissítését; ne ugorj át képkockát pusztán azért, mert nincs detekció.

### Bendegúzzal közös felület

A `ai/tracker/tracker.py` maradjon a trackingfolyamat fő belépési pontja. Bendegúz a konfiguráció és a tracker életciklusának kezelését készíti elő. Mielőtt véglegesítitek a függvényhívásokat, egyeztessétek az Ultralytics verziót és az adott verzió tracker API-ját.

### Javasolt új fájlok

```text
ai/tracker/
├── tracker.py
├── tracking_utils.py
├── bytetrack.yaml
└── bytetrack_tuned.yaml
```

A `tracking_utils.py` és a két YAML-fájl új fájlok; jelenleg a képen csak a `tracker.py` látható.

### Kiinduló konfiguráció

Az Ultralytics telepített verziójához tartozó ByteTrack YAML legyen az alap. A gyakran használt paraméterek:

- `track_high_thresh`
- `track_low_thresh`
- `new_track_thresh`
- `track_buffer`
- `match_thresh`
- `fuse_score`

A kiindulási értékeket a telepített csomag eredeti konfigurációjából vegyétek át, ne másoljátok vakon egy eltérő verzió dokumentációjából. A baseline konfigurációt a későbbiekben változatlanul meg kell őrizni.

### Tesztek

- Egy jármű követése.
- Több jármű párhuzamos követése.
- Üres detekciós képkocka.
- Jármű képből kilépése.
- Rövid idejű takarás.
- Két egymás mellett haladó jármű.
- Új videó indításakor a trackerállapot visszaállítása.

### Átadandó eredmény

Egy olyan `tracker.py` folyamat, amely kiválasztott videón YOLO11n detekciókat futtat, ByteTrack track ID-ket ad vissza, és a videót végig képkockánként dolgozza fel.

# 3. Trackingadatok kezelése

**Státusz:** kötelező.

### Cél

Egységes adattárolási formátumot létrehozni, amelyet a vizualizáció, a metrikák, a sebességbecslés, a számlálás és a forgalmi analitika is használni tud.

### Samu feladatai

1. Egyeztessétek a Bendegúzzal a közös rekordmezőket.
2. Állítsd elő a képkockánkénti trackingrekordokat.
3. Minden rekordhoz tárold a sequence ID-t és a frame ID-t is, mert a track ID csak az adott szekvencián belül értelmezhető.
4. Tárold a track ID-t, class ID-t, class nevet és confidence értéket.
5. Tárold a bounding box koordinátáit: `x1`, `y1`, `x2`, `y2`.
6. Számítsd ki a bounding box középpontját, és külön tárold a jármű alsó középpontját is a későbbi sebességbecsléshez és számláláshoz.
7. Készíts CSV-exportot a képkockánkénti rekordokról.
8. Gondoskodj arról, hogy a koordináták ugyanabban a képi koordinátarendszerben maradjanak, mint a videó eredeti felbontása.

### Közös rekordmezők

- `sequence_id`
- `frame_id`
- `timestamp`
- `track_id`
- `class_id`
- `class_name`
- `confidence`
- `x1`, `y1`, `x2`, `y2`
- `center_x`, `center_y`
- `bottom_center_x`, `bottom_center_y`

### Átadandó eredmény

- Közös rekorddefiníció.
- Képkockánkénti trackingadatok.
- `tracks.csv` minden feldolgozott szekvenciához vagy futáshoz.

### Tesztek

- A rekordok frame ID szerint rendezettek.
- A bounding box koordináták a képméreten belül vannak, vagy szabályosan kezeltek.
- Minden rekordnak van sequence ID-je és track ID-je.
- A CSV visszaolvasható, és a sorok száma egyezik a létrehozott rekordok számával.

# 4. Trackingvizualizáció

**Státusz:** kötelező.

### Cél

A tracking eredményének vizuális ellenőrzése, majd a feldolgozott videó mentése.

### Samu feladatai

1. Rajzold ki a követett járművek bounding boxait.
2. Jelenítsd meg a Track ID-t minden követett objektum mellett.
3. Jelenítsd meg a járműosztályt.
4. Opcionálisan jelenítsd meg a detekció confidence értékét is.
5. Rendelj stabil színt egy track ID-hez az adott videón belül.
6. Ügyelj arra, hogy a feliratok ne takarják el feleslegesen a fontos képrészleteket.
7. Készíts jól olvasható alap overlayt, amelyen a dobozok és címkék együtt láthatók.

### Bendegúz feladataitól való határ

Bendegúz a mozgáspályák előzményeit és kirajzolását készíti. A rajzolási függvények közös interfészét egyeztessétek, hogy a bounding box és a trajectory ugyanarra a képkockára kerüljön.

### Átadandó eredmény

Egy vizualizált képkocka-folyamat, amelyen minden követett jármű bounding boxa, ID-je és osztálya látható.

# 5. Trackingmetrikák és kiértékelés

**Státusz:** kötelező.

### Cél

A saját ByteTrack-kimenetet összehasonlítani az UA-DETRAC eredeti tracking ground truth adataival. Ez különbözik az `ai/model/test.py` YOLO-detektálási kiértékelésétől.

### Samu feladatai

1. A ByteTrack kimenetének konvertálása a választott trackingértékelő formátumra.
2. Ügyelj arra, hogy a sequence ID-k és frame ID-k ne vesszenek el az export során.
3. A track ID-ket változatlanul tartsd meg a szekvencián belül.
4. Ellenőrizd a bounding box koordinátakonvenciót és a frame-számozás kezdetét.
5. Készíts ellenőrző mintát, amelyben néhány képkockán kézzel összevethető a predikció és a ground truth.
6. Készíts futásonkénti eredménytáblát a Bendegúz által előállított metrikákkal.
7. Hasonlítsd össze a baseline és tuned eredményeket ugyanazokon a videókon.
8. Dokumentáld, hogy mely videókon romlott vagy javult az eredmény, és vizsgáld meg a lehetséges hibákat.

### Vizsgálandó metrikák

- HOTA
- DetA
- AssA
- IDF1
- MOTA
- ID Switches
- Fragmentation
- False Positives és False Negatives

A metrikákat megfelelő trackingértékelő eszközből, például TrackEvalből lehet előállítani. Ne írjatok saját, leegyszerűsített HOTA/IDF1/MOTA-implementációt, ha a cél a szabványos metrikák jelentése.

### Baseline és tuned

- A baseline konfigurációt őrizzétek meg változatlanul.
- A tuned változatban egyszerre lehetőleg csak egy vagy kevés, dokumentált paramétert módosítsatok.
- Minden videót mindkét konfigurációval futtassatok le.
- Ugyanazt a YOLO súlyfájlt, confidence beállítást, képméretet és videóhalmazt használjátok.
- A javulást vagy romlást valós mérési eredményekkel mutassátok be.

### Átadandó eredmény

- Predikciós tracking export.
- Kézi ellenőrző minták.
- Baseline–tuned összehasonlító táblázat.
- Videónkénti és összesített metrikák.

# 6. Sebességbecslés

**Státusz:** kiegészítő.

### Cél

A trackingadatok időbeli pozícióváltozásából a jármű sebességének becslése.

### Samu feladatai

1. A sebesség számításához használd a jármű alsó középpontját, ne a bounding box bal felső sarkát.
2. Olvasd ki a két pozícióhoz tartozó frame ID-t és időbélyeget.
3. Számítsd ki az eltelt időt az FPS és a képkockák különbsége alapján.
4. Számítsd ki a képpontok közötti elmozdulást.
5. Állíts elő pixel/másodperc alapú sebességet.
6. Ne számíts sebességet, ha túl nagy az észlelési rés, hibás az időbélyeg vagy megszakadt a track.
7. A sebességértékeket track ID-hez és időbélyeghez rendeld.
8. Készíts tesztet olyan mesterséges pozíciósorozattal, ahol az elmozdulás és az eltelt idő ismert.

### Bendegúz kapcsolódó feladata

Bendegúz készíti a képsík és az útfelület közötti kalibrációs/homográfiai részt, valamint a sebesség simítását. A pixel/másodperc és a kalibrált km/h értéket külön mezőként kezeljétek.

### Fontos

Kalibráció nélkül csak pixelalapú sebesség becsülhető. Valós km/h értékhez ismert útfelületi referenciatávolság vagy megfelelő kamerakalibráció szükséges.

# 7. Járműszámlálás

**Státusz:** kiegészítő.

### Cél

Egy konfigurálható számlálóvonalon áthaladó járművek megszámlálása, irány szerint.

### Samu feladatai

1. Határozzátok meg a számlálóvonal két végpontját a videó koordinátarendszerében.
2. Minden trackhez használd a jármű alsó középpontjának előző és aktuális pozícióját.
3. Geometriai módszerrel döntsd el, hogy a pont a vonal melyik oldalán található.
4. Érzékeld, ha a jármű az egyik oldalról a másikra haladt át.
5. Határozd meg az áthaladás irányát.
6. Állíts elő számlálási eseményt, ne csak egy növekvő számlálót módosíts közvetlenül a képkockafeldolgozásban.
7. Kezeld a vonal körüli ingadozást és a túl rövid, zajos mozgást.

### Eseményazonosító

A számlálási eseményt a sequence ID, track ID, counting line ID és irány kombinációja azonosítsa. Ez segít a dupla számlálás elkerülésében.

### Átadandó eredmény

Egy számlálási eseménylista, amelyből irányonként és járműosztályonként összesíthető a forgalom.

# 8. Forgalmi analitika

**Státusz:** kiegészítő.

### Cél

A trackingadatokból és a számlálási eseményekből forgalmi statisztikák létrehozása.

### Samu feladatai

1. Definiáljátok a vizsgált ROI-t egy poligon koordinátáival.
2. Minden követett járműnél vizsgáld meg, hogy a választott referenciapont a ROI-n belül van-e.
3. Képkockánként számítsd ki a ROI-ban található aktív járművek számát.
4. Számítsd ki a ROI-foglaltságot, ha ehhez megfelelő definíciót választotok.
5. Tárold az időbélyeghez tartozó ROI-statisztikákat.
6. Vizualizációhoz add át a ROI koordinátáit és az aktuális járműszámot.

### Bendegúz kapcsolódó feladata

Bendegúz készíti az időintervallumok szerinti forgalmi áramlást, az irányonkénti és osztályonkénti összesítést, valamint a sebességstatisztikák integrálását.

### Fogalmi különbség

- **ROI-foglaltság:** hány jármű tartózkodik az adott területen.
- **Forgalmi áramlás:** hány jármű halad át az adott területen egy időegység alatt.
- **Valós forgalomsűrűség:** csak megfelelő úthossz- és térbeli kalibrációval adható meg például jármű/km mértékegységben.

# 9. Integráció a backenddel és frontenddel

**Státusz:** a tracking és analitika stabilizálása után.

A projekt gyökerében már létezik `backend/` és `frontend/`, ezért ezeket kell továbbfejleszteni; ne hozzatok létre második, párhuzamos backend- vagy frontend-könyvtárat.

### Samu feladatai

1. A backend AI-feldolgozáshoz szükséges hívási felületének kialakítása.
2. Videófeldolgozási feladat indítása a backendből.
3. Feldolgozási azonosító és állapot biztosítása.
4. Tracking és analitikai eredmények átadása a backend számára egységes JSON-adatszerkezetben.
5. Feldolgozási hibák és érvénytelen bemenetek kezelése.

### Közös API-adatok

A frontendnek legalább a következőket kell tudnia megkapni:

- feldolgozási azonosító és állapot;
- feldolgozott videó elérési útja;
- trackrekordok vagy ezek lekérdezhető elérési útja;
- járműszámlálási eredmények;
- sebesség- és forgalmi statisztikák;
- kiértékelési eredmények.

A nagy videófájlokat ne JSON-ba ágyazva küldjétek; a backend adjon hozzájuk elérési útvonalat vagy streamelhető végpontot.

# 10. Általános fejlesztési és átadási szabályok

1. Ne módosítsd a már működő YOLO tanítási folyamatot, ha erre nincs konkrét szükség.
2. A `ai/model/test.py` maradjon a detektálási tesztelés helye; a trackingmetrikákat külön modulban kezeljétek.
3. A baseline és tuned konfiguráció kimenetei külön futásmappába kerüljenek.
4. Egy videó feldolgozása legyen reprodukálható: menteni kell a modell súlyfájlját, tracker-konfigurációt és releváns paramétereket.
5. A Track ID nem tartós, valós járműazonosító; egy videófeldolgozási futáson belül értelmezendő.
6. A sebességbecslés, számlálás és analitika a trackingre épülő külön modulok legyenek, ne kerüljenek bele a ByteTrack belső logikájába.
7. Minden fázisban írjatok teszteket a normál, szélső és hibás esetekre.
8. Minden fázis végén a másik fél nézze át a fájlokat, futtassa a teszteket, és jelezze a hibákat.
9. A közös interfészeket egyeztessétek és dokumentáljátok, mielőtt párhuzamosan dolgoztok rajtuk.

## Samu teljes felelősségi összesítője

| Fázis | Elsődleges feladat |
|---|---|
| Tesztadatok | 10 videó kiválasztása, metaadatok, manifeszt |
| ByteTrack | YOLO11n inference és detekciók átadása, track ID-k kinyerése |
| Trackingadatok | Képkockánkénti rekordok és CSV-export |
| Vizualizáció | Bounding boxok, ID-k, osztályok, feliratok |
| Metrikák | Predikciós export, frame/ID ellenőrzés, összehasonlító táblázatok |
| Sebesség | Pixelalapú sebesség és időbeli pozícióváltozás |
| Számlálás | Vonalátlépés-geometria és irány meghatározása |
| Analitika | ROI-tagság, ROI-foglaltság és képkockánkénti értékek |
| Integráció | AI-feldolgozás backendoldali indítása és eredmények átadása |

**A fázisok csak közös ellenőrzés után tekinthetők befejezettnek.** A táblázat az elsődleges munkamegosztást mutatja; az összes funkcióért közösen feleltek.
