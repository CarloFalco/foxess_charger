<p align="center">
  <img src="https://raw.githubusercontent.com/CarloFalco/foxess_charger/main/images/banner.png" alt="FoxESS Elite Charger per Home Assistant" width="100%">
</p>

<p align="center">
  <a href="https://github.com/hacs/integration"><img src="https://img.shields.io/badge/HACS-Custom-41BDF5.svg" alt="HACS Custom"></a>
  <img src="https://img.shields.io/badge/Home%20Assistant-2024.11%2B-41BDF5.svg" alt="Home Assistant 2024.11+">
  <img src="https://img.shields.io/badge/versione-0.1.3-orange.svg" alt="Versione 0.1.3">
  <img src="https://img.shields.io/badge/connessione-Wi--Fi%20%E2%86%92%20cloud%20FoxESS-2ea043.svg" alt="Wi-Fi verso il cloud FoxESS">
</p>

# FoxESS Elite Charger

Integrazione **personalizzata** per Home Assistant che porta in casa la wallbox FoxESS
che usi con l'app **Elite Charger**. Home Assistant vede lo stato della colonnina, la
potenza, l'energia e le misure di fase in tempo reale, e può **avviare e fermare la
ricarica** e **cambiare la corrente massima**.

Funziona con la colonnina collegata in **Wi‑Fi** (anche LAN o 4G): parla con il cloud
FoxESS esattamente come fa l'app, con le stesse chiamate. Il protocollo è stato
ricostruito dall'analisi dell'app Android 2.5.18 ed è documentato in
[docs/PROTOCOLLO.md](https://github.com/CarloFalco/foxess_charger/blob/main/docs/PROTOCOLLO.md).

> [!IMPORTANT]
> **Ripartenza da zero: versione 0.1.0.**
> Questa è una riscrittura completa. Le versioni 2.x di questo repository erano
> un'integrazione **Modbus TCP locale** (dominio `foxess_charger`), abbandonata perché la
> colonnina non era compatibile con Modbus. Questa versione usa un dominio nuovo,
> `elite_charger`, e **non riprende** né configurazione né entità della vecchia.
> Se avevi installato la 2.x: rimuovila da *Dispositivi e servizi*, cancella
> `config/custom_components/foxess_charger/` e poi installa questa.
> Il vecchio codice resta consultabile nel tag [`legacy-modbus`](https://github.com/CarloFalco/foxess_charger/tree/legacy-modbus).
> Storia delle versioni in [CHANGELOG.md](https://github.com/CarloFalco/foxess_charger/blob/main/CHANGELOG.md).

> [!NOTE]
> Integrazione non ufficiale, non collegata a FoxESS. Il cloud può cambiare senza preavviso.

---

## ✨ Cosa ottieni

Un **dispositivo** per ogni colonnina del tuo account, con queste entità:

| Entità | Tipo | Note |
|---|---|---|
| **Stato** | sensore | libera, cavo collegato, in carica, pausa veicolo/colonnina, terminata, guasto, offline… |
| **Potenza** | sensore (kW) | in tempo reale, via WebSocket |
| **Energia sessione** | sensore (kWh) | utilizzabile nel cruscotto *Energia* |
| **Durata sessione** | sensore (min) | |
| **Tensione**, **Corrente** | sensori (V, A) | colonnine monofase (7 kW): un valore unico, come nell'app |
| **Tensione / Corrente L1, L2, L3** | sensori (V, A) | colonnine trifase |
| **Energia ultima sessione** | sensore (kWh) | dal riepilogo che il cloud invia a fine ricarica |
| **Veicolo collegato**, **In carica** | binary sensor | |
| **Online**, **Guasto** | binary sensor (diagnostica) | |
| **Ricarica** | interruttore | avvia/ferma la ricarica come il pulsante dell'app (serve la modalità *Controllata*) |
| **Modalità di lavoro** | selezione (configurazione) | *Controllata*, *Plug and Play*, *Bloccata*: la stessa impostazione dell'app |
| **Corrente massima** | numero (A) | limiti minimo/massimo letti dalla colonnina |
| **Codice ordine** | sensore (diagnostica, disattivato) | identificativo della sessione in corso |

Il sensore **Stato** ha anche gli attributi `cloud_status`, `work_mode`, `network`,
`charging_mode` e `websocket` (se il canale in tempo reale è connesso).

---

## 📡 Come comunica

```
 Colonnina ──Wi‑Fi──▶ router ──▶ cloud FoxESS ◀── HTTPS + WebSocket ── Home Assistant
                                (charging.foxesscloud.com)
```

* **Comandi e impostazioni**: API REST del cloud, autenticate con il tuo account.
* **Dati in tempo reale**: WebSocket del cloud. Stato, potenza e misure arrivano appena
  la colonnina li invia, senza polling.
* **Controllo periodico**: ogni 60 s l'integrazione rilegge lista colonnine e impostazioni.
  Se il WebSocket cade, lo stato si aggiorna comunque da qui e il WebSocket si ricollega
  da solo.

Non c'è un canale locale: l'app stessa, quando non usa il Bluetooth, passa sempre dal
cloud. Per un controllo senza cloud vedi [OCPP](#-alternativa-locale-ocpp).

---

## 📋 Prerequisiti

1. **Home Assistant 2024.11 o superiore.**
2. **Colonnina collegata al cloud via Wi‑Fi** (o LAN/4G). Si configura dall'app Elite
   Charger: colonnina → impostazioni di rete → Wi‑Fi. Per verificare: spegni il Bluetooth
   del telefono e apri l'app. Se la colonnina risponde, è sul cloud.
   Le colonnine **solo Bluetooth** non sono raggiungibili da remoto e non compaiono.
3. **E-mail e password dell'app Elite Charger.**
   Consiglio: crea un secondo account e condividigli la colonnina dall'app (menu
   sotto-utenti), così Home Assistant non usa il tuo login personale.

---

## 📦 Installazione

> [!NOTE]
> **È un'integrazione, non un'app (add-on).** Le *app* di Home Assistant (prima chiamate
> *add-on*) sono container gestiti dal Supervisor. Questo repository è
> un'**integrazione personalizzata**: si installa da **HACS** e poi compare in
> *Impostazioni → Dispositivi e servizi*.
>
> Se lo aggiungi in *Impostazioni → App → Store delle app → Repository* ottieni l'errore
> **"… is not a valid app repository"**: è il posto sbagliato, va aggiunto in HACS come
> descritto qui sotto. Se non hai HACS, installalo prima seguendo
> [la guida ufficiale](https://hacs.xyz/docs/use/).

### Opzione A: HACS (consigliata)

1. In Home Assistant apri **HACS**.
2. Menu ⋮ in alto a destra → **Repository personalizzati**.
3. Incolla `https://github.com/CarloFalco/foxess_charger`, tipo **Integrazione**, conferma.
4. Cerca **Elite Charger (FoxESS)**, aprila e premi **Scarica**.
5. **Riavvia Home Assistant.**

### Opzione B: manuale

1. Copia la cartella `custom_components/elite_charger/` in `config/custom_components/`.
2. Riavvia Home Assistant.

---

## ⚙️ Configurazione

*Impostazioni → Dispositivi e servizi → Aggiungi integrazione* → cerca **Elite Charger**.

| Campo | Default | Descrizione |
|---|---|---|
| **E-mail** | — | quella dell'app Elite Charger |
| **Password** | — | quella dell'app (viene inviata come hash MD5, come fa l'app) |
| **Server cloud** | `charging.foxesscloud.com` | Europa e resto del mondo. `charging.maitian-yun.com` per la Cina |

L'integrazione prova subito il login e la lista colonnine:

* *Credenziali non valide*: controlla e-mail e password nell'app.
* *Nessuna colonnina collegata al cloud*: la colonnina è solo Bluetooth o non è online.

Se un giorno la password cambia, Home Assistant chiede di reinserirla
(*Riautenticazione*) senza perdere entità e storico.

---

## 🎛️ Modalità di lavoro

La colonnina ha tre modalità, le stesse delle impostazioni dell'app:

| Modalità | Cosa succede quando colleghi l'auto | Avvio/arresto da Home Assistant |
|---|---|---|
| **Plug and Play** | la ricarica parte da sola | avvio non accettato dalla colonnina |
| **Controllata** | la colonnina aspetta un comando | sì, con l'interruttore *Ricarica* |
| **Bloccata** | la colonnina non eroga | no |

Per comandare la ricarica da Home Assistant (fascia oraria, fotovoltaico) serve la
modalità **Controllata**. In quel caso ricordati di avviarla tu, con un'automazione o
dall'app: collegando l'auto non parte più da sola.

> [!NOTE]
> La modalità si cambia solo **a colonnina libera** (auto scollegata) o in guasto, oppure
> quando si esce da *Bloccata*: è la stessa regola dell'app, che con l'auto collegata
> disattiva la voce ("The current gun state does not allow this operation").
> Quindi scegli la modalità prima di collegare l'auto: in *Plug and Play* la ricarica
> sarebbe già partita e non potresti più passare a *Controllata* fino allo scollegamento.

## 🤖 Esempi di automazione

Gli ID entità dipendono dal nome della colonnina nell'app. Qui è `Garage`, con Home
Assistant in italiano.

### Ricarica con il fotovoltaico in eccedenza

```yaml
automation:
  - alias: "Wallbox - segue il fotovoltaico"
    trigger:
      - platform: time_pattern
        minutes: "/2"
    condition:
      - condition: state
        entity_id: binary_sensor.garage_veicolo_collegato
        state: "on"
    action:
      - service: number.set_value
        target:
          entity_id: number.garage_corrente_massima
        data:
          # 230 V monofase: A = W / 230, limitato tra 6 e 32
          value: >
            {% set surplus_w = states('sensor.immissione_rete_w') | float(0) %}
            {{ [ [ (surplus_w / 230) | round(0, 'floor'), 6 ] | max, 32 ] | min }}
```

> Non cambiare la corrente troppo spesso: ogni modifica passa dal cloud alla colonnina.
> Un intervallo di 1-2 minuti è un buon compromesso.

### Avvia la ricarica nella fascia economica

```yaml
automation:
  - alias: "Wallbox - avvia in fascia F3"
    trigger:
      - platform: time
        at: "23:00:00"
    condition:
      - condition: state
        entity_id: binary_sensor.garage_veicolo_collegato
        state: "on"
    action:
      - service: switch.turn_on
        target:
          entity_id: switch.garage_ricarica
```

### Notifica in caso di guasto o colonnina offline

```yaml
automation:
  - alias: "Wallbox - avvisa se guasto"
    trigger:
      - platform: state
        entity_id: binary_sensor.garage_guasto
        to: "on"
      - platform: state
        entity_id: binary_sensor.garage_online
        to: "off"
        for: "00:10:00"
    action:
      - service: notify.persistent_notification
        data:
          title: "Wallbox"
          message: "Stato: {{ states('sensor.garage_stato') }}"
```

---

## 🛠️ Risoluzione dei problemi

| Sintomo | Cosa controllare |
|---|---|
| *"… is not a valid app repository"* | Hai aggiunto l'URL nello store delle App (ex add-on). Va aggiunto in **HACS → Repository personalizzati**, tipo *Integrazione*. |
| *Nessuna colonnina collegata al cloud* | La colonnina è sul Wi‑Fi? Nell'app, a Bluetooth spento, deve rispondere. |
| Stato **Offline** | La colonnina ha perso il Wi‑Fi (segnale debole, router riavviato). Controlla nell'app. |
| Potenza ferma, stato che si aggiorna solo ogni minuto | Il WebSocket è caduto (attributo `websocket: false` sul sensore Stato). Si ricollega da solo. Se resta così, controlla che Home Assistant raggiunga Internet. |
| Tensione o corrente *sconosciuto* durante la ricarica | Scarica la diagnostica (vedi sotto) e allegala a una segnalazione: in `last_messages` → `CHARGING_DATA_SEND` si vedono i campi esatti inviati dal cloud. |
| Icona dell'integrazione assente (*icon not available*) | Le immagini sono incluse nell'integrazione, ma Home Assistant le mostra solo dalla versione **2026.3**. Aggiorna Home Assistant. |
| L'interruttore *Ricarica* non avvia nulla, l'app dice "Note in controlled mode" | La colonnina è in *Plug and Play* o *Bloccata*: l'avvio da remoto funziona solo in modalità **Controllata**. Cambiala con l'entità *Modalità di lavoro* o dall'app. |
| *Modalità di lavoro* dà "Impossibile cambiare modalità con la colonnina in stato…" | La modalità si cambia solo a colonnina libera (auto scollegata). Scollega l'auto, cambia modalità, poi ricollegala. Anche l'app lo impedisce. |
| Avvio ricarica rifiutato | Veicolo collegato? Prova lo stesso comando dall'app: se fallisce anche lì, il blocco è sulla colonnina (modalità di avvio, tessera RFID). Il motivo esatto è nei log di debug. |
| Errore di autenticazione dopo mesi | Password cambiata nell'app: segui la *Riautenticazione* proposta da Home Assistant. |

### Log dettagliati

Aggiungi a `configuration.yaml` e riavvia:

```yaml
logger:
  default: warning
  logs:
    custom_components.elite_charger: debug
```

Nei log trovi ogni messaggio WebSocket ricevuto (`WS GUN_STATUS: ...`) e gli errori del cloud.

### Diagnostica da allegare a una segnalazione

Pagina dell'integrazione → menu ⋮ → **Scarica diagnostica**. Il file contiene versione
dell'integrazione, stato del WebSocket e ultimi messaggi ricevuti dal cloud così come sono; e-mail, password,
numeri di serie, MAC e identificativi sono già oscurati.

---

## 🔒 Privacy e sicurezza

* Le credenziali restano nella configurazione di Home Assistant. La password viaggia solo
  come hash MD5 su HTTPS, come nell'app.
* L'integrazione contatta **solo** il server cloud che hai scelto. Nessuna telemetria,
  nessun server di terze parti, nessuna libreria esterna oltre a quelle di Home Assistant.
* Con un account secondario (sotto-utente) puoi revocare l'accesso di Home Assistant
  dall'app in qualsiasi momento.

---

## 🔌 Alternativa locale: OCPP

Il firmware della colonnina supporta **OCPP** (nell'app: impostazioni di rete → OCPP). Con
l'integrazione [OCPP per Home Assistant](https://github.com/lbbrhzn/ocpp) puoi indicare come
server `ws://<IP di Home Assistant>:9000` e comandare la colonnina in locale, senza cloud.
Svantaggio: finché OCPP è attivo la colonnina di solito non è più gestita dal cloud FoxESS,
quindi l'app (e questa integrazione) funzionano solo via Bluetooth.

---

## 🧪 Provarla senza Home Assistant

Lo script usa lo stesso client dell'integrazione:

```bash
pip install aiohttp
python tools/elite_cli.py list          # login, colonnine, info e impostazioni
python tools/elite_cli.py watch         # messaggi live dal WebSocket
python tools/elite_cli.py current 16    # corrente massima 16 A
python tools/elite_cli.py start         # avvia ricarica
python tools/elite_cli.py stop          # ferma ricarica
```

Le credenziali si leggono da `ELITE_USER` e `ELITE_PASSWORD`, altrimenti vengono chieste.

## 👩‍💻 Sviluppo

I test usano un finto cloud locale e l'harness di test di Home Assistant, che non si
installa su Windows. Si eseguono in Docker:

```bash
docker run --rm -v "$PWD:/src:ro" python:3.14-slim sh -c '
  cp -r /src /work && cd /work &&
  pip install -q pytest-homeassistant-custom-component pytest-aiohttp &&
  C=$(python -c "import homeassistant,os;print(os.path.dirname(homeassistant.__file__))")/package_constraints.txt &&
  pip install -q -c $C habluetooth &&
  pytest -q'
```

Il secondo `pip install` allinea `habluetooth` alla versione di Home Assistant installata.

### Pubblicare una versione

HACS mostra il nome della **release GitHub**, Home Assistant il campo `version` del
`manifest.json`: tienili uguali. Prima aggiorna `manifest.json` e `CHANGELOG.md`, poi crea
il tag `vX.Y.Z` e pubblica la release su quel tag con lo stesso nome.

---

## ⚠️ Uso a proprio rischio

L'integrazione comanda un dispositivo che eroga potenza elevata. Verifica l'effetto dei
comandi prima di automatizzarli e non superare i limiti del tuo impianto elettrico.
FoxESS ed Elite Charger sono marchi dei rispettivi proprietari.
