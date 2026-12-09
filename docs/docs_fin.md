Rasterien tulkinta pisteaineiston avulla point-eo -kirjastolla

# Yleisiä ohjeita
Avaa VS Code:
E:\vscode\Microsoft VS Code -> Code.exe
Voi olla hyvä ajatus tehdä tästä shortcut työpöydälle

Päivitä repositorio silloin tällöin:
    Avaa Git-versionhallinta:
        C:\Program Files\Git -> git-bash.exe
        voi olla myös käynnistysvalikossa
    Aja komennot git bash -ikkunassa:
        $ cd e:
        $ cd mikkoi/point-eo
        $ git pull

Jos komentorivi ilmoittaa "Already up to date", kaikki on ajan tasalla.

Ympäristöä hallitaan pixillä (https://pixi.sh). Aja komennot repositorion kansiossa.

Asenna tai päivitä ympäristö:

$ pixi install

Käynnistä ympäristö:

$ pixi shell

## 01. Random Forest mallin evaluointi datasetillä ja opetuspisteillä

Koealojen sarakkeet saa esim komennolla:
ogrinfo E:\Inputs\reference\koealat_20_22_220222_b10m_9feas_cl.shp -ro -al -nomd

1. Poimitaan lähtödatasta koealapisteiden perusteella taulukko:

point-eo sample_raster ^
    --points data\\pointEO_testdata\\points_clc.geojson ^
    --input_raster data\\pointEO_testdata\\s2_2018_lataseno.tif ^
    --target corine ^
    --out_folder testi\\demo\\suot

1b. Jos halutaan lisätä kanavien nimet, se tehdään listaamalla ne erillisessä tiedostossa joka annetaan parametrina
    --band_names bandnames.txt ^
jokainen bandname omalla rivillä.

Parametri `--rename_target NIMI` vaihtaa target-muuttujan sarakkeen tarvittaessa, jos muuttujalla on sama nimi kuin kanavilla.

Geometriat tallentuvat oletuksena geojson-modossa. Parametrilla `--shp` ulostulo tallentuu shapefilena.

Nyt taulukko on tiedostossa
sampling\\s2_2018_lataseno__points_clc__corine.csv

2. Ajetaan random-forest koulutus ja analyysi tälle taulukolle

point-eo analysis ^
    --input sampling\\s2_2018_lataseno__points_clc__corine.csv ^
    --out_prefix demo_rf ^
    --out_folder models\\demo_rf ^
    --remove_classes_smaller_than 6

Taulukko luetaan `sample_raster`-komennon muodossa (pilkku erottimena, desimaalipiste, kohdeluokka ensimmäisessä sarakkeessa). Muille taulukoille annetaan `--separator` ja `--decimal`. Jos kohdeluokka ei ole ensimmäinen sarake tai vain osa sarakkeista on piirteitä, ne nimetään parametreilla `--target` ja `--features band0,band1,...`.

Jos opetuspisteet ovat lähellä toisiaan, satunnaiset ristiinvalidoinnin osat yliarvioivat tarkkuutta. Silloin datan voi jakaa sijainnin mukaan: `--cv spatial_blocks --block_size 5000` pitää kunkin 5000 m ruudun pisteet samassa osassa (taulukossa sarakkeet `x` ja `y`, jotka `sample_raster --coords` kirjoittaa), ja `--cv group --group_column ryhmä` pitää saman ryhmäarvon rivit yhdessä. Jakoon käytettyjä sarakkeita ei käytetä piirteinä.

Mallin tarkkuusmetriikat ja muut tiedot tulostetaan komentoriville. Jokainen ajo saa oman kansion
`<out_folder>\<out_prefix>__<taulukko>__<aika>`, jossa ovat malli (`model.pkl`, joka sisältää myös luokkien ja piirteiden nimet sekä kirjastojen versiot), luokkien nimet (`label_map.txt`),
metriikat (`metrics.json`), kuvat, ennusteet (`predictions.csv`) ja loki (`run.log`).
Tulostettavien kuvaajien fonttikokoja voi muuttaa parametereilla
```cmd
--confusion_matrix_fonts "22,20,20"
--classification_report_fonts "22,20,20"
```


# 02. tulkinta

Tulkinta suoritetaan `predict`-komennolla ja siihen tarvitaan malli, joka on tallennettu `analysis`-skriptillä .pkl-muodossa

point-eo predict ^
    --model models\\demo_rf\\demo_rf__s2_2018_lataseno__points_clc__corine__2023-06-06T15-16-10\\model.pkl ^
    --input_raster data\\s2_2018_lataseno.tif ^
    --extent data\\demo_extent.shp ^
    --out_folder predictions\\demo_tulkinta

Tulokset ovat Cloud Optimized GeoTIFF -rastereita, joiden koordinaatisto ja ruudukko ovat samat kuin syöterasterissa:

- `_C.tif`: luokkien todennäköisyydet, yksi kanava luokkaa kohti
- `_S.tif`: todennäköisin luokka numerokoodina
- `_M.tif`: todennäköisimmän luokan todennäköisyys
- `_classes.csv`: luokkien koodit, nimet ja värit
- `_S.qml`: QGIS-tyylitiedosto, joka latautuu automaattisesti `_S.tif`-rasterin mukana

Todennäköisyydet tallennetaan kokonaislukuina 0–254 (kerroin 1/254), ja 255 on nodata. Pikseli on nodata, kun sen kaikki kanavat ovat nodataa.
Koodit numeroidaan ykkösestä luokkien järjestyksessä. Omat koodit ja värit annetaan `--class_table`-tiedostolla (sarakkeet `code,name,color`, pilkulla erotettuina). Tiedoston voi antaa myös `analysis`-komennolle, jolloin se tallentuu malliin; `predict`in `--class_table` ohittaa sen. `predict` varoittaa, jos rasterin kanavien kuvaukset eroavat mallin piirteiden nimistä.

Hyödyllisiä parametreja:

- `--outputs class,confidence`: kirjoittaa vain osan rastereista
- `--workers`: kuinka monta ruutua käsitellään yhtä aikaa (oletus: prosessorien määrä)
- `--memory_mb`: ruutujen yhteensä käyttämä muisti (oletus 4096). Jos muisti ei riitä, pienennä tätä arvoa
- `--overwrite`: aloittaa alusta ja korvaa aiemmat tulokset

Jos ajo keskeytyy, aja sama komento uudelleen: valmiita ruutuja ei lasketa uudestaan.

Luokka- ja varmuusrasterit voidaan tehdä uudelleen todennäköisyysrasterista:

point-eo postprocess_prediction ^
    --input_raster predictions\\demo_tulkinta\\s2_2018_lataseno__demo_rf__s2_2018_lataseno__points_clc__corine__2023-06-06T15-16-10_C.tif ^
    --out_folder predictions\\demo_jalkikasittely ^
    --class_table luokat.csv
