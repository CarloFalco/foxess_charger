<p align="center">
  <img src="images/banner.png" alt="FoxESS EV Charger per Home Assistant" width="100%">
</p>

<p align="center">
  <a href="https://github.com/hacs/integration"><img src="https://img.shields.io/badge/HACS-Custom-41BDF5.svg" alt="HACS Custom"></a>
  <img src="https://img.shields.io/badge/Home%20Assistant-2024.11%2B-41BDF5.svg" alt="Home Assistant 2024.11+">
  <img src="https://img.shields.io/badge/connessione-100%25%20locale-2ea043.svg" alt="100% locale">
  <img src="https://img.shields.io/badge/protocollo-Modbus%20TCP-ff7a18.svg" alt="Modbus TCP">
</p>

# FoxESS EV Charger

Integrazione **custom** per Home Assistant che collega una wallbox **FoxESS** direttamente
in rete locale via **Modbus TCP**, senza cloud, senza account e senza l'app Elite Charger.

Home Assistant legge lo stato della colonnina (potenza, correnti, energia, temperature,
allarmi) e può **comandarla**: avvio/stop ricarica, corrente massima, blocco del cavo,
modalità di funzionamento.

> **Nota importante — non è un "add-on".**
> In Home Assistant gli *add-on* sono container Docker gestiti dal Supervisor (es. Mosquitto,
> Node-RED) e vivono nell'*Add-on Store*. Il codice di questo repository parla il linguaggio
> delle **integrazioni**: entità, dispositivi, config flow. Va quindi installato come
> **integrazione personalizzata**, e nel tuo Home Assistant comparirà nello **store di HACS**
> (non nell'Add-on Store) e poi in *Impostazioni → Dispositivi e servizi*.
> Vedi [Installazione](#-installazione).

---

## ✨ Cosa ottieni

| Categoria | Entità |
|---|---|
| **Misure live** | potenza di ricarica, tensioni L1/L2/L3, correnti L1/L2/L3, temperatura presa e ambiente |
| **Energia** | energia sessione corrente, energia totale (compatibili con il cruscotto *Energia*) |
| **Stato** | stato colonnina, stato CP, stato CC, veicolo collegato, in ricarica, motivo di stop |
| **Diagnostica** | codice allarme, codice guasto, tessera RFID, versione firmware |
| **Comandi** | avvia/ferma ricarica, blocca/sblocca cavo, commutazione fasi automatica |
| **Regolazioni** | corrente massima di ricarica, potenza massima, corrente di fallback, energia/tempo massimi di sessione |
| **Modalità** | modalità di lavoro (Controlled / Plug&Charge / Locked), sequenza fasi |

Tutto è raggruppato sotto un unico **dispositivo** `FoxESS Charger`.

---

## 📋 Prerequisiti

1. **Home Assistant 2024.11 o superiore.**
2. **Wallbox raggiungibile in rete locale.** Assegna alla colonnina un **IP fisso**
   (prenotazione DHCP sul router): se l'IP cambia, l'integrazione smette di funzionare.
3. **Modbus TCP attivo sulla wallbox.** Alcuni firmware lo espongono di default sulla
   porta `1502`, altri sulla `502`, altri ancora lo tengono disattivato finché non viene
   abilitato dall'app Elite Charger o dall'installatore.
   Verifica prima di installare — vedi [Verificare che la wallbox parli Modbus](#-verificare-che-la-wallbox-parli-modbus).

> ⚠️ Se la porta Modbus è chiusa, **nessuna integrazione può funzionare**: il problema è
> sul firmware/configurazione della colonnina, non su Home Assistant.

---

## 📦 Installazione

### Opzione A — HACS (consigliata)

1. In Home Assistant apri **HACS**.
2. Menù ⋮ in alto a destra → **Repository personalizzati** (*Custom repositories*).
3. Incolla l'URL del repository, scegli tipo **Integration**, conferma.
4. Cerca **FoxESS EV Charger** nella lista, aprilo e premi **Scarica** (*Download*).
5. **Riavvia Home Assistant.**
6. **Impostazioni → Dispositivi e servizi → Aggiungi integrazione** → cerca `FoxESS`.

### Opzione B — Installazione manuale

1. Copia la cartella `custom_components/foxess_charger/` dentro la cartella `config/`
   del tuo Home Assistant, ottenendo:
   ```
   config/custom_components/foxess_charger/
   ```
2. Riavvia Home Assistant.
3. **Impostazioni → Dispositivi e servizi → Aggiungi integrazione** → cerca `FoxESS`.

---

## ⚙️ Configurazione

Durante l'aggiunta ti vengono chiesti tre parametri:

| Campo | Default | Descrizione |
|---|---|---|
| **Indirizzo IP** | — | IP locale della wallbox |
| **Porta** | `1502` | porta Modbus TCP (prova `502` se `1502` non risponde) |
| **Modbus Slave ID** | `1` | indirizzo Modbus del dispositivo |

L'integrazione **verifica subito la connessione**: se la colonnina non risponde ricevi
l'errore *"Connessione alla wallbox fallita"* invece di ritrovarti un dispositivo muto.

Dopo il setup, **Configura** sull'integrazione permette di cambiare l'**intervallo di
aggiornamento** (default `10` secondi, minimo `5`).

> 💡 Non scendere sotto i 5 secondi: la wallbox accetta una sola sessione Modbus alla volta
> e un polling troppo aggressivo la fa cadere in timeout.

---

## 🔌 Note sul tuo modello (A7300S1-E-2)

L'`A7300S1-E-2` è una wallbox **monofase da 7,3 kW / 32 A**. Le entità dell'integrazione
coprono anche i modelli trifase, quindi tieni presente che:

- **`L2 Voltage`, `L3 Voltage`, `L2 Current`, `L3 Current` resteranno a 0.** È normale:
  su un modello monofase quei registri non sono popolati. Puoi nasconderle
  dall'interfaccia (*Impostazioni → Dispositivi → nascondi entità*).
- **`Phase Sequence` e `Auto Phase Switch` non hanno effetto**: la commutazione di fase
  esiste solo sui modelli trifase con phase-switching.
- **`Max Charging Power`** ha un intervallo fino a 22 kW (limite del registro Modbus, comune
  a tutta la gamma): sul tuo modello il tetto reale è **~7,4 kW**. Impostare valori più alti
  non aumenta la potenza, la colonnina resta al suo massimo hardware.
- Per regolare la ricarica usa **`Max Charging Current`** (6–32 A): è il controllo che conta
  su una wallbox monofase.

---

## 🤖 Esempi di automazione

### Ricarica solo con surplus fotovoltaico

```yaml
automation:
  - alias: "Wallbox - modula sul surplus FV"
    trigger:
      - platform: state
        entity_id: sensor.surplus_fotovoltaico
    condition:
      - condition: state
        entity_id: binary_sensor.foxess_charger_vehicle_connected
        state: "on"
    action:
      - service: number.set_value
        target:
          entity_id: number.foxess_charger_max_charging_current
        data:
          # 230 V monofase: A = W / 230, limitato tra 6 e 32
          value: >-
            {{ [[ (states('sensor.surplus_fotovoltaico') | float(0) / 230)
                  | round(1), 32 ] | min, 6 ] | max }}
```

### Avvia la ricarica quando l'energia costa poco

```yaml
automation:
  - alias: "Wallbox - avvia in fascia F3"
    trigger:
      - platform: time
        at: "23:00:00"
    condition:
      - condition: state
        entity_id: binary_sensor.foxess_charger_vehicle_connected
        state: "on"
    action:
      - service: switch.turn_on
        target:
          entity_id: switch.foxess_charger_charging
```

### Notifica in caso di guasto

```yaml
automation:
  - alias: "Wallbox - avvisa se guasto"
    trigger:
      - platform: state
        entity_id: binary_sensor.foxess_charger_fault
        to: "on"
    action:
      - service: notify.persistent_notification
        data:
          title: "Wallbox in errore"
          message: >-
            Codice guasto {{ states('sensor.foxess_charger_fault_code') }},
            motivo stop: {{ states('sensor.foxess_charger_stop_reason') }}
```

> ℹ️ Perché i comandi di avvio/stop abbiano effetto, la **modalità di lavoro** deve essere
> `Controlled`. In `Plug&Charge` la colonnina decide da sola appena colleghi il cavo, in
> `Locked` rifiuta di erogare.

---

## 🩺 Verificare che la wallbox parli Modbus

Prima di aprire una segnalazione, controlla che la porta risponda. Da un PC sulla stessa rete:

```bash
python tools/test_modbus.py 192.168.1.50
```

Lo script apre una connessione Modbus TCP, legge il blocco di stato e stampa i registri
grezzi. Prova entrambe le porte se la prima non risponde:

```bash
python tools/test_modbus.py 192.168.1.50 --port 502
```

Non richiede librerie esterne e **non scrive nulla** sulla colonnina: legge soltanto.

---

## 🛠️ Risoluzione dei problemi

| Sintomo | Cosa controllare |
|---|---|
| *"Connessione alla wallbox fallita"* in fase di setup | IP corretto? Porta `1502` **o** `502`? Home Assistant è sulla stessa rete/VLAN della wallbox? |
| Entità tutte `non disponibile` dopo un po' | IP cambiato dal DHCP → assegna un IP fisso. Oppure segnale Wi-Fi debole della colonnina. |
| I comandi non hanno effetto | Modalità di lavoro impostata su `Controlled`? Il veicolo è collegato? |
| Valori assurdi o a zero | Su modello monofase L2/L3 sono sempre 0 (vedi sopra). Se anche L1 è 0 con auto in carica, la mappa registri del tuo firmware potrebbe differire. |
| Timeout frequenti nei log | Aumenta l'intervallo di aggiornamento a 15–30 secondi. |

### Log dettagliati

Aggiungi a `configuration.yaml` e riavvia:

```yaml
logger:
  default: warning
  logs:
    custom_components.foxess_charger: debug
```

Nei log troverai ogni lettura/scrittura Modbus con indirizzo, valore ed eventuale codice
di eccezione.

---

## 🔒 Privacy e sicurezza

- **Nessuna connessione verso Internet.** L'unico indirizzo contattato è l'IP della tua
  wallbox, sulla porta che hai configurato.
- **Nessuna dipendenza esterna**: il client Modbus è ~230 righe di Python su socket standard,
  nessun pacchetto scaricato a runtime.
- **Nessuna telemetria, nessun account, nessuna credenziale** memorizzata.

---

## 🗺️ Mappa dei registri

Registri usati dall'integrazione (Modbus TCP, function code `0x03` in lettura).

<details>
<summary><b>Sola lettura — 0x1000 … 0x101C</b></summary>

| Indirizzo | Grandezza | Scala |
|---|---|---|
| `0x1000` | Indirizzo dispositivo | — |
| `0x1001` | Versione firmware | high byte . low byte |
| `0x1002` | Motivo dell'ultimo stop | enum |
| `0x1003` | Stato colonnina | enum |
| `0x1004` / `0x1005` | Stato CP / stato CC | enum |
| `0x1006` / `0x1007` | Temperatura presa / ambiente | ×0,1 − 50 °C |
| `0x1008` – `0x100A` | Tensioni L1/L2/L3 | ×0,1 V |
| `0x100B` – `0x100D` | Correnti L1/L2/L3 | ×0,1 A |
| `0x100E` | Potenza attiva | ×0,1 kW |
| `0x100F` | Stato blocco cavo | 0 = sbloccato |
| `0x1010` | Sequenza fasi | enum |
| `0x1011` – `0x1014` | Potenza max/min, corrente max/min | ×0,1 |
| `0x1015` | Codice allarme | bitmask |
| `0x1016` | Energia sessione corrente | UINT32, ×0,1 kWh |
| `0x1018` | Energia totale | UINT32, ×0,1 kWh |
| `0x101A` | Codice guasto | UINT32 |
| `0x101C` | Tessera RFID | UINT32 |

</details>

<details>
<summary><b>Lettura/scrittura — 0x3000 … 0x300B</b> (scrittura con FC <code>0x10</code>)</summary>

| Indirizzo | Grandezza | Intervallo |
|---|---|---|
| `0x3000` | Modalità di lavoro | 0 = Controlled, 1 = Plug&Charge, 2 = Locked |
| `0x3001` | Corrente massima di ricarica | 6–32 A (×0,1) |
| `0x3002` | Potenza massima di ricarica | ×0,1 kW |
| `0x3003` | Durata massima di ricarica | minuti |
| `0x3004` | Energia massima di ricarica | kWh |
| `0x3005` | Validità del comando | 10–60 s |
| `0x3006` | Corrente di fallback | 6–32 A (×0,1) |
| `0x300A` | Commutazione fasi automatica | 0 = off, 1 = on |
| `0x300B` | Intervallo minimo tra commutazioni | 5–30 min |

</details>

<details>
<summary><b>Sola scrittura — 0x4000 … 0x4003</b> (scrittura con FC <code>0x06</code>)</summary>

| Indirizzo | Comando | Valori |
|---|---|---|
| `0x4000` | Blocco cavo | 1 = sblocca, 2 = blocca |
| `0x4001` | Controllo ricarica | 1 = avvia, 2 = ferma |
| `0x4002` | Commutazione fase | 0 = trifase, 1 = L2, 2 = L3 |
| `0x4003` | Riavvio colonnina | `0xA5A5` |

</details>

---

## 🧮 Quale versione è installata

Tre modi, dal più rapido al più completo:

1. **Entità dedicata.** L'integrazione espone il sensore diagnostico
   `sensor.foxess_charger_integration_version`, che riporta la versione presa dal
   `manifest.json` della copia realmente in esecuzione. Lo trovi in
   *Impostazioni → Dispositivi e servizi → FoxESS Charger → Diagnostica*.
2. **Download diagnostics.** Sulla pagina dell'integrazione, menù ⋮ → *Scarica diagnostica*.
   Il JSON contiene `integration_version`, lo stato del coordinator e l'ultimo blocco di
   registri letti: è l'allegato giusto per una segnalazione.
3. **Pagina del dispositivo.** Il campo *Firmware* mostra la versione del firmware **della
   wallbox** (registro `0x1001`), da non confondere con quella dell'integrazione.

> ⚠️ **Il numero di versione è affidabile solo se il tag Git e il `manifest.json`
> restano allineati.** HACS mostra il nome del **tag** della release installata, mentre Home
> Assistant legge il campo `version` del manifest: se i due divergono vedrai due numeri
> diversi per la stessa installazione. Regola pratica: prima si aggiorna `manifest.json`,
> poi si crea il tag con lo stesso numero preceduto da `v` minuscola (`v2.2.0`), infine si
> pubblica la release **su quel tag**, usandolo anche come titolo.

## 🖼️ Icona dell'integrazione in Home Assistant

Se in *Impostazioni → Dispositivi e servizi* vedi l'icona generica al posto del logo:
è il comportamento normale di ogni integrazione personalizzata. Home Assistant carica i
loghi esclusivamente dalla CDN `brands.home-assistant.io`, non dal repository
dell'integrazione, e non offre alcun modo per sovrascriverli in locale.

Il set di immagini già conforme alle regole si trova in
[`brands/custom_integrations/foxess_charger/`](brands/custom_integrations/foxess_charger):
basta aprire una pull request su [`home-assistant/brands`](https://github.com/home-assistant/brands)
per far comparire il logo. Istruzioni passo passo in [`brands/README.md`](brands/README.md).

## 🤝 Crediti

Lavoro basato sull'integrazione originale di
[**ringaction/foxess_charger**](https://github.com/ringaction/foxess_charger).
Questo repository ne mantiene la mappa registri e ne riorganizza il codice in struttura
HACS, con controllo di connessione in fase di setup, framing Modbus più robusto e
traduzione italiana.

Progetto **non affiliato** a FoxESS. FoxESS ed Elite Charger sono marchi dei rispettivi
proprietari.

## ⚠️ Uso a proprio rischio

L'integrazione **scrive** sui registri di un dispositivo che eroga potenza elevata.
Verifica sempre l'effetto dei comandi prima di automatizzarli e non aggirare i limiti
del tuo impianto elettrico.
