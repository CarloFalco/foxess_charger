<p align="center">
  <img src="https://raw.githubusercontent.com/CarloFalco/foxess_charger/main/images/banner.png" alt="FoxESS EV Charger" width="100%">
</p>

## FoxESS EV Charger

Controlla la tua wallbox **FoxESS** da Home Assistant **in rete locale**, via Modbus TCP.
Niente cloud, niente account, niente app Elite Charger: Home Assistant parla direttamente
con la colonnina.

### Cosa aggiunge

- ⚡ **Misure live** — potenza, tensioni e correnti L1/L2/L3, temperatura presa e ambiente
- 🔋 **Energia** — sessione corrente ed energia totale, pronte per il cruscotto *Energia*
- 🚗 **Stato** — veicolo collegato, in ricarica, stato CP/CC, motivo dell'ultimo stop
- 🎛️ **Comandi** — avvia/ferma ricarica, blocca/sblocca il cavo, modalità di lavoro
- 🎚️ **Regolazioni** — corrente massima (6–32 A), potenza massima, limiti di tempo ed energia
- 🩺 **Diagnostica** — codici allarme e guasto, tessera RFID, versione firmware

Tutto sotto un unico dispositivo `FoxESS Charger`, con config flow grafico e traduzione
italiana.

### Prima di iniziare

1. Assegna alla wallbox un **IP fisso** dal router.
2. Assicurati che il **Modbus TCP** sia attivo sulla colonnina (porta `1502`, su alcuni
   firmware `502`).

### Dopo il download

Riavvia Home Assistant, poi vai su
**Impostazioni → Dispositivi e servizi → Aggiungi integrazione** e cerca `FoxESS`.
Ti verranno chiesti indirizzo IP, porta e Slave ID: la connessione viene verificata subito.

### Privacy

Nessun traffico verso Internet, nessuna dipendenza esterna, nessuna telemetria: l'unico
indirizzo contattato è quello della tua wallbox.

---

📖 [Documentazione completa, esempi di automazione e mappa dei registri](https://github.com/CarloFalco/foxess_charger#readme)
