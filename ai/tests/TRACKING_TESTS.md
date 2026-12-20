# Tracking – a 6. lépés ellenőrzése

A projekt gyökeréből futtasd a parancsokat a tracking Python-környezetében.
Ha hiányzik a pytest, telepítsd a `python -m pip install pytest` paranccsal.
A `-o pythonpath=ai` kapcsolóval a helyi pytest.ini nélkül is működnek az importok.

## Gyors tesztek

```sh
python -m pytest -o pythonpath=ai -q ai/tests
```

A valódi modelles teszt alapból kimarad. A többihez elég a telepített
tracking környezet és a projekt ByteTrack konfigurációja. A tesztek átmeneti
könyvtárakban készítik el a bemeneteket és az exportokat.

## Valódi YOLO11n és ByteTrack

A Git által figyelmen kívül hagyott fájlok közül szükséges a betanított
`ai/model/runs/detect/yolo11_detector/weights/best.pt` és az
`ai/dataset/images/val/MVI_20062_img00001.jpg`–`MVI_20062_img00012.jpg` képsorozat.
Az NVIDIA-próbához CUDA-t támogató PyTorch kell.

NVIDIA-gépen, PowerShellben

```powershell
$env:TRACKING_DEVICE = "cuda"
try {
    python -m pytest -o pythonpath=ai -q -s ai/tests/test_tracking_real.py
} finally {
    Remove-Item Env:TRACKING_DEVICE
}
```

NVIDIA-gépen, Bash vagy Zsh alatt

```sh
TRACKING_DEVICE=cuda python -m pytest -o pythonpath=ai -q -s ai/tests/test_tracking_real.py
```

CPU-s ellenőrzés Bash vagy Zsh alatt

```sh
TRACKING_DEVICE=cpu python -m pytest -o pythonpath=ai -q -s ai/tests/test_tracking_real.py
```

Siker esetén a teszt kiírja az eszközt és az ellenőrzés eredményét. A két
képkockaszámnak 12-nek kell lennie. Legalább egy azonosító szerepel két
szomszédos képen. A megfigyelések pontos száma változhat. A CUDA-próba
hibát jelez, ha a modell CPU-n futott. A kihagyott próba nem igazol GPU-s futást.

Az önálló ellenőrzéshez Bendegúz futtassa a gyors teszteket is a saját
példányán. Jegyezzétek fel a Git-verziót, az eszközt, a teszteredményt
és a valódi futás kimenetét. A követés pontosságát külön kell mérni.
