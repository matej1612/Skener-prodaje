# Skener prodaje

Pracenje prodaje skeniranjem barkoda - za trafiku/ducan.

## Preuzmi gotovu aplikaciju (Windows)

Idi na: **Releases -> Latest** u ovom repozitoriju, ili direktno:
https://github.com/matej1612/skener-prodaje/releases/latest

Preuzmi `SkenerProdaje.exe` iz sekcije "Assets" i pokreni ga dvoklikom.
Nije potreban instaliran Python - .exe je potpuno samostalan.

Novi .exe se automatski pravi (preko GitHub Actions) svaki put kad se kod
u ovom repozitoriju promijeni, pod istim "latest" linkom.

## Sta aplikacija radi
- Prepoznaje skeniranje barkoda bez obzira koji je prozor aktivan na
  racunaru (kasa-program i dalje normalno radi)
- Novi proizvod - trazi naziv i cijenu pri prvom skeniranju, pa pamti
- Statistika prodaje po proizvodu i po danima
- Izvoz u CSV
- Podaci se cuvaju lokalno (SkenerProdaje/podaci.json u korisnickom folderu)

## Fajlovi u repozitoriju
- `skener_prodaje_app.py` - izvorni kod desktop aplikacije (iz njega se
  automatski pravi .exe)
- `index.html` - web verzija aplikacije (moze se hostovati npr. na Vercelu)
- `scan_bridge.py` - pomocni program za web verziju, za paralelno
  skeniranje pored kasa-programa
- `.github/workflows/build-exe.yml` - automatska izrada .exe fajla

## Web verzija na Vercelu
1. Na vercel.com -> New Project -> izaberi ovaj repozitorij -> Deploy
   (Framework: Other, nema build koraka)
2. Za paralelno skeniranje uz kasu, uz web verziju pokreni lokalno i
   `scan_bridge.py` (vidi komentar na vrhu tog fajla za upute)
