# SwarmTasks – Docker Swarm projekt

Magyar nyelvű webes feladatkezelő: feladatok létrehozása, listázása, készre állítása és törlése. Egyetlen Swarm-manager node-on, Docker Desktop Linux VM-ben fut. A nyilvános URL a bemutató idején tölthető ki.

## Architektúra

```mermaid
flowchart TD
  U[Böngésző] -->|HTTPS| T[Cloudflare Quick Tunnel]
  T -->|localhost:8080| F[frontend / Nginx 1 replika]
  F -->|webnet overlay / backend:8000| B[backend / Flask 2 replika]
  B -->|dbnet overlay / db:5432| D[db / PostgreSQL 1 replika]
  D --> V[(dbdata local volume)]
  S[Docker secret] --> B
  S --> D
```

A frontend az egyetlen publikált service, a backend állapotmentes, a DB külön belső overlay hálózaton van. A Docker DNS service-neveket old fel, a backend alapértelmezett VIP-je a replikák között osztja a kapcsolatokat. A DB init SQL-je első indításkor hozza létre a táblát. A `stack.yml` rögzített verziójú image-eket, healthcheckeket, újraindítási szabályokat és tartós kötetet tartalmaz.

## 1. Előfeltételek macOS-en

- Docker Desktop: https://docs.docker.com/desktop/setup/install/mac-install/ — válaszd ki az Apple Silicon vagy Intel változatot, indítsd el az alkalmazást.
- Git: `git --version` (ha szükséges: `xcode-select --install`).
- Homebrew: https://brew.sh/ — csak a cloudflared telepítéséhez szükséges.
- Ingyenes Docker Hub fiók: https://hub.docker.com/ és GitHub-fiók: https://github.com/.

```sh
uname -m
docker version
docker info
```

`arm64` = Apple Silicon, `x86_64` = Intel. A Docker Desktopnak futnia kell. Az image-eket a saját gép architektúrájára építjük, az egy node-os telepítéshez ez elég.

## 2. Docker Hub és build

A Docker Hub felületén hozz létre két repositoryt (például Public): `swarmtasks-frontend` és `swarmtasks-backend`. A projekt könyvtárában futtasd, a saját Docker Hub felhasználóneveddel (nem e-mail):

```sh
export DOCKERHUB_USER='sajat-dockerhub-nev'
docker login -u "$DOCKERHUB_USER"
docker build -t "$DOCKERHUB_USER/swarmtasks-frontend:1.0.0" ./frontend
docker build -t "$DOCKERHUB_USER/swarmtasks-backend:1.0.0" ./backend
docker push "$DOCKERHUB_USER/swarmtasks-frontend:1.0.0"
docker push "$DOCKERHUB_USER/swarmtasks-backend:1.0.0"
```

Bejelentkezéskor használhatsz Docker Hub access tokent a jelszó helyett. Ne írd a tokened fájlba vagy parancssori argumentumba. Új terminálban ismét exportáld a változót. Módosítás esetén használj új verziócímkét, és igazítsd hozzá a stackfájlt.

## 3. Swarm és titok

```sh
docker swarm init
docker node ls
openssl rand -hex 32 | tr -d '\n' | docker secret create db_password -
docker secret ls
```

Ha a Swarm már aktív, az init kihagyható. Ha több címet talál, a Docker hibájában javasolt VM-beli IP-címmel használd a `docker swarm init --advertise-addr IP-CIM` parancsot (nem a Mac Wi-Fi címét). Ha a secret már létezik, ne generáld újra egy meglévő adatbázishoz. A véletlen jelszó nem kerül a repositoryba. Egy meglévő adatbázis volume és az eredeti secret együtt őrzendő meg.

## 4. Telepítés

```sh
docker stack deploy --with-registry-auth -c stack.yml projekt
docker stack services projekt
docker stack ps projekt
```

Ismételd a `docker stack services projekt` parancsot, amíg `projekt_frontend 1/1`, `projekt_backend 2/2`, `projekt_db 1/1` látható. Ellenőrizd az alkalmazás készenlétét:

```sh
curl -f http://localhost:8080/api/health
open http://localhost:8080
```

A `status: ok` JSON jelzi az adatbázisig működő kapcsolatot. A konténerazonosító az API válaszában és a felület alján jelenik meg. A `docker stack deploy` nem buildel, ezért előbb szükséges a build és push.

## 5. Kötelező tesztek

A tényleges kimeneteket és képernyőképeket a `bizonyitekok/` könyvtárba mentsd. macOS képernyőkép: Shift+Command+4. A következők elvárt eredmények, nem előre igazolt teszteredmények.

### Funkcionális teszt
A böngészőben adj hozzá egy `Swarm tesztfeladat` nevű feladatot, frissítsd az oldalt, jelöld késznek. Hozz létre egy második tesztfeladatot, töröld; az első maradjon a perzisztenciateszthez. Ments képernyőképet és API-választ:

```sh
curl -fsS http://localhost:8080/api/tasks | tee bizonyitekok/01-funkcio.json
```

