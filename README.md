# Skener prodaje

Pracenje prodaje skeniranjem barkoda - za trafiku/ducan.

## Preporuceno: web verzija (lijep dizajn, instalira se kao app)

Web verzija (`index.html`) ima prilagodjen dizajn i najbolji je nacin
koristenja. Da izgleda i radi kao prava desktop aplikacija (bez adresne
trake u browseru):

1. Otvori `index.html` u Chrome-u (dvoklik na fajl, ili preko Vercel linka
   ako je hostovano - vidi dolje)
2. Gore desno u Chrome-u klikni na tri tackice (⋮)
3. **"Cast, save and share" -> "Install page as app..."** (ili "Create
   shortcut...", zavisno od verzije Chrome-a)
4. Potvrdi - dobices ikonicu na desktopu/taskbaru koja otvara aplikaciju u
   svom prozoru, bez adresne trake

Za paralelno skeniranje pored kasa-programa (da ne moras prebacivati
fokus), uz nju pokreni i `scan_bridge.py` u pozadini (upute su u komentaru
na vrhu tog fajla).

### Hostanje na Vercelu (opciono, za pristup sa bilo kog uredjaja)
1. Na vercel.com -> New Project -> izaberi ovaj repozitorij -> Deploy
   (Framework: Other, nema build koraka)
2. Dobices link (npr. skener-prodaje.vercel.app) - taj link koristi za
   instalaciju kao app, umjesto lokalnog fajla

## Alternativa: samostalna desktop aplikacija (.exe)

Postoji i obicna Windows desktop aplikacija (`skener_prodaje_app.py`) bez
browsera, ali koristi standardni (sivi) Windows izgled, ne prilagodjeni
dizajn kao web verzija.

Idi na: **Releases -> Latest**, ili direktno:
https://github.com/matej1612/skener-prodaje/releases/latest

Preuzmi `SkenerProdaje.exe` iz sekcije "Assets" i pokreni ga dvoklikom.
Nije potreban instaliran Python. Novi .exe se automatski pravi svaki put
kad se kod promijeni, pod istim "latest" linkom.

## Sta aplikacija radi
- Prepoznaje skeniranje barkoda bez obzira koji je prozor aktivan na
  racunaru (kasa-program i dalje normalno radi)
- Novi proizvod - trazi naziv i cijenu pri prvom skeniranju, pa pamti
- Statistika prodaje po proizvodu i po danima
- Izvoz u CSV
- Podaci se cuvaju lokalno

## Fajlovi u repozitoriju
- `index.html` - web verzija aplikacije (preporuceno)
- `scan_bridge.py` - pomocni program za web verziju, za paralelno
  skeniranje pored kasa-programa
- `skener_prodaje_app.py` - izvorni kod desktop .exe aplikacije
- `.github/workflows/build-exe.yml` - automatska izrada .exe fajla
