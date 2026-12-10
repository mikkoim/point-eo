# point-eo: pikaopas

Rasterien tulkinta pisteaineiston avulla `point-eo`-kirjastolla. Tämä on lyhyt
pikaopas. Täydellinen ohje, kaikki parametrit ja tulosten selitykset ovat
englanninkielisessä oppaassa: [demo.md](demo.md). Jokaisen komennon parametrit
näkee komennolla `point-eo <komento> --help`.

## Asennus

Asennus ja ympäristön käynnistys on kuvattu [README](../README.md)-tiedostossa.
Ympäristöä hallitaan [pixillä](https://pixi.sh). Aja komennot repositorion
kansiossa:

```
pixi install
pixi shell
```

Demorasteri ei ole repositoriossa. Lataa se kerran (noin 44 Mt, tarvitaan
verkkoyhteys; ladataan vain demoalueen ikkuna Paitulin palvelusta):

```
pixi run demo-data
```

## Työnkulku

Komennot on kirjoitettu Windowsin komentokehotteelle (rivinvaihtomerkki `^`;
PowerShellissä `` ` `` ja UNIX-komentorivillä `\`).

1. Poimi rasterin arvot pisteiden kohdalta taulukoksi. Kohdeluokan sarake
   annetaan parametrilla `--target`. Pisteet saavat olla muussa koordinaatistossa
   kuin raster. Ne muunnetaan rasterin koordinaatistoon.

   ```cmd
   point-eo sample_raster ^
       --points data\points_clc.geojson ^
       --input_raster data\s2_2018_lataseno.tif ^
       --target corine ^
       --out_folder test_project\samples
   ```

   Piste on nodata, jos jokin sen kanavista on nodata (`--dropna all`: vasta kun
   kaikki ovat). Käytä samaa `--dropna`-arvoa `predict`-komennossa. Jos useampi
   piste osuu samaan pikseliin ja luokat eroavat, komento pysähtyy: valitse
   `--duplicates first`, `drop_conflicts` tai `keep`.

   Kanavien nimet voi antaa tekstitiedostolla (`--band_names`, yksi nimi
   riviä kohti). Sijaintisarakkeet `x` ja `y` saa mukaan parametrilla `--coords`.

2. Kouluta Random Forest ja arvioi se ristiinvalidoinnilla. Taulukon ensimmäinen
   sarake on kohdeluokka ja muut sarakkeet piirteitä. Muut sarakkeet nimetään
   parametreilla `--target` ja `--features`.

   ```cmd
   point-eo analysis ^
       --input test_project\samples\s2_2018_lataseno__points_clc__corine.csv ^
       --out_prefix demo_rf ^
       --out_folder test_project\analysis ^
       --remove_classes_smaller_than 6
   ```

   Jos opetuspisteet ovat lähellä toisiaan, satunnainen ristiinvalidointi
   yliarvioi tarkkuutta. Silloin data jaetaan sijainnin mukaan:
   `--cv spatial_blocks --block_size 5000` (vaatii sarakkeet `x` ja `y`) tai
   `--cv group --group_column ryhmä`.

   Jokainen ajo saa oman kansionsa
   `<out_folder>\<out_prefix>__<taulukko>__<aika>`, jossa ovat malli
   (`model.pkl`), luokkien nimet (`label_map.txt`), metriikat (`metrics.json`),
   kuvat, ennusteet (`predictions.csv`) ja loki (`run.log`). Avaa `.pkl`-tiedostoja
   vain, jos luotat niiden lähteeseen.

3. Luokittele rasteri mallilla. Jos tarvitset vain osan rasterista, anna
   alue parametrilla `--extent`.

   ```cmd
   point-eo predict ^
       --model test_project\analysis\<ajon_kansio>\model.pkl ^
       --input_raster data\s2_2018_lataseno.tif ^
       --out_folder test_project\predictions
   ```

   Tulokset ovat Cloud Optimized GeoTIFF -rastereita, joiden koordinaatisto ja
   ruudukko ovat samat kuin syöterasterissa:

   - `_C.tif`: luokkien todennäköisyydet, yksi kanava luokkaa kohti
   - `_S.tif`: todennäköisin luokka numerokoodina
   - `_M.tif`: todennäköisimmän luokan todennäköisyys
   - `_classes.csv` ja `_S.qml`: luokkien koodit, nimet ja värit sekä QGIS-tyyli

   Omat luokkakoodit ja värit annetaan `--class_table`-tiedostolla (sarakkeet
   `code,name,color`). Jos ajo keskeytyy, aja sama komento uudelleen: valmiita
   ruutuja ei lasketa uudestaan. Jos muisti loppuu, pienennä arvoa `--memory_mb`.

Luokka- ja varmuusrasterit voi tehdä uudelleen todennäköisyysrasterista komennolla
`postprocess_prediction`.