### Skálázás
```sh
docker stack services projekt | tee bizonyitekok/02-skala-elotte.txt
docker service scale projekt_backend=3
docker stack services projekt | tee bizonyitekok/02-skala-utana.txt
docker service ps projekt_backend | tee bizonyitekok/02-taskok.txt
```
A végső állapot 3/3; szükség esetén ismételd az utolsó két parancsot. A `for i in {1..10}; do curl -fsS http://localhost:8080/api/health; echo; done` paranccsal több API-konténer neve is megfigyelhető (elosztásuk sorrendje nem garantált).

### Helyreállás
```sh
docker service ps projekt_backend | tee bizonyitekok/03-elotte.txt
CID=$(docker ps -q --filter label=com.docker.swarm.service.name=projekt_backend | head -n 1)
echo "$CID" | tee bizonyitekok/03-leallitott-kontener.txt
docker stop "$CID"
```
Amikor a replikák ismét 3/3 állapotban vannak (ellenőrizd a services paranccsal):
```sh
docker service ps projekt_backend | tee bizonyitekok/03-utana.txt
docker stack services projekt | tee bizonyitekok/03-replikak.txt
curl -f http://localhost:8080/api/health
```
A `service ps` történetében a korábbi task és az új Running task is megjelenhet. Ez konténer/task-szintű, nem node-szintű hibatűrés.

### Adatperzisztencia
```sh
curl -fsS http://localhost:8080/api/tasks | tee bizonyitekok/04-adatok-elotte.json
docker service ps projekt_db | tee bizonyitekok/04-db-elotte.txt
docker service update --force projekt_db
```
Várd meg a `docker stack services projekt` 1/1 DB állapotát és a sikeres `curl -f http://localhost:8080/api/health` választ, majd:
```sh
docker service ps projekt_db | tee bizonyitekok/04-db-utana.txt
docker volume inspect projekt_dbdata | tee bizonyitekok/04-volume.txt
curl -fsS http://localhost:8080/api/tasks | tee bizonyitekok/04-adatok-utana.json
```
Az API `instance` mezője változhat, de a `tasks` tömbben az első tesztfeladat azonos ID-val, névvel és állapottal maradjon meg. A böngészőt is frissítsd, készíts képernyőképet. A local volume ugyanazon node-on biztosít tartósságot.

### Külső elérés
Másik terminálban:
```sh
brew install cloudflared
cloudflared tunnel --url http://localhost:8080
```
A kimenetben megjelenő HTTPS `trycloudflare.com` linket nyisd meg telefonon, kikapcsolt Wi-Fi mellett. Ellenőrizd a listát, készíts képernyőképet. A Mac, Docker Desktop és tunnel végig fusson; a link ideiglenes, nem állandó hosztolás. Bárki, aki ismeri a linket, módosíthatja a tesztadatokat. Ne tárolj személyes adatot. Ha a tunnel hibázik és van `~/.cloudflared/config.yaml` konfiguráció, Quick Tunnelhez ideiglenesen nevezd át, majd állítsd vissza.

## 6. Beadás

- GitHub repository: **KITÖLTENDŐ**
- Aktuális nyilvános URL: **KITÖLTENDŐ**
- Tesztek eredményei: **KITÖLTENDŐ a saját futtatás alapján**, a bizonyítékok fájlneveivel együtt.

Frissítsd ezeket a mezőket, töltsd ki a `dokumentacio.html` fájlban a tesztjegyzőkönyvet, nyisd meg böngészőben és nyomtasd PDF-be (Cmd+P → PDF → Mentés PDF-ként). A kész dokumentációt és bizonyítékokat add a repositoryhoz. Hozz létre egy üres `SwarmTasks` GitHub-repositoryt (README nélkül), majd:

```sh
git init
git add .
git commit -m "Docker Swarm projekt"
git branch -M main
git remote add origin https://github.com/SAJAT-GITHUB-NEV/SwarmTasks.git
git push -u origin main
```
GitHub HTTPS hitelesítéshez token vagy hitelesítősegéd szükséges; ne ments tokent a forráskódba. Privát repo esetén adj hozzáférést az oktatónak. Add be a repository linkjét, a tunnel aktuális URL-jét és a kitöltött PDF-et.

## 7. Leállítás és ismert korlátozások

Tunnel terminálban Ctrl+C; a stack csak a bemutató után állítandó le:
```sh
docker stack rm projekt
```
A volume és az external secret megmarad. Ne töröld a volume-ot, ha szükségesek az adatok. Újratelepítés előtt exportáld a Docker Hub felhasználónevet, majd deploy. A stack YAML ismét 2 backend-replikát állít be; a manuális skálázás nem módosítja a fájlt. Egy node nem biztosít node-szintű HA-t; a tunnel ideiglenes és a demó nem rendelkezik felhasználói hitelesítéssel. A rögzített image-verziók oktatási reprodukálhatóságot szolgálnak, éles használat előtt frissítendők és ellenőrizendők.

## Hivatalos források
- https://docs.docker.com/engine/swarm/stack-deploy/
- https://docs.docker.com/desktop/setup/install/mac-install/
- https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/
